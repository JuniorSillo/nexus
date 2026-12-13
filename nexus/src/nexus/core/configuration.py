"""Settings from <home>/config.json. NEXUS_HOME overrides the home directory."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

from nexus.core.exceptions import ConfigurationError

LOG_LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR")


@dataclass(frozen=True)
class Configuration:
    home: Path
    log_level: str = "INFO"


def default_home() -> Path:
    override = os.environ.get("NEXUS_HOME")
    return Path(override).expanduser() if override else Path.home() / ".nexus"


def load_configuration(home: Path | None = None) -> Configuration:
    """Load settings. A missing file means defaults; a bad file is an error."""
    home = home or default_home()
    path = home / "config.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return Configuration(home)
    except (OSError, ValueError) as error:
        raise ConfigurationError(f"Cannot read {path}: {error}") from error
    if not isinstance(data, dict):
        raise ConfigurationError(f"{path} must contain a JSON object")
    unknown = set(data) - {"log_level"}
    if unknown:
        raise ConfigurationError(f"Unknown settings in {path}: {sorted(unknown)}")
    level = data.get("log_level", "INFO")
    if level not in LOG_LEVELS:
        raise ConfigurationError(f"log_level must be one of {LOG_LEVELS}")
    return Configuration(home, level)
