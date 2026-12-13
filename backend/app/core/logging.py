"""Structured logging with automatic secret redaction."""

import logging
import re

SECRET_PATTERNS = [
    re.compile(r"(gh[pousr]_[A-Za-z0-9_]{10,})"),
    re.compile(r"(github_pat_[A-Za-z0-9_]{10,})"),
    re.compile(r"(Bearer\s+[A-Za-z0-9\-._~+/]+=*)", re.IGNORECASE),
]


def redact_secrets(text: str) -> str:
    """Redact GitHub tokens and bearer credentials from log strings."""
    result = text
    for pattern in SECRET_PATTERNS:
        result = pattern.sub("[REDACTED]", result)
    return result


class SecretRedactingFilter(logging.Filter):
    """Logging filter that masks sensitive tokens in log messages."""

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact_secrets(record.msg)
        if record.args:
            record.args = tuple(
                redact_secrets(arg) if isinstance(arg, str) else arg for arg in record.args
            )
        return True


def configure_logging(debug: bool = True) -> None:
    """Configure root logger with secret redaction."""
    level = logging.DEBUG if debug else logging.INFO
    logging.basicConfig(
        level=level,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    root = logging.getLogger()
    redactor = SecretRedactingFilter()
    for handler in root.handlers:
        handler.addFilter(redactor)
