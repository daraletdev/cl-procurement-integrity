"""Collusion screens over `gold.fct_quotation_bids`.

Each screen looks for a bidding pattern that coordination between suppliers would
produce, inside the buyer units of the baseline: the only ones where every quotation
that ended in an order was fetched, flagged as a case or not. Legitimate competitors
produce the same patterns, so a row is a reason to read the file of the processes,
never a finding of an agreement.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

import duckdb
import yaml
from pydantic import BaseModel, ConfigDict, Field

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.sql import literal

BIDS_NAME = "fct_quotation_bids.parquet"
SCREENS_DIR = "screens"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Baseline(_Strict):
    unidades_de_compra: list[str] = Field(min_length=1)


class CoverBids(_Strict):
    descripcion: str
    min_coincidencias: int = Field(ge=2)
    min_participacion_ganador: float = Field(gt=0, le=1)
    max_probabilidad_azar: float = Field(gt=0, le=1)


class WinnerRotation(_Strict):
    descripcion: str
    min_coincidencias: int = Field(ge=2)
    min_participacion_conjunta: float = Field(gt=0, le=1)
    min_participacion_menor: float = Field(gt=0, le=0.5)
    min_exceso_alternancia: float = Field(ge=0, le=1)


class CloseBids(_Strict):
    descripcion: str
    min_oferentes: int = Field(ge=2)
    max_coeficiente_variacion: float = Field(ge=0)


class LowestPriceNotSelected(_Strict):
    descripcion: str
    min_sobreprecio: float = Field(ge=0)


class Screens(_Strict):
    cotizaciones_de_relleno: CoverBids
    rotacion_de_ganadores: WinnerRotation
    ofertas_cercanas: CloseBids
    menor_precio_no_elegido: LowestPriceNotSelected


class ScreenSet(_Strict):
    id: str
    version: int
    vigente_desde: date
    norma: list[str] = Field(min_length=1)
    norma_verificada: bool
    descripcion: str
    linea_base: Baseline
    screens: Screens

    @property
    def key(self) -> str:
        return f"{self.id}@v{self.version}"


def load_screens(rules_dir: Path) -> ScreenSet:
    """The latest version of the screen definitions in `rules/screens/`."""
    versions = [
        ScreenSet.model_validate(yaml.safe_load(path.read_text(encoding="utf-8")))
        for path in sorted((rules_dir / SCREENS_DIR).glob("*.yaml"))
    ]
    if not versions:
        raise FileNotFoundError(f"no screen definitions in {rules_dir / SCREENS_DIR}")
    return max(versions, key=lambda screens: screens.version)


# Bids of the baseline units, the processes they belong to, and every pair of
# suppliers that quoted in the same process with a selected supplier.
_SCOPE_SQL = """
create temp table bids as
select *
from read_parquet($bids)
where list_contains($units, buyer_unit_code) and published_at >= $valid_from;

create temp table processes as
select
    quotation_code,
    any_value(buyer_unit_code) as buyer_unit_code,
    any_value(main_rubro_n1) as main_rubro_n1,
    any_value(published_at) as published_at,
    count(*) as bidders,
    count(*) filter (lowest_bid_clp > 0) as priced_bidders,
    min(lowest_bid_clp) filter (lowest_bid_clp > 0) as lowest_bid_clp,
    max(selected_bid_clp) as selected_bid_clp,
    max(supplier_code) filter (is_selected) as selected_supplier_code,
    max(supplier_name) filter (is_selected) as selected_supplier_name,
    stddev_pop(lowest_bid_clp) filter (lowest_bid_clp > 0)
        / avg(lowest_bid_clp) filter (lowest_bid_clp > 0) as bid_variation,
    count(lowest_bid_clp) filter (lowest_bid_clp > 0)
        - count(distinct lowest_bid_clp) filter (lowest_bid_clp > 0) as repeated_amounts
from bids
group by quotation_code;

create temp table pairs as
select
    a.supplier_code as supplier_a,
    b.supplier_code as supplier_b,
    a.is_selected as a_won,
    b.is_selected as b_won,
    quotation_code,
    processes.bidders,
    processes.buyer_unit_code,
    processes.published_at
from bids as a
inner join bids as b using (quotation_code)
inner join processes using (quotation_code)
where a.supplier_code < b.supplier_code and processes.selected_supplier_code is not null;

create temp table suppliers as
select
    supplier_code,
    any_value(supplier_name) as supplier_name,
    any_value(supplier_rut) as supplier_rut,
    count(*) as quotations,
    count(*) filter (is_selected) as wins
from bids
group by supplier_code;
"""

_COVER_BIDS_SQL = """
with oriented as (
    select supplier_a as bidder, supplier_b as rival, a_won as bidder_won,
        b_won as rival_won, bidders, buyer_unit_code
    from pairs
    union all
    select supplier_b, supplier_a, b_won, a_won, bidders, buyer_unit_code
    from pairs
),

together as (
    select
        bidder,
        rival,
        count(*) as quotations_together,
        count(*) filter (bidder_won) as bidder_wins,
        count(*) filter (rival_won) as rival_wins,
        -- Chance of winning none if every bidder had the same chance in each process.
        exp(sum(ln(1 - 1.0 / bidders))) as chance_of_no_win,
        count(distinct buyer_unit_code) as buyer_units
    from oriented
    group by bidder, rival
)

select
    together.bidder as supplier_code,
    loser.supplier_name,
    loser.supplier_rut,
    together.rival as winner_code,
    winner.supplier_name as winner_name,
    winner.supplier_rut as winner_rut,
    together.quotations_together,
    together.rival_wins as winner_wins,
    together.chance_of_no_win,
    together.buyer_units,
    loser.quotations as supplier_quotations,
    loser.wins as supplier_wins
from together
inner join suppliers as loser on together.bidder = loser.supplier_code
inner join suppliers as winner on together.rival = winner.supplier_code
where together.quotations_together >= $min_coincidencias
    and together.bidder_wins = 0
    and together.rival_wins >= $min_participacion_ganador * together.quotations_together
    and together.chance_of_no_win <= $max_probabilidad_azar
order by together.chance_of_no_win, supplier_code, winner_code
"""

_WINNER_ROTATION_SQL = """
with turns as (
    select
        *,
        lag(a_won) over (
            partition by supplier_a, supplier_b order by published_at, quotation_code
        ) as a_won_before
    from pairs
    where a_won or b_won
),

switches as (
    select
        supplier_a,
        supplier_b,
        count(*) filter (a_won) as wins_a,
        count(*) filter (b_won) as wins_b,
        count(*) filter (a_won <> a_won_before) / nullif(count(a_won_before), 0) as alternation
    from turns
    group by supplier_a, supplier_b
),

together as (
    select supplier_a, supplier_b, count(*) as quotations_together,
        count(distinct buyer_unit_code) as buyer_units
    from pairs
    group by supplier_a, supplier_b
),

shares as (
    select
        *,
        wins_a / (wins_a + wins_b) as share_a,
        -- How often the winner would change if the two won independently at these rates.
        2 * (wins_a / (wins_a + wins_b)) * (wins_b / (wins_a + wins_b)) as expected_alternation
    from switches
    inner join together using (supplier_a, supplier_b)
)

select
    shares.supplier_a,
    a.supplier_name as supplier_a_name,
    a.supplier_rut as supplier_a_rut,
    shares.supplier_b,
    b.supplier_name as supplier_b_name,
    b.supplier_rut as supplier_b_rut,
    shares.quotations_together,
    shares.wins_a,
    shares.wins_b,
    shares.alternation,
    shares.expected_alternation,
    shares.buyer_units
from shares
inner join suppliers as a on shares.supplier_a = a.supplier_code
inner join suppliers as b on shares.supplier_b = b.supplier_code
where shares.quotations_together >= $min_coincidencias
    and shares.wins_a + shares.wins_b
        >= $min_participacion_conjunta * shares.quotations_together
    and least(shares.wins_a, shares.wins_b)
        >= $min_participacion_menor * shares.quotations_together
    and shares.alternation - shares.expected_alternation >= $min_exceso_alternancia
order by shares.alternation - shares.expected_alternation desc, supplier_a, supplier_b
"""

_CLOSE_BIDS_SQL = """
select
    quotation_code, buyer_unit_code, main_rubro_n1, published_at, priced_bidders as bidders,
    lowest_bid_clp, bid_variation, repeated_amounts, selected_supplier_code,
    selected_supplier_name
from processes
where priced_bidders >= $min_oferentes and bid_variation <= $max_coeficiente_variacion
order by bid_variation, quotation_code
"""

_LOWEST_PRICE_SQL = """
select
    quotation_code, buyer_unit_code, main_rubro_n1, published_at, bidders, lowest_bid_clp,
    selected_bid_clp, selected_bid_clp / lowest_bid_clp - 1 as premium,
    selected_supplier_code, selected_supplier_name
from processes
where bidders >= 2 and selected_bid_clp > lowest_bid_clp * (1 + $min_sobreprecio)
order by premium desc, quotation_code
"""

# What is ordinary in each product class of the baseline, to read the screens against.
_BASELINES_SQL = """
select
    coalesce(main_rubro_n1, 'Sin clasificar') as main_rubro_n1,
    count(*) as quotations,
    count(*) filter (bidders = 1) as single_bidder,
    median(bidders) as median_bidders,
    count(*) filter (bidders >= 2 and selected_supplier_code is not null) as contested,
    count(*) filter (bidders >= 2 and selected_bid_clp > lowest_bid_clp * (1 + $min_sobreprecio))
        as lowest_price_not_selected,
    count(*) filter (priced_bidders >= $min_oferentes) as with_enough_bidders,
    count(*) filter (
        priced_bidders >= $min_oferentes and bid_variation <= $max_coeficiente_variacion
    ) as close_bids
from processes
group by all
order by quotations desc, main_rubro_n1
"""

# Output name, query and the screen whose parameters it takes.
_OUTPUTS: list[tuple[str, str, tuple[str, ...]]] = [
    ("collusion_cover_bids", _COVER_BIDS_SQL, ("cotizaciones_de_relleno",)),
    ("collusion_winner_rotation", _WINNER_ROTATION_SQL, ("rotacion_de_ganadores",)),
    ("collusion_close_bids", _CLOSE_BIDS_SQL, ("ofertas_cercanas",)),
    ("collusion_lowest_price_not_selected", _LOWEST_PRICE_SQL, ("menor_precio_no_elegido",)),
    ("collusion_baselines", _BASELINES_SQL, ("ofertas_cercanas", "menor_precio_no_elegido")),
]


@dataclass(frozen=True)
class Summary:
    screens: str
    quotations: int
    suppliers: int
    rows: dict[str, int]


def _parameters(screens: ScreenSet, names: tuple[str, ...], query: str) -> dict[str, Any]:
    values: dict[str, Any] = {}
    for name in names:
        values.update(getattr(screens.screens, name).model_dump(exclude={"descripcion"}))
    return {key: value for key, value in values.items() if f"${key}" in query}


def detect(settings: Settings, screens: ScreenSet) -> Summary:
    """Run every screen over the baseline and write one Parquet file per screen."""
    output = settings.detection_dir
    output.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect()
    try:
        for statement in _SCOPE_SQL.split(";"):
            if not statement.strip():
                continue
            scope = {
                "bids": str(settings.gold_dir / BIDS_NAME),
                "units": screens.linea_base.unidades_de_compra,
                "valid_from": screens.vigente_desde,
            }
            con.execute(statement, {k: v for k, v in scope.items() if f"${k}" in statement})
        rows: dict[str, int] = {}
        for name, query, screen_names in _OUTPUTS:
            con.execute(
                f"create temp table {name} as select "
                f"{literal(screens.id)} as screen_id, {screens.version} as screen_version, "
                f"result.* from ({query}) as result",
                _parameters(screens, screen_names, query),
            )
            con.execute(
                f"copy {name} to {literal(output / f'{name}.parquet')} "
                "(format parquet, compression zstd)"
            )
            rows[name] = _count(con, name)
        return Summary(screens.key, _count(con, "processes"), _count(con, "suppliers"), rows)
    finally:
        con.close()


def _count(con: duckdb.DuckDBPyConnection, table: str) -> int:
    row = con.execute(f"select count(*) from {table}").fetchone()
    assert row is not None
    return int(row[0])
