"""
imagegen/photo_app.py (the Modal app) and src/services/photos/painter.py
(the backend calling it) name the app, the class and the models twice -
once on each side of the network. Read from the app's source, not imported:
importing it needs `modal` and defines a Modal app.
"""

import ast
from pathlib import Path

from src.services.photos.painter import APP_NAME, CLASS_NAME, MODELS

APP = Path(__file__).resolve().parents[4] / "imagegen" / "photo_app.py"


def _constants() -> dict:

    tree = ast.parse(APP.read_text(encoding="utf-8"))

    return {
        node.targets[0].id: ast.literal_eval(node.value)
        for node in tree.body
        if isinstance(node, ast.Assign)
        and isinstance(node.targets[0], ast.Name)
        and node.targets[0].id in ("APP_NAME", "CLASS_NAME", "MODELS", "DEFAULT_MODEL")
    }


def test_the_backend_calls_the_app_and_class_the_modal_app_deploys():

    constants = _constants()

    assert (constants["APP_NAME"], constants["CLASS_NAME"]) == (APP_NAME, CLASS_NAME)


def test_both_sides_offer_the_same_models_with_the_same_defaults():

    app_models = _constants()["MODELS"]

    assert list(app_models) == list(MODELS)

    for model, spec in MODELS.items():
        assert app_models[model]["steps"] == spec["steps"], model
        assert app_models[model]["guidance"] == spec["guidance"], model
        assert app_models[model]["repo"] == spec["repo"], model
        # The backend's range holds the app's own default.
        assert spec["stepRange"][0] <= spec["steps"] <= spec["stepRange"][1], model


def test_the_default_model_is_the_settings_default():

    from src.config.settings import Settings

    assert _constants()["DEFAULT_MODEL"] == Settings.model_fields["PHOTO_MODEL"].default
