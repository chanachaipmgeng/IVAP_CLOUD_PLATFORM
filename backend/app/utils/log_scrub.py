"""PII/secret redaction for logs.

Faces, names, emails and credentials are personal or sensitive data under PDPA
(the policy the platform now advertises it protects — see docs/pdpa/). Logs are
shipped to Loki and retained, so anything that leaks into a log line lives on
past its usefulness. This module scrubs log records centrally.

It is wired as a ``logging.Filter`` (``install_pii_log_masking``) rather than a
formatter, so it applies no matter which formatter a handler uses — including
uvicorn's default access logs, which carry request paths and query strings.

Two layers:
* **key redaction** — a record ``extra`` field (or a nested dict/list value)
  whose key names a credential/identifier is replaced wholesale.
* **text scrubbing** — the rendered message and any string value is swept for
  emails, JWTs, bearer tokens, and ``secret=...`` style query params.

Masking is on by default; set ``LOG_PII_MASKING=0`` to disable (local debugging).
"""

from __future__ import annotations

import logging
import os
import re
from typing import Any

REDACTED = "***"

# Field names whose value is a credential or direct identifier — redact whole.
_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "passwd",
        "pwd",
        "hashed_password",
        "old_password",
        "new_password",
        "secret",
        "secret_key",
        "client_secret",
        "token",
        "access_token",
        "refresh_token",
        "id_token",
        "api_key",
        "apikey",
        "authorization",
        "auth",
        "cookie",
        "set-cookie",
        "otp",
        "otp_code",
        "mfa_secret",
        "totp_secret",
        "face_embedding",
        "embedding",
    }
)

# Standard LogRecord attributes — never treated as user data.
_STANDARD_ATTRS = frozenset(
    {
        "name",
        "msg",
        "args",
        "levelname",
        "levelno",
        "pathname",
        "filename",
        "module",
        "exc_info",
        "exc_text",
        "stack_info",
        "lineno",
        "funcName",
        "created",
        "msecs",
        "relativeCreated",
        "thread",
        "threadName",
        "processName",
        "process",
        "taskName",
        "message",
    }
)

_EMAIL_RE = re.compile(r"([A-Za-z0-9._%+-]+)@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}\.[A-Za-z0-9_-]{5,}")
_BEARER_RE = re.compile(r"(?i)(bearer)\s+[A-Za-z0-9._\-]+")
_QS_SECRET_RE = re.compile(
    r"(?i)(password|passwd|pwd|token|secret|otp|otp_code|api_key|apikey|"
    r"access_token|refresh_token|authorization)=([^&\s\"']+)"
)

_MAX_DEPTH = 6


def pii_masking_enabled() -> bool:
    return str(os.getenv("LOG_PII_MASKING", "1")).strip().lower() not in {
        "0",
        "false",
        "no",
        "off",
    }


def scrub_text(text: str) -> str:
    """Mask emails (keep domain), JWTs, bearer tokens and query-string secrets."""
    if not text:
        return text
    text = _JWT_RE.sub(f"{REDACTED}JWT{REDACTED}", text)
    text = _BEARER_RE.sub(rf"\1 {REDACTED}", text)
    text = _QS_SECRET_RE.sub(rf"\1={REDACTED}", text)
    # Email last so a JWT containing an '@' isn't double-processed oddly.
    text = _EMAIL_RE.sub(rf"{REDACTED}@\2", text)
    return text


def redact_value(key: str | None, value: Any, _depth: int = 0) -> Any:
    """Redact by key (credentials → whole), else scrub strings, else recurse."""
    if key is not None and key.lower() in _SENSITIVE_KEYS:
        return REDACTED
    if isinstance(value, str):
        return scrub_text(value)
    if _depth >= _MAX_DEPTH:
        return value
    if isinstance(value, dict):
        return {k: redact_value(str(k), v, _depth + 1) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        scrubbed = [redact_value(None, v, _depth + 1) for v in value]
        return type(value)(scrubbed)
    return value


def scrub_args(args: Any) -> Any:
    """Scrub the ``%``-style args a log record carries.

    uvicorn's access logs and SQLAlchemy's echo pass user data (paths with query
    strings, bound SQL parameters) as record *args*, not in the message — so the
    args are where the leak lives. Scrubbing them in place keeps the tuple shape
    the arg-based formatters rely on.
    """
    if isinstance(args, dict):  # logger.info("%(k)s", {"k": v})
        return {k: redact_value(str(k), v) for k, v in args.items()}
    if isinstance(args, tuple):
        return tuple(redact_value(None, a) for a in args)
    return args


class PiiRedactionFilter(logging.Filter):
    """Scrub the rendered message + sensitive ``extra`` fields on a record.

    Complements the record factory (which handles msg/args): this also reaches
    ``extra=`` fields, used by structured handlers. Never raises — a logging
    failure must not take a request down.
    """

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            rendered = record.getMessage()
            scrubbed = scrub_text(rendered)
            if scrubbed != rendered:
                record.msg = scrubbed
                record.args = ()

            for key in list(record.__dict__.keys()):
                if key in _STANDARD_ATTRS or key.startswith("_"):
                    continue
                record.__dict__[key] = redact_value(key, record.__dict__[key])
        except Exception:  # pragma: no cover - defensive; never break logging
            pass
        return True


_factory_installed = False


def install_pii_log_masking() -> None:
    """Install a log-record factory that scrubs every record's msg + args.

    A factory is used rather than logger/handler filters because a filter on the
    root logger never sees records that *propagate* up from library loggers
    (SQLAlchemy, uvicorn.access) — only the emitting logger's and its handlers'
    filters run. The factory runs at record creation for **every** logger in the
    process, so nothing slips past regardless of propagation or formatter.

    Idempotent. No-op when ``LOG_PII_MASKING`` is disabled.
    """
    global _factory_installed
    if _factory_installed or not pii_masking_enabled():
        return

    previous_factory = logging.getLogRecordFactory()

    def factory(*args: Any, **kwargs: Any) -> logging.LogRecord:
        record = previous_factory(*args, **kwargs)
        try:
            if isinstance(record.msg, str):
                record.msg = scrub_text(record.msg)
            if record.args:
                record.args = scrub_args(record.args)
        except Exception:  # pragma: no cover - defensive
            pass
        return record

    logging.setLogRecordFactory(factory)
    _factory_installed = True
