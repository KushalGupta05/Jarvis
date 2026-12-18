"""One configuration for the desktop panel and the console."""

import os
import tempfile
from copy import deepcopy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config.yaml"
DEFAULTS = yaml.safe_load((ROOT / "config.example.yaml").read_text(encoding="utf-8"))


def load_config(path=CONFIG):
    config = deepcopy(DEFAULTS)
    if not path.exists():
        return config
    try:
        custom = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if not isinstance(custom, dict):
            raise ValueError("Expected configuration sections.")
        if isinstance(custom.get("actions"), dict):
            custom["actions"].pop("confirm_shortcuts", None)
            if not custom["actions"]:
                del custom["actions"]
        for section, values in custom.items():
            if section not in config:
                config[section] = values
                continue
            if not isinstance(values, dict):
                raise ValueError(f"Check the {section} section.")
            for key, value in values.items():
                expected = config[section].get(key)
                if expected is not None and not isinstance(value, type(expected)):
                    raise ValueError(f"Check {section}.{key}.")
                config[section][key] = value
        if not config["llm"]["model"].strip():
            raise ValueError("Enter an Ollama model name.")
        for key in ("model", "fallback_model"):
            validate_model(config["llm"][key])
        if not all(isinstance(path, str) for path in config["memory"]["watch"]):
            raise ValueError("memory.watch must contain folder paths.")
        if config["stt"]["hotkey"].lower() not in ("win+j", "ctrl+space", "off"):
            raise ValueError("Choose win+j, ctrl+space or off for stt.hotkey.")
    except (ValueError, yaml.YAMLError) as exc:
        raise ValueError(f"Could not read {path.name}. {exc}") from exc
    return config


def validate_model(name):
    if any(fragment in name.casefold() for fragment in ("cloud", "://", "ollama.com")):
        raise ValueError("Choose a local Ollama model for private assistant data.")


def save_config(config, path=CONFIG):
    """Replace atomically, retaining extra options from the user's file."""
    data = yaml.safe_dump(config, sort_keys=False, allow_unicode=True)
    temp = tempfile.NamedTemporaryFile(dir=path.parent, delete=False)
    tmp = Path(temp.name)
    try:
        with temp:
            temp.write(data.encode("utf-8"))
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
