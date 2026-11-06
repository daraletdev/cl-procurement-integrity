from pathlib import Path

import pytest

from cl_procurement_integrity.config import Settings


def test_defaults_do_not_require_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    for var in ("DATA_DIR", "MP_TICKET", "NEO4J_PASSWORD"):
        monkeypatch.delenv(var, raising=False)
    settings = Settings(_env_file=None)

    assert settings.data_dir == Path("data")
    assert settings.mp_ticket is None
    assert settings.neo4j_password is None


def test_env_overrides_and_secrets_are_masked(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_DIR", "/tmp/cpi")
    monkeypatch.setenv("MP_TICKET", "abc-123")
    settings = Settings(_env_file=None)

    assert settings.gold_dir == Path("/tmp/cpi/gold")
    assert settings.mp_ticket is not None
    assert settings.mp_ticket.get_secret_value() == "abc-123"
    assert "abc-123" not in repr(settings)


def test_bronze_partition_is_hive_style() -> None:
    settings = Settings(_env_file=None, data_dir=Path("data"))

    assert settings.bronze_partition("oc_bulk", 2025, 4) == Path(
        "data/bronze/oc_bulk/year=2025/month=04"
    )


def test_blank_env_values_fall_back_to_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DATA_DIR", "")
    monkeypatch.setenv("NEO4J_URI", "")
    settings = Settings(_env_file=None)

    assert settings.data_dir == Path("data")
    assert settings.neo4j_uri == "bolt://localhost:7687"
