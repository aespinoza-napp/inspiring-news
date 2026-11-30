"""
ModalPainter: the call to the deployed Modal class, over a fake lookup -
nothing leaves the machine. The failures are Modal's own exception types.
"""

import modal.exception
import pytest

from src.services.photos.painter import (
    GPUS,
    NOT_DEPLOYED,
    ModalPainter,
    PhotoServiceFailed,
    PhotoServiceNotConfigured,
)
from tests.services.photos.photo_fakes import jpeg


class FakeCall:

    def __init__(self, result=None, error=None):
        self.result = result
        self.error = error
        self.timeouts = []
        self.cancelled = False

    def get(self, timeout=None):
        self.timeouts.append(timeout)
        if self.error:
            raise self.error
        return self.result

    def cancel(self, terminate_containers=False):
        self.cancelled = True


class FakeRemote:
    """What `Painter.with_options(gpu=...)(model=...)` gives: `.paint.spawn(...)`."""

    def __init__(self, call: FakeCall, spawned: list):
        self.paint = self
        self._call = call
        self._spawned = spawned

    def spawn(self, **kwargs):
        self._spawned.append(kwargs)
        return self._call


def client(call=None, lookup_error=None, timeout=30):

    lookups, spawned = [], []

    def lookup(gpu, model):
        lookups.append((gpu, model))
        if lookup_error:
            raise lookup_error
        return FakeRemote(call, spawned)

    return ModalPainter("ak-id", "as-secret", timeout=timeout, lookup=lookup), lookups, spawned


def answer(**fields):

    return {"jpeg": jpeg(84, 48), "seconds": 51.3, "seed": 42, "model": "stabilityai/stable-diffusion-3.5-large (nf4)",
            "device": "NVIDIA L4", **fields}


def test_the_photo_is_asked_on_the_chosen_gpu_and_model_and_comes_back():

    call = FakeCall(answer())
    flux, lookups, spawned = client(call)

    painted = flux.paint("A volunteer planting an oak", 1344, 768, 20, 3.5, 42, gpu="L4", model="sd35-large-turbo")

    assert lookups == [("L4", "sd35-large-turbo")]
    assert spawned == [{"prompt": "A volunteer planting an oak", "width": 1344, "height": 768, "steps": 20, "guidance": 3.5, "seed": 42}]
    assert call.timeouts == [30]

    assert painted.format == "jpeg"
    assert (painted.width, painted.height) == (84, 48)
    assert painted.seed == 42 and painted.seconds == 51.3
    assert painted.device == "NVIDIA L4"


def test_nothing_is_asked_without_the_modal_token():

    flux = ModalPainter("ak-id", None, timeout=30, lookup=lambda gpu, model: pytest.fail("asked Modal"))

    assert not flux.configured()

    with pytest.raises(PhotoServiceNotConfigured, match="MODAL_TOKEN_ID and MODAL_TOKEN_SECRET"):
        flux.paint("A field", 1024, 1024, 20, 3.5, 7)


def test_an_app_not_deployed_says_how_to_deploy_it():

    flux, _, _ = client(lookup_error=modal.exception.NotFoundError("Lookup failed for Cls 'Flux'"))

    with pytest.raises(PhotoServiceFailed) as failure:
        flux.paint("A field", 1024, 1024, 20, 3.5, 7)

    assert str(failure.value) == NOT_DEPLOYED
    assert "./scripts/photos.sh deploy" in NOT_DEPLOYED


def test_a_refused_token_names_the_settings():

    flux, _, _ = client(FakeCall(error=modal.exception.AuthError("Token missing")))

    with pytest.raises(PhotoServiceFailed, match="MODAL_TOKEN_ID and MODAL_TOKEN_SECRET"):
        flux.paint("A field", 1024, 1024, 20, 3.5, 7)


def test_a_photo_past_its_deadline_is_cancelled_so_it_stops_spending():

    call = FakeCall(error=TimeoutError())
    flux, _, _ = client(call, timeout=5)

    with pytest.raises(PhotoServiceFailed, match="cancelled"):
        flux.paint("A field", 1024, 1024, 20, 3.5, 7)

    assert call.cancelled


@pytest.mark.parametrize(
    ("result", "message"),
    [
        (None, "without an image"),
        ({"seconds": 3}, "without an image"),
        ({"jpeg": b"<html>not an image</html>"}, "not an image"),
    ],
)
def test_an_answer_that_is_not_a_photo_is_refused(result, message):

    flux, _, _ = client(FakeCall(result))

    with pytest.raises(PhotoServiceFailed, match=message):
        flux.paint("A field", 1024, 1024, 20, 3.5, 7)


def test_a_remote_failure_is_said_plainly():

    flux, _, _ = client(FakeCall(error=ValueError("width and height must be multiples of 16")))

    with pytest.raises(PhotoServiceFailed, match="multiples of 16"):
        flux.paint("A field", 1000, 1000, 20, 3.5, 7)


def test_only_offered_gpus_and_models_are_asked_for():

    flux, lookups, _ = client(FakeCall(answer()))

    with pytest.raises(PhotoServiceFailed, match="Unknown GPU"):
        flux.paint("A field", 1024, 1024, 20, 3.5, 7, gpu="T4")

    with pytest.raises(PhotoServiceFailed, match="Unknown model"):
        flux.paint("A field", 1024, 1024, 20, 3.5, 7, model="pro")

    assert lookups == []
    assert "T4" not in GPUS
