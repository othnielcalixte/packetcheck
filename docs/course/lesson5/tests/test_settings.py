"""Tests for settings.py.

Two pytest helpers appear here. You get them just by naming them as inputs:
    monkeypatch   changes environment variables for ONE test, then puts them back
    tmp_path      a brand-new empty folder for ONE test (a Path)
Together they make sure a test never reads YOUR real .env or your real key."""

import pytest

from packetcheck.settings import Settings

# Every name settings.py reads. Tests start by removing them all, so nothing
# left over in your terminal (or from another test) can change the result.
ALL_NAMES = ["PROVIDER", "MODEL", "BASE_URL", "API_KEY", "API_VERSION", "AUTH_HEADER",
             "STRUCTURED_MODE", "TEMPERATURE", "NUM_CTX", "MAX_TOKENS", "CHUNK_CHARS",
             "MAX_RPM", "OUTPUT_DIR", "PROFILE", "INTRO"]


def start_clean(monkeypatch, folder):
    """Run the test from an empty folder (so no .env) with no settings set."""
    monkeypatch.chdir(folder)                       # like "cd folder", for this test only
    for name in ALL_NAMES:
        monkeypatch.delenv(name, raising=False)     # raising=False: fine if it wasn't set


def test_defaults_when_nothing_is_set(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    settings = Settings.load()
    assert settings.provider == "claude"
    assert settings.max_tokens == 8192
    assert settings.temperature is None             # empty = don't send a temperature
    assert settings.profile == "open"
    assert settings.intro is True


def test_reads_the_env_file(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    env_text = "PROVIDER=Fake\nMODEL=fake\nMAX_TOKENS=4000\nTEMPERATURE=0\nPROFILE=PPAP\nINTRO=off\n"
    (tmp_path / ".env").write_text(env_text, encoding="utf-8")
    settings = Settings.load()
    assert settings.provider == "fake"              # made lowercase
    assert settings.max_tokens == 4000              # text "4000" became the number 4000
    assert settings.temperature == 0.0              # "0" is a real value, not "nothing"
    assert settings.profile == "ppap"
    assert settings.intro is False


def test_a_real_environment_variable_beats_the_env_file(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    (tmp_path / ".env").write_text("MODEL=from-the-file\n", encoding="utf-8")
    monkeypatch.setenv("MODEL", "from-the-terminal")
    assert Settings.load().model == "from-the-terminal"


def test_the_key_is_hidden_when_printed(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    monkeypatch.setenv("API_KEY", "sk-ant-secret-1234567890")
    shown = Settings.load().masked()
    assert shown["api_key"] == "sk-a...90"
    assert "secret" not in str(shown)               # nowhere in the printed settings


def test_a_short_key_is_hidden_completely(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    monkeypatch.setenv("API_KEY", "abc123")
    assert Settings.load().masked()["api_key"] == "***"


def test_a_typo_in_a_number_gives_a_clear_error(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    monkeypatch.setenv("MAX_TOKENS", "8k")
    # pytest.raises: this test PASSES only if the code raises this error
    with pytest.raises(ValueError, match="MAX_TOKENS"):
        Settings.load()


def test_an_unknown_provider_is_refused(monkeypatch, tmp_path):
    start_clean(monkeypatch, tmp_path)
    monkeypatch.setenv("PROVIDER", "cluade")
    with pytest.raises(ValueError, match="not one of"):
        Settings.load()
