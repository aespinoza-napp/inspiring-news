#!/usr/bin/env bash
#
# Builds docs/final_document/main.pdf in a TeX Live container:
#
#   ./scripts/build_thesis.sh        (or: make thesis)
#
# This laptop has no LaTeX, so from 29 Oct to 7 Dec 2026 main.pdf was
# October's and the source was only checked for braces and references.
# The first build, on 7 Dec, gave 179 pages with no LaTeX warning.
#
# The medium image (3.2 GB) lacks the extra packages the thesis uses
# (multirow, pgfgantt, adjustbox...). Until 10 Dec they were installed
# into a throwaway container on every build, a minute or two of download
# each time; now docker/thesis.Dockerfile bakes them into a local image,
# built here the first time it is missing. Its tag is the Dockerfile's
# hash, so editing the Dockerfile builds a new image and an unchanged one
# never touches the network (remove old tags by hand:
# `docker images inspiring-news-thesis`). THESIS_IMAGE runs another
# image instead, as it is: it must already hold the packages.
#
# The build runs on a copy, so no .aux or .log lands in the repository;
# only main.pdf is copied back.
#
# Check `df -h /` before the first run: the images go onto the root disk,
# which filled up on 1 Dec.

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SRC="$ROOT/docs/final_document"
DOCKERFILE="$ROOT/docker/thesis.Dockerfile"

if [[ -n "${THESIS_IMAGE:-}" ]]; then
    IMAGE="$THESIS_IMAGE"
else
    IMAGE="inspiring-news-thesis:$(sha256sum "$DOCKERFILE" | cut -c1-12)"

    if ! docker image inspect "$IMAGE" > /dev/null 2>&1; then
        echo "Building $IMAGE once (TeX Live's extra packages, a few minutes)..."
        docker build -t "$IMAGE" - < "$DOCKERFILE"
    fi
fi

WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

cp -r "$SRC/." "$WORK/"
rm -f "$WORK/main.pdf"

# chown inside the container: it runs as root, and the copy has to be
# removable by the trap above.
if ! docker run --rm -v "$WORK:/doc" -w /doc "$IMAGE" sh -c "
    latexmk -pdf -interaction=nonstopmode -file-line-error main.tex > /doc/latexmk.out 2>&1
    status=\$?
    chown -R $(id -u):$(id -g) /doc
    exit \$status
"; then
    tail -40 "$WORK/latexmk.out" 2>/dev/null || true
    echo "The build failed: main.pdf was not changed. The log is above."
    exit 1
fi

cp "$WORK/main.pdf" "$SRC/main.pdf"

pages=$(grep -o 'Output written on main.pdf ([0-9]* pages' "$WORK/main.log" | grep -o '[0-9][0-9]*' || true)
warnings=$(grep -c 'LaTeX Warning' "$WORK/main.log" || true)
pending=$(grep -rn '\\pending{' "$SRC/chapters" "$SRC/frontmatter" "$SRC/appendices" | wc -l)

echo "main.pdf: ${pages:-?} pages, ${warnings} LaTeX warnings, ${pending} \\pending placeholders still to write."
grep 'LaTeX Warning' "$WORK/main.log" | sort | uniq -c | head -20 || true
