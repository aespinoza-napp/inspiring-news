"""
Where photo sessions live: one JSON file per session under
`settings.PHOTOS_PATH/sessions`, its images in `images/<session id>/`, and
the pre-prompt's versions in `preprompts.json`.

Beside the drafts, not in the lake, for the same reason: the lake is what
the pipeline found and checked (docs/decisions/storage.md); a photo is
the newsroom's own work, made and judged by a person. The verdicts leave
as one dataset through GET /photos/dataset.

The same discipline as DraftStore: every change a read-modify-write
under one lock (a photo being painted in a thread is saved while a
person judges the one before it), files written beside and renamed over,
and a session left busy by a restart released on startup.
"""

from __future__ import annotations

import json
import logging
import os
import re
import secrets
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from src.models.photos.photo import PhotoBusy, PhotoSession, PrepromptVersion
from src.services.photos.preprompt import DEFAULT_PREPROMPT, DEFAULT_PREPROMPT_ID, preprompt_id

logger = logging.getLogger(__name__)

PHOTO_ID = re.compile(r"^[0-9a-f]{16}$")

IMAGE_FILE = re.compile(r"^[0-9a-f]{16}\.(jpg|png)$")

INTERRUPTED = "Interrupted: the server restarted while this was running. Try again."


class SessionNotFound(LookupError):
    pass


class SessionBusy(RuntimeError):

    def __init__(self, busy: str):
        super().__init__(f"This session is busy: {busy}.")
        self.busy = busy


def now() -> str:

    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:

    return secrets.token_hex(8)


def _write_atomically(path: Path, data: bytes) -> None:

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    temporary.write_bytes(data)
    os.replace(temporary, path)


class PhotoStore:

    def __init__(self, root: Path):

        self.root = Path(root)
        self._lock = threading.RLock()
        self._clear_stale_busy()

    # ------------------------------------------------------------------
    # Sessions
    # ------------------------------------------------------------------

    def _path(self, session_id: str) -> Path:

        # The id reaches here from a URL: never let it name another path.
        if not PHOTO_ID.fullmatch(session_id or ""):
            raise SessionNotFound(session_id)

        return self.root / "sessions" / f"{session_id}.json"

    def get(self, session_id: str) -> PhotoSession | None:

        try:
            path = self._path(session_id)
        except SessionNotFound:
            return None

        if not path.exists():
            return None

        return PhotoSession.model_validate(json.loads(path.read_text(encoding="utf-8")))

    def list(self) -> list[PhotoSession]:
        """Every session, most recently changed first."""

        folder = self.root / "sessions"

        if not folder.exists():
            return []

        sessions = []

        for path in folder.glob("*.json"):
            try:
                sessions.append(PhotoSession.model_validate(json.loads(path.read_text(encoding="utf-8"))))
            except (OSError, ValueError) as exc:
                # One unreadable file must not hide every other session.
                logger.warning("Skipping unreadable photo session %s: %s", path.name, exc)

        return sorted(sessions, key=lambda session: session.updated_at, reverse=True)

    def save(self, session: PhotoSession) -> PhotoSession:

        with self._lock:
            session.updated_at = now()
            _write_atomically(
                self._path(session.id),
                json.dumps(session.model_dump(mode="json", by_alias=True), ensure_ascii=False, indent=2).encode("utf-8"),
            )
            return session

    def update(self, session_id: str, change: Callable[[PhotoSession], None]) -> PhotoSession:
        """Read, change in place, save - atomically with every other update."""

        with self._lock:
            session = self.get(session_id)
            if session is None:
                raise SessionNotFound(session_id)
            change(session)
            return self.save(session)

    # ------------------------------------------------------------------
    # Images
    # ------------------------------------------------------------------

    def save_image(self, session_id: str, photo_id: str, data: bytes, extension: str) -> str:
        """The image written into the session's folder; its file name."""

        name = f"{photo_id}.{extension}"

        if not PHOTO_ID.fullmatch(session_id) or not IMAGE_FILE.fullmatch(name):
            raise SessionNotFound(session_id)

        _write_atomically(self.root / "images" / session_id / name, data)

        return name

    def image_path(self, session_id: str, name: str) -> Path | None:

        if not PHOTO_ID.fullmatch(session_id or "") or not IMAGE_FILE.fullmatch(name or ""):
            return None

        path = self.root / "images" / session_id / name

        return path if path.exists() else None

    # ------------------------------------------------------------------
    # Background work, as DraftStore.run_in_background
    # ------------------------------------------------------------------

    def claim(self, session_id: str, busy: PhotoBusy) -> PhotoSession:

        def mark(session: PhotoSession) -> None:
            if session.busy is not None:
                raise SessionBusy(session.busy)
            session.busy = busy
            session.progress = None
            session.error = None
            session.error_step = None

        return self.update(session_id, mark)

    def release(self, session_id: str, error: str | None = None) -> None:

        def clear(session: PhotoSession) -> None:
            session.error_step = session.busy if error else None
            session.busy = None
            session.progress = None
            session.error = error

        try:
            self.update(session_id, clear)
        except SessionNotFound:
            pass

    def run_in_background(
        self,
        session_id: str,
        busy: PhotoBusy,
        work: Callable[[], None],
        *,
        wait: bool = False,
    ) -> PhotoSession:
        """
        Claim the session (raising SessionBusy or SessionNotFound now, in
        the request), run `work` in a thread, release it when it ends; a
        failure's message is kept in `error` for the page. `wait=True`
        runs it in the caller's thread, for tests.
        """

        claimed = self.claim(session_id, busy)

        def run() -> None:

            error = None

            try:
                work()
            except Exception as exc:  # noqa: BLE001 - reported on the session
                logger.exception("Photo session %s: %s failed", session_id, busy)
                error = str(exc) or f"{busy} failed: {type(exc).__name__}"

            self.release(session_id, error)

        if wait:
            run()
            return self.get(session_id) or claimed

        threading.Thread(target=run, name=f"photos-{busy}-{session_id}", daemon=True).start()

        return claimed

    def _clear_stale_busy(self) -> None:

        for session in self.list():
            if session.busy is not None:
                self.release(session.id, INTERRUPTED)

    # ------------------------------------------------------------------
    # The pre-prompt's versions
    # ------------------------------------------------------------------

    def _preprompt_file(self) -> Path:

        return self.root / "preprompts.json"

    def preprompt_versions(self) -> list[PrepromptVersion]:
        """Every saved version, oldest first; the last is the current one. Empty: the default is."""

        path = self._preprompt_file()

        if not path.exists():
            return []

        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return [PrepromptVersion.model_validate(item) for item in data.get("versions", [])]
        except (OSError, ValueError) as exc:
            logger.warning("Unreadable %s (%s): using the default pre-prompt", path, exc)
            return []

    def current_preprompt(self) -> PrepromptVersion:

        versions = self.preprompt_versions()

        return versions[-1] if versions else default_preprompt()

    def save_preprompt(self, text: str, note: str = "") -> PrepromptVersion:
        """
        `text` as the current pre-prompt. The same words as an earlier
        version are that version again (moved to the end, its id kept), so
        going back to a brief is never a new one.
        """

        text = text.strip()

        with self._lock:

            versions = self.preprompt_versions()
            version_id = preprompt_id(text)

            earlier = next((version for version in versions if version.id == version_id), None)
            versions = [version for version in versions if version.id != version_id]

            version = PrepromptVersion(
                id=version_id,
                text=text,
                saved_at=now(),
                note=note.strip() or (earlier.note if earlier else ""),
            )
            versions.append(version)

            _write_atomically(
                self._preprompt_file(),
                json.dumps(
                    {"versions": [item.model_dump(mode="json", by_alias=True) for item in versions]},
                    ensure_ascii=False,
                    indent=2,
                ).encode("utf-8"),
            )

            return version

    def preprompt(self, version_id: str) -> PrepromptVersion | None:

        if version_id == DEFAULT_PREPROMPT_ID:
            saved = next((version for version in self.preprompt_versions() if version.id == version_id), None)
            return saved or default_preprompt()

        return next((version for version in self.preprompt_versions() if version.id == version_id), None)


def default_preprompt() -> PrepromptVersion:

    return PrepromptVersion(id=DEFAULT_PREPROMPT_ID, text=DEFAULT_PREPROMPT, note="The built-in brief")
