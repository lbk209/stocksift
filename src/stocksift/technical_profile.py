"""Resolve named technical Profiles and dispatch to registered implementations."""

from collections.abc import Mapping
from copy import deepcopy
from importlib.resources import files
from pathlib import Path
from types import ModuleType

import yaml

from . import uptrend_pullback

DEFAULT_PROFILE = "uptrend_pullback_ma"

# Implementations declare their Steps and Stages, validate their settings and
# Context, and produce a TechnicalEvaluation from the available prices.
_IMPLEMENTATIONS = {"uptrend_pullback": uptrend_pullback}


def _load_catalog() -> dict:
    resource = files("stocksift").joinpath("technical_profiles.yaml")
    return yaml.safe_load(resource.read_text(encoding="utf-8"))


def _apply_settings(base: dict, changes: Mapping, *, group: str) -> None:
    """Apply a settings patch at each defined level of the schema."""
    if not isinstance(changes, Mapping):
        raise ValueError(f"{group} must be a mapping")
    for key, value in changes.items():
        if key not in base:
            raise ValueError(f"unknown {group} setting: {key}")
        if isinstance(base[key], dict):
            _apply_settings(base[key], value, group=f"{group}.{key}")
        else:
            base[key] = deepcopy(value)


def _validate_labels(labels: dict) -> None:
    for key, label in labels.items():
        if isinstance(label, dict):
            _validate_labels(label)
        elif not isinstance(label, str) or not label.strip():
            raise ValueError(f"label for {key} must be a non-empty string")


def _identifier(value: object, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field} must be a non-empty string")
    return value


def _read_profile(profile: str | Path | Mapping, catalog: dict) -> tuple[str, dict]:
    if isinstance(profile, Mapping):
        custom = profile
    elif isinstance(profile, Path) or (
        isinstance(profile, str) and Path(profile).suffix.lower() in (".yaml", ".yml")
    ):
        custom = yaml.safe_load(Path(profile).read_text(encoding="utf-8"))
    else:
        return _identifier(profile, "technical Profile"), {}
    if not isinstance(custom, Mapping):
        raise ValueError("profile must be a mapping")
    custom = dict(custom)
    profile_id = custom.get("id", DEFAULT_PROFILE)
    named = profile_id if isinstance(profile_id, str) and profile_id in catalog else DEFAULT_PROFILE
    return _identifier(custom.pop("base", named), "base"), custom


def resolve_profile(
    profile: str | Path | Mapping = DEFAULT_PROFILE,
    *,
    overrides: Mapping | None = None,
) -> tuple[dict, dict, ModuleType]:
    """Return effective settings, their Context definition, and the implementation."""
    catalog = _load_catalog()
    name, changes = _read_profile(profile, catalog["profiles"])
    if name not in catalog["profiles"]:
        raise ValueError(f"unknown technical Profile: {name!r}")
    config = deepcopy(catalog["profiles"][name])
    if not isinstance(config.get("parameters"), dict):
        raise ValueError(f"Profile {name!r} parameters must be a mapping")
    implementation_id = _identifier(config["implementation"], "implementation")
    if implementation_id not in _IMPLEMENTATIONS:
        raise ValueError(f"unknown Profile implementation: {implementation_id!r}")
    requested = _identifier(changes.get("implementation", implementation_id), "implementation")
    if requested not in _IMPLEMENTATIONS:
        raise ValueError(f"unknown Profile implementation: {requested!r}")
    if requested != implementation_id:
        raise ValueError("select a base Profile for the requested implementation")
    implementation = _IMPLEMENTATIONS[implementation_id]

    labels = deepcopy(catalog["labels"])
    for group, ids in (("steps", implementation.STEPS), ("stages", implementation.STAGES),
                       ("conditions", config["roles"])):
        defaults = labels.get(group, {})
        labels[group] = {key: defaults.get(key, key) for key in ids}
    labels["profile"] = config.pop("label")
    _apply_settings(labels, config.pop("labels", {}), group="labels")
    labels["profile"] = changes.pop("label", labels["profile"])
    config.update(id=name, labels=labels)
    _apply_settings(config, changes, group="profile")
    if config["id"] != name:
        config["base"] = name
    if overrides is not None:
        _apply_settings(config["parameters"], overrides, group="parameter")

    for field in ("id", "context", "intent"):
        _identifier(config[field], field)
    if config["context"] not in catalog["contexts"]:
        raise ValueError(f"unknown Context: {config['context']}")
    if config["intent"] not in labels["intents"]:
        raise ValueError(f"unknown intent: {config['intent']}")
    for condition, role in config["roles"].items():
        if not isinstance(role, str) or role not in labels["roles"]:
            raise ValueError(f"unknown role for {condition}: {role!r}")
    _validate_labels(labels)
    context = catalog["contexts"][config["context"]]
    implementation.validate_config(config, context)
    return config, context, implementation
