"""Versioned detection rules, loaded from `rules/*.yaml`.

A rule is data: its threshold, validity period, legal basis, parameters and signal
weights live in one file per version, and each case records which version produced it.
"""

from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Literal, TypeVar

import yaml
from pydantic import BaseModel, ConfigDict, Field, model_validator

# Columns of `gold.fct_purchase_orders` a rule may group orders by.
GroupColumn = Literal["buyer_unit_code", "buyer_org_code", "supplier_code", "main_product_code"]

SignalName = Literal[
    "exceso_sobre_umbral",
    "ordenes_mismo_dia",
    "cercania_al_tope",
    "montos_identicos",
    "cantidad_ordenes",
]
SIGNALS: tuple[SignalName, ...] = (
    "exceso_sobre_umbral",
    "ordenes_mismo_dia",
    "cercania_al_tope",
    "montos_identicos",
    "cantidad_ordenes",
)


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Parameters(_Strict):
    tipo_orden: str
    agrupar_por: list[GroupColumn] = Field(min_length=1)
    ventana_dias: int = Field(ge=0)
    min_ordenes: int = Field(ge=2)
    estados_excluidos: list[str] = []


class Signal(_Strict):
    peso: float = Field(ge=0, le=1)
    descripcion: str


class Mitigant(_Strict):
    id: str
    descripcion: str
    # No mitigant can be checked from the bulk data yet; each needs the case file.
    evaluacion: Literal["manual"]


class Rule(_Strict):
    id: str
    version: int
    vigente_desde: date
    vigente_hasta: date | None
    umbral_utm: float = Field(gt=0)
    norma: list[str] = Field(min_length=1)
    norma_verificada: bool
    descripcion: str
    parametros: Parameters
    senales: dict[SignalName, Signal]
    atenuantes: list[Mitigant]

    @model_validator(mode="after")
    def _check(self) -> Rule:
        if set(self.senales) != set(SIGNALS):
            raise ValueError(f"signals must be exactly {sorted(SIGNALS)}")
        total = sum(signal.peso for signal in self.senales.values())
        if abs(total - 1) > 1e-9:
            raise ValueError(f"signal weights must add up to 1, got {total}")
        if self.vigente_hasta is not None and self.vigente_hasta < self.vigente_desde:
            raise ValueError("vigente_hasta is before vigente_desde")
        return self

    @property
    def key(self) -> str:
        return f"{self.id}@v{self.version}"


class AnnualParameters(_Strict):
    tipo_orden: str
    agrupar_por: list[GroupColumn] = Field(min_length=1)
    # Column of `silver.order_lines` that says which rubro a line belongs to.
    nivel_rubro: Literal["category_code", "rubro_n1", "rubro_n2", "rubro_n3"]
    min_ordenes: int = Field(ge=2)
    min_meses: int = Field(ge=1, le=12)
    estados_excluidos: list[str] = []
    cercania_al_tope: float = Field(gt=0, le=1)
    proporcion_prioritaria: float = Field(gt=0, le=1)


class AnnualRule(_Strict):
    """A rule over a calendar year of purchases in one rubro, not over a run of orders."""

    id: str
    version: int
    vigente_desde: date
    vigente_hasta: date | None
    umbral_utm: float = Field(gt=0)
    norma: list[str] = Field(min_length=1)
    norma_verificada: bool
    descripcion: str
    parametros: AnnualParameters
    atenuantes: list[Mitigant]

    @model_validator(mode="after")
    def _check(self) -> AnnualRule:
        if self.vigente_hasta is not None and self.vigente_hasta < self.vigente_desde:
            raise ValueError("vigente_hasta is before vigente_desde")
        return self

    @property
    def key(self) -> str:
        return f"{self.id}@v{self.version}"


Versioned = TypeVar("Versioned", Rule, AnnualRule)


def load_rules(directory: Path) -> list[Rule]:
    """Every rule version in `directory`, checked so versions of a rule never overlap."""
    return _load(directory, Rule)


def load_annual_rules(directory: Path) -> list[AnnualRule]:
    """Every annual rule version in `directory`, with the same checks as `load_rules`."""
    return _load(directory, AnnualRule)


def _load(directory: Path, model: type[Versioned]) -> list[Versioned]:
    rules = [
        model.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in sorted(directory.glob("*.yaml"))
    ]
    rules.sort(key=lambda rule: (rule.id, rule.vigente_desde))
    for earlier, later in zip(rules, rules[1:], strict=False):
        if earlier.id != later.id:
            continue
        if earlier.version == later.version:
            raise ValueError(f"{earlier.key} is defined twice")
        if earlier.vigente_hasta is None or earlier.vigente_hasta >= later.vigente_desde:
            raise ValueError(f"{earlier.key} and {later.key} overlap in time")
    return rules
