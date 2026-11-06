from datetime import date
from pathlib import Path
from typing import Any

import pytest
import yaml
from pydantic import ValidationError

from cl_procurement_integrity.detection.rules import Rule, load_rules

RULES_DIR = Path("rules")


def _definition(**changes: Any) -> dict[str, Any]:
    path = RULES_DIR / "fragmentacion-compra-agil-v2.yaml"
    definition: dict[str, Any] = yaml.safe_load(path.read_text(encoding="utf-8"))
    return {**definition, **changes}


def test_published_rules_switch_threshold_on_the_legal_date() -> None:
    first, second = load_rules(RULES_DIR)

    assert (first.key, first.umbral_utm) == ("fragmentacion_compra_agil@v1", 30)
    assert (second.key, second.umbral_utm) == ("fragmentacion_compra_agil@v2", 100)
    assert first.vigente_hasta == date(2024, 12, 11)
    assert second.vigente_desde == date(2024, 12, 12)
    assert second.vigente_hasta is None


def test_signal_weights_must_add_up_to_one() -> None:
    signals = _definition()["senales"]
    signals["cantidad_ordenes"]["peso"] = 0.5

    with pytest.raises(ValidationError, match="add up to 1"):
        Rule.model_validate(_definition(senales=signals))


def test_unknown_fields_are_rejected() -> None:
    with pytest.raises(ValidationError):
        Rule.model_validate(_definition(umbral="100"))


def test_versions_of_a_rule_cannot_overlap(tmp_path: Path) -> None:
    for version, start in ((1, "2024-01-01"), (2, "2024-06-01")):
        definition = _definition(version=version, vigente_desde=start, vigente_hasta=None)
        (tmp_path / f"v{version}.yaml").write_text(yaml.safe_dump(definition), encoding="utf-8")

    with pytest.raises(ValueError, match="overlap"):
        load_rules(tmp_path)
