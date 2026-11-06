"""PII/secret redaction for logs (app/utils/log_scrub.py)."""

import logging

from app.utils import log_scrub
from app.utils.log_scrub import (
    PiiRedactionFilter,
    redact_value,
    scrub_text,
)

# ── text scrubbing ──


def test_scrub_masks_email_keeping_domain():
    assert (
        scrub_text("login for admin@acmemfg.com ok") == "login for ***@acmemfg.com ok"
    )


def test_scrub_masks_jwt():
    tok = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.abcDEF123_-"
    out = scrub_text(f"token={tok}")
    assert tok not in out
    assert "***" in out


def test_scrub_masks_bearer_and_query_secrets():
    assert (
        scrub_text("Authorization: Bearer abc.def-123") == "Authorization: Bearer ***"
    )
    assert scrub_text("/auth?password=hunter2&x=1") == "/auth?password=***&x=1"
    assert scrub_text("otp_code=445566") == "otp_code=***"


def test_scrub_leaves_clean_text_untouched():
    assert scrub_text("pipeline 42 started at 10:00") == "pipeline 42 started at 10:00"


# ── key redaction ──


def test_redact_value_by_sensitive_key():
    assert redact_value("password", "hunter2") == "***"
    assert redact_value("access_token", "eyJ.a.b") == "***"
    assert redact_value("mfa_secret", "GLGG6GYP") == "***"


def test_redact_value_recurses_into_nested_structures():
    payload = {
        "email": "worker@acme.com",
        "otp": "123456",
        "nested": {"authorization": "Bearer x", "count": 3},
        "items": ["contact bob@x.io", "clean"],
    }
    out = redact_value("payload", payload)
    assert out["email"] == "***@acme.com"
    assert out["otp"] == "***"
    assert out["nested"]["authorization"] == "***"
    assert out["nested"]["count"] == 3
    assert out["items"] == ["contact ***@x.io", "clean"]


def test_redact_value_leaves_non_sensitive_scalars():
    assert redact_value("count", 7) == 7
    assert redact_value("status", "running") == "running"


# ── the logging.Filter ──


def _record(msg, args=(), **extra):
    rec = logging.LogRecord("t", logging.INFO, __file__, 1, msg, args, None)
    for k, v in extra.items():
        setattr(rec, k, v)
    return rec


def test_filter_scrubs_rendered_message_including_printf_args():
    rec = _record("user %s logged in", ("admin@acmemfg.com",))
    assert PiiRedactionFilter().filter(rec) is True
    assert rec.getMessage() == "user ***@acmemfg.com logged in"


def test_filter_redacts_sensitive_extra_fields():
    rec = _record("login", email="a@b.com", otp_code="999999", request_id="abc-1")
    PiiRedactionFilter().filter(rec)
    assert rec.otp_code == "***"
    assert rec.email == "***@b.com"
    assert rec.request_id == "abc-1"  # correlation id preserved


def test_filter_never_raises_on_bad_args():
    # Mismatched printf args would raise in getMessage; the filter must swallow it.
    rec = _record("user %s %s", ("only-one",))
    assert PiiRedactionFilter().filter(rec) is True


# ── enable/disable switch ──


def test_masking_can_be_disabled(monkeypatch):
    monkeypatch.setenv("LOG_PII_MASKING", "0")
    assert log_scrub.pii_masking_enabled() is False
    monkeypatch.setenv("LOG_PII_MASKING", "1")
    assert log_scrub.pii_masking_enabled() is True


def test_install_sets_a_scrubbing_record_factory_once():
    original_factory = logging.getLogRecordFactory()
    original_flag = log_scrub._factory_installed
    try:
        log_scrub._factory_installed = False
        logging.setLogRecordFactory(original_factory)

        log_scrub.install_pii_log_masking()
        after_first = logging.getLogRecordFactory()
        assert after_first is not original_factory  # a wrapping factory installed

        log_scrub.install_pii_log_masking()  # idempotent — no re-wrap
        assert logging.getLogRecordFactory() is after_first

        # Records built by the factory carry a scrubbed message + args.
        rec = logging.getLogRecordFactory()(
            "t", logging.INFO, __file__, 1, "user %s", ("a@b.com",), None
        )
        assert rec.msg == "user %s"
        assert rec.args == ("***@b.com",)
    finally:
        logging.setLogRecordFactory(original_factory)
        log_scrub._factory_installed = original_flag


# ── end-to-end through a real logger + handler ──


def test_end_to_end_handler_output_is_masked(caplog):
    logger = logging.getLogger("test.pii.e2e")
    logger.addFilter(PiiRedactionFilter())
    with caplog.at_level(logging.INFO, logger="test.pii.e2e"):
        logger.info("reset for %s", "user@example.com")
    assert "user@example.com" not in caplog.text
    assert "***@example.com" in caplog.text
