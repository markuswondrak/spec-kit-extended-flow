"""Spec-Kit workflow functions that resolve per-step model settings.

Installed under ``<project>/.specify/workflows/functions/extendedflow/``.
Command steps call them as ``'<step-id>' | xf_model(inputs)`` and
``'<step-id>' | xf_effort(inputs)``. For each field the first non-empty value
wins: the run input of the same name, the step's entry in the model config,
the config's ``default`` entry. ``None`` leaves the integration's default.

The config file is the ``model_config`` input when set, else
``model.config.json`` at the project root, else the copy shipped in the
installed preset. A malformed config raises, which fails the step.
"""

import json
from pathlib import Path

FIELDS = ("model", "reasoning_effort")
PRESET_CONFIG = Path(".specify/presets/spec-kit-extended-flow/model.config.json")
PROJECT_CONFIG = Path("model.config.json")


def project_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _config_path(root: Path, explicit: str) -> Path | None:
    if explicit:
        path = root / explicit
        if not path.is_file():
            raise ValueError(f"Model config file not found: {explicit}")
        return path
    for candidate in (root / PROJECT_CONFIG, root / PRESET_CONFIG):
        if candidate.is_file():
            return candidate
    return None


def load_config(path: Path) -> dict:
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except OSError:
        raise ValueError(f"Model config file not readable: {path}")
    except json.JSONDecodeError:
        raise ValueError(f"Model config is not valid JSON: {path}")
    if not isinstance(document, dict):
        raise ValueError(f"Model config must be a JSON object: {path}")
    for step_id, entry in document.items():
        if not isinstance(entry, dict):
            raise ValueError(f"Model config entry {step_id!r} must be an object: {path}")
        for field in FIELDS:
            value = entry.get(field)
            if value is not None and not isinstance(value, str):
                raise ValueError(f"Model config entry {step_id!r}.{field} must be a string: {path}")
    return document


def _input(inputs: dict, key: str) -> str:
    value = inputs.get(key)
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValueError(f"Workflow input {key!r} must be a string.")
    return value


def resolve(step_id: str, inputs: dict, field: str) -> str | None:
    if not isinstance(step_id, str) or not step_id:
        raise ValueError("Step id must be a non-empty string.")
    if not isinstance(inputs, dict):
        raise ValueError("Pass the workflow inputs: '<step-id>' | xf_model(inputs).")
    run_value = _input(inputs, field)
    if run_value:
        return run_value
    path = _config_path(project_root(), _input(inputs, "model_config"))
    if path is None:
        return None
    config = load_config(path)
    for key in (step_id, "default"):
        value = config.get(key, {}).get(field)
        if value:
            return value
    return None


def xf_model(step_id, inputs):
    return resolve(step_id, inputs, "model")


def xf_effort(step_id, inputs):
    return resolve(step_id, inputs, "reasoning_effort")
