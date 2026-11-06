"""Runtime settings, read from the environment or a local `.env` file."""

from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    # Blank entries (as in a freshly copied .env.example) fall back to the defaults.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    data_dir: Path = Path("data")
    dbt_dir: Path = Path("dbt")
    rules_dir: Path = Path("rules")

    # Mercado Público API ticket (personal, requested with Clave Única).
    mp_ticket: SecretStr | None = None

    # Requests per API and day this project allows itself, under the publisher's 10,000.
    mp_daily_request_limit: int = 9000

    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: SecretStr | None = None

    @property
    def bronze_dir(self) -> Path:
        return self.data_dir / "bronze"

    @property
    def silver_dir(self) -> Path:
        return self.data_dir / "silver"

    @property
    def gold_dir(self) -> Path:
        return self.data_dir / "gold"

    @property
    def state_dir(self) -> Path:
        return self.data_dir / "state"

    @property
    def detection_dir(self) -> Path:
        return self.data_dir / "detection"

    @property
    def dossiers_dir(self) -> Path:
        return self.data_dir / "dossiers"

    @property
    def graph_dir(self) -> Path:
        return self.data_dir / "graph"

    def bronze_partition(self, source: str, year: int, month: int) -> Path:
        """Hive-style partition directory for one source and month of raw data."""
        return self.bronze_dir / source / f"year={year}" / f"month={month:02d}"
