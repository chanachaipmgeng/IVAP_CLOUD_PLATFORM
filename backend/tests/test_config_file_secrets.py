"""The _FILE secrets convention in Settings (Phase D1).

`FOO_FILE=/path` injects the file contents as `FOO` (Docker/K8s secrets), while
a direct `FOO` env var still wins.
"""

from app.core.config import Settings

STRONG = "super-strong-secret-from-file-1234567890"


def test_file_secret_is_injected(monkeypatch, tmp_path):
    secret_file = tmp_path / "secret_key"
    secret_file.write_text(STRONG + "\n", encoding="utf-8")  # trailing newline trimmed

    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("SECRET_KEY_FILE", str(secret_file))

    settings = Settings(_env_file=None)
    assert settings.SECRET_KEY == STRONG


def test_direct_env_takes_precedence_over_file(monkeypatch, tmp_path):
    secret_file = tmp_path / "secret_key"
    secret_file.write_text("value-from-file", encoding="utf-8")

    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("SECRET_KEY", "direct-env-secret-value-1234567890ab")
    monkeypatch.setenv("SECRET_KEY_FILE", str(secret_file))

    settings = Settings(_env_file=None)
    assert settings.SECRET_KEY == "direct-env-secret-value-1234567890ab"


def test_missing_file_is_ignored_gracefully(monkeypatch, tmp_path):
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://u:p@h/db")
    monkeypatch.setenv("SECRET_KEY", "fallback-secret-value-1234567890abcdef")
    monkeypatch.setenv("SECRET_KEY_FILE", str(tmp_path / "does-not-exist"))

    # Unreadable _FILE must not crash; the direct value remains.
    settings = Settings(_env_file=None)
    assert settings.SECRET_KEY == "fallback-secret-value-1234567890abcdef"
