"""Rotating file log. File contents must never be logged."""

from __future__ import annotations

import logging
from logging.handlers import RotatingFileHandler

from nexus.core.configuration import Configuration
from nexus.core.exceptions import NexusError


def configure_logging(config: Configuration) -> logging.Logger:
    try:
        config.home.mkdir(mode=0o700, parents=True, exist_ok=True)
        handler = RotatingFileHandler(
            config.home / "nexus.log",
            maxBytes=1_000_000,
            backupCount=3,
            encoding="utf-8",
        )
    except OSError as error:
        raise NexusError(f"Cannot open log in {config.home}: {error}") from error
    handler.setFormatter(
        logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s")
    )
    logger = logging.getLogger("nexus")
    for old in list(logger.handlers):
        logger.removeHandler(old)
        old.close()
    logger.addHandler(handler)
    logger.setLevel(config.log_level)
    logger.propagate = False
    return logger
