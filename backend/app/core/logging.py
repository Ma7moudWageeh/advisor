"""AdVisor Backend — Structured Logging.

Provides consistent JSON-like or structured log formatting with request_id tracking.
"""

import logging
import sys


def setup_logging(level: str = "INFO") -> logging.Logger:
    """Configures root logger with clean stdout formatting."""
    log_format = "%(asctime)s [%(levelname)s] [%(name)s] %(message)s"
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format=log_format,
        handlers=[logging.StreamHandler(sys.stdout)],
    )
    logger = logging.getLogger("advisor")
    logger.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logger


logger = setup_logging()
