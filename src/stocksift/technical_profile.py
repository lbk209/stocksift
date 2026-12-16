"""Load and validate settings for the weekly MA pullback Profile."""

from collections.abc import Mapping
from importlib.resources import files
from math import isfinite
from numbers import Integral, Real
from pathlib import Path

import yaml

DEFAULT_PROFILE = "uptrend_pullback_ma"
STEPS = ("context", "setup", "trigger", "confirmation", "invalidation")
FEATURE_PARAMETERS = (
    "trend_period", "recovery_period", "slope_lookback", "rising_lookback", "drawdown_lookback",
)
PERIOD_PARAMETERS = (*FEATURE_PARAMETERS, "setup_validity_weeks", "confirmation_weeks",
                     "reporting_weeks")


def _apply_settings(base: dict, changes: Mapping, *, group: str) -> None:
    """Apply a shallow settings patch at each defined level of the schema."""
    if not isinstance(changes, Mapping):
        raise ValueError(f"{group} must be a mapping")
    for key, value in changes.items():
        if key not in base:
            raise ValueError(f"unknown {group} setting: {key}")
        if isinstance(base[key], dict):
            _apply_settings(base[key], value, group=f"{group}.{key}")
        else:
            base[key] = value


def _validate_labels(labels: dict) -> None:
    for key, label in labels.items():
        if isinstance(label, dict):
            _validate_labels(label)
        elif not isinstance(label, str) or not label.strip():
            raise ValueError(f"label for {key} must be a non-empty string")


def _validate_parameters(parameters: dict) -> None:
    for key, value in parameters.items():
        if key in PERIOD_PARAMETERS:
            if not isinstance(value, Integral) or isinstance(value, bool) or value < 1:
                raise ValueError(f"{key} must be a positive integer")
        elif not isinstance(value, Real) or isinstance(value, bool) or not isfinite(value):
            raise ValueError(f"{key} must be a finite number")
    for key in ("min_rising_ratio", "min_drawdown", "max_drawdown"):
        if not 0 <= parameters[key] <= 1:
            raise ValueError(f"{key} must be between 0 and 1")
    for low, high in (("min_drawdown", "max_drawdown"), ("min_distance", "max_distance")):
        if parameters[low] > parameters[high]:
            raise ValueError(f"{low} must be less than or equal to {high}")


def resolve_profile(
    profile: str | Path | Mapping = DEFAULT_PROFILE,
    *,
    overrides: Mapping | None = None,
) -> tuple[dict, tuple[str, ...]]:
    """Return a fresh effective configuration and its referenced Context conditions."""
    resource = files("stocksift").joinpath("technical_profiles.yaml")
    config = yaml.safe_load(resource.read_text(encoding="utf-8"))
    contexts = config.pop("contexts")
    if isinstance(profile, Mapping):
        _apply_settings(config, profile, group="profile")
    elif isinstance(profile, Path) or (
        isinstance(profile, str) and Path(profile).suffix.lower() in (".yaml", ".yml")
    ):
        custom = yaml.safe_load(Path(profile).read_text(encoding="utf-8"))
        _apply_settings(config, custom, group="profile")
    elif not isinstance(profile, str) or profile != DEFAULT_PROFILE:
        raise ValueError(f"unknown technical Profile: {profile!r}")

    if overrides is not None:
        _apply_settings(config["parameters"], overrides, group="parameter")

    for field in ("id", "context", "intent"):
        if not isinstance(config[field], str) or not config[field].strip():
            raise ValueError(f"{field} must be a non-empty string")
    if config["context"] not in contexts:
        raise ValueError(f"unknown Context: {config['context']}")
    if config["intent"] not in config["labels"]["intents"]:
        raise ValueError(f"unknown intent: {config['intent']}")
    for condition, role in config["roles"].items():
        if not isinstance(role, str) or role not in config["labels"]["roles"]:
            raise ValueError(f"unknown role for {condition}: {role!r}")
    _validate_labels(config["labels"])
    _validate_parameters(config["parameters"])
    return config, tuple(contexts[config["context"]])
