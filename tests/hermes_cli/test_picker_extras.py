"""openrouter.extra_models in config.yaml adds ids to the OpenRouter picker list."""
from unittest.mock import patch

from hermes_cli import picker_extras
from hermes_cli.picker_extras import EXTRA_DESCRIPTION, adds_extra_models, with_extra_models

ROWS = [("a/one", "recommended"), ("b/two", "")]


def _cfg(value):
    return patch("hermes_cli.config.load_config", return_value={"openrouter": {"extra_models": value}})


def test_extras_are_appended_once_and_labelled():
    with _cfg(["thinkingmachines/inkling-2-mini", " a/one ", "thinkingmachines/inkling-2-mini", 5, ""]):
        assert with_extra_models(ROWS) == ROWS + [("thinkingmachines/inkling-2-mini", EXTRA_DESCRIPTION)]


def test_no_config_or_bad_shape_changes_nothing():
    for value in (None, "x", {"a": 1}, []):
        with _cfg(value):
            assert with_extra_models(ROWS) == ROWS
    with patch("hermes_cli.config.load_config", side_effect=RuntimeError("boom")):
        assert with_extra_models(ROWS) == ROWS


def test_decorator_covers_the_picker_function():
    @adds_extra_models
    def fetch(**_):
        return list(ROWS)
    with _cfg(["c/three"]):
        assert fetch(force_refresh=True)[-1] == ("c/three", EXTRA_DESCRIPTION)


def test_model_ids_include_extras():
    from hermes_cli import models
    with _cfg(["c/three"]), patch.object(models, "_read_openrouter_catalog_disk", return_value=None):
        with patch("hermes_cli.model_catalog.get_curated_openrouter_models", return_value=ROWS), \
             patch.object(models, "_fetch_live_catalog_index", return_value=None):
            assert "c/three" in models.model_ids()
    assert picker_extras.configured_extra_models.__doc__
