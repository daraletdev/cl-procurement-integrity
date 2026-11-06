"""Graph extraction, load checks and neighbourhoods, without a running Neo4j."""

import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import duckdb
import pytest

from cl_procurement_integrity.config import Settings
from cl_procurement_integrity.graph import analytics, extract, load


@pytest.fixture(scope="module")
def settings(tmp_path_factory: pytest.TempPathFactory) -> Settings:
    data_dir = tmp_path_factory.mktemp("data")
    for layer in ("gold", "silver", "detection"):
        (data_dir / layer).mkdir()
    con = duckdb.connect()
    tables = {
        "detection/fragmentation_cases": """
            select * from (values
                ('FRAG-HIGH', 'fragmentacion_compra_agil', 2, 0.9, 2, 180.0,
                 date '2025-03-01', date '2025-03-02', 'Producto'),
                ('FRAG-LOW', 'fragmentacion_compra_agil', 2, 0.3, 2, 120.0,
                 date '2025-04-01', date '2025-04-02', 'Producto')
            ) as t(case_id, rule_id, rule_version, score, order_count, total_amount_utm,
                   first_sent_date, last_sent_date, main_product_name)
        """,
        "detection/fragmentation_case_orders": """
            select * from (
                values ('FRAG-HIGH', 1), ('FRAG-HIGH', 2), ('FRAG-LOW', 3), ('FRAG-LOW', 4)
            ) as t(case_id, order_id)
        """,
        "gold/fct_purchase_orders": """
            select
                order_id, order_id || '-AG25' as order_code, 'https://example.test' as order_url,
                date '2025-03-01' as sent_date, 6000000.0 as total_amount_clp,
                90.0 as total_amount_utm, buyer_unit_code, supplier_code,
                'Producto' as main_product_name
            from (values (1, 'U1', 'S1'), (2, 'U1', 'S1'), (3, 'U2', 'S2'), (4, 'U2', 'S2'),
                         (5, 'U3', 'S3'), (6, 'U9', 'S9'))
                as t(order_id, buyer_unit_code, supplier_code)
        """,
        "gold/dim_buyer_units": """
            select code as buyer_unit_code, 'Unidad ' || code as buyer_unit_name,
                   'Organismo' as buyer_org_name, 'Salud' as buyer_sector, 'Región' as buyer_region
            from (values ('U1'), ('U2'), ('U3'), ('U9')) as t(code)
        """,
        "gold/dim_suppliers": """
            select code as supplier_code, 'Proveedor ' || code as supplier_name,
                   '1-9' as supplier_rut
            from (values ('S1'), ('S2'), ('S3'), ('S9')) as t(code)
        """,
        # Q1 belongs to an order of the scoped case; Q2 ended in order 5, outside any case.
        "gold/fct_quotations": """
            select
                code as quotation_code, order_id, 'Cotización' as quotation_name,
                timestamp '2025-02-27 10:00' as published_at,
                timestamp '2025-02-28 10:00' as closed_at, 24.0 as hours_open,
                99.0 as budget_utm, 2 as bidder_count, true as selected_is_lowest
            from (values ('Q1', 1), ('Q2', 5)) as t(code, order_id)
        """,
        # S1 bids twice on Q1; SX only ever quoted, so the bulk files do not know it.
        "silver/quotation_bids": """
            select * from (values
                ('Q1', 'S1', 'Proveedor S1', '1-9', 6100000.0, false),
                ('Q1', 'S1', 'Proveedor S1', '1-9', 6000000.0, true),
                ('Q1', 'SX', 'Solo Cotiza', '3-5', 6500000.0, false),
                ('Q2', 'S3', 'Proveedor S3', '1-9', 5000000.0, true),
                ('Q2', 'SX', 'Solo Cotiza', '3-5', 5500000.0, false)
            ) as t(quotation_code, supplier_code, supplier_name, supplier_rut, total_amount,
                   is_selected)
        """,
    }
    for name, query in tables.items():
        con.execute(f"copy ({query}) to '{data_dir / name}.parquet' (format parquet)")
    con.close()
    return Settings(_env_file=None, data_dir=data_dir)


def _tables(settings: Settings) -> dict[str, list[dict[str, Any]]]:
    return {table.name: table.rows for table in extract.extract(settings, min_score=0.6)}


def test_graph_holds_scoped_cases_their_orders_and_every_fetched_quotation(
    settings: Settings,
) -> None:
    tables = _tables(settings)

    assert [row["id"] for row in tables["Case"]] == ["FRAG-HIGH"]
    # Orders 1 and 2 come from the case and 5 from quotation Q2; 3, 4 and 6 stay out.
    assert [row["id"] for row in tables["Order"]] == [1, 2, 5]
    assert [row["code"] for row in tables["BuyerUnit"]] == ["U1", "U3"]
    assert [row["code"] for row in tables["Quotation"]] == ["Q1", "Q2"]
    assert tables["REQUESTED"] == [
        {"buyer_unit_code": "U1", "quotation_code": "Q1"},
        {"buyer_unit_code": "U3", "quotation_code": "Q2"},
    ]


def test_suppliers_that_only_quoted_are_named_from_the_api(settings: Settings) -> None:
    suppliers = {row["code"]: row for row in _tables(settings)["Supplier"]}

    assert sorted(suppliers) == ["S1", "S3", "SX"]
    assert suppliers["SX"] == {
        "code": "SX",
        "name": "Solo Cotiza",
        "rut": "3-5",
        "in_bulk_files": False,
    }
    assert suppliers["S1"]["in_bulk_files"] is True


def test_several_bids_of_one_supplier_are_one_relationship(settings: Settings) -> None:
    bids = {
        (row["supplier_code"], row["quotation_code"]): row for row in _tables(settings)["BID_ON"]
    }

    assert len(bids) == 4
    assert bids["S1", "Q1"]["bids"] == 2
    assert bids["S1", "Q1"]["lowest_total_amount"] == 6000000.0
    assert bids["S1", "Q1"]["selected"] is True


def test_every_relationship_has_both_ends_among_the_nodes(settings: Settings) -> None:
    tables = _tables(settings)
    keys = {
        "buyer_unit_code": {row["code"] for row in tables["BuyerUnit"]},
        "supplier_code": {row["code"] for row in tables["Supplier"]},
        "quotation_code": {row["code"] for row in tables["Quotation"]},
        "order_id": {row["id"] for row in tables["Order"]},
        "case_id": {row["id"] for row in tables["Case"]},
    }
    for table in extract.extract(settings, min_score=0.6):
        if table.kind != "relationship":
            continue
        for row in table.rows:
            for column, known in keys.items():
                assert column not in row or row[column] in known, (table.name, row)


class _FakeDriver:
    """Counts created rows per table; `lose` drops rows to imitate a missing end node."""

    def __init__(self, lose: dict[str, int] | None = None) -> None:
        self.created: dict[str, int] = {}
        self.batches: list[int] = []
        self._lose = lose or {}

    def session(self) -> "_FakeDriver":
        return self

    def __enter__(self) -> "_FakeDriver":
        return self

    def __exit__(self, *_: object) -> None:
        return None

    def run(self, _: str) -> SimpleNamespace:
        return SimpleNamespace(consume=lambda: None)

    def execute_query(self, query: str, **parameters: Any) -> SimpleNamespace:
        if "rows" in parameters:
            name = next(
                name
                for name in sorted(self._names, key=len, reverse=True)
                if f":{name}" in query.split("CREATE")[1]
            )
            self.batches.append(len(parameters["rows"]))
            self.created[name] = self.created.get(name, 0) + len(parameters["rows"])
            return SimpleNamespace(records=[])
        if "count(n)" in query:
            name = query.split("n:")[1].split(")")[0].split("]")[0]
            return SimpleNamespace(
                records=[{"total": self.created.get(name, 0) - self._lose.get(name, 0)}]
            )
        return SimpleNamespace(records=[])

    _names: list[str] = []


def test_load_goes_in_batches_and_confirms_the_counts(settings: Settings) -> None:
    tables = extract.extract(settings, min_score=0.6)
    driver = _FakeDriver()
    driver._names = [table.name for table in tables]

    loaded = load.load(driver, tables, batch_size=2)  # type: ignore[arg-type]

    assert loaded == {table.name: len(table.rows) for table in tables}
    assert max(driver.batches) == 2


def test_load_fails_when_neo4j_holds_fewer_rows_than_extracted(settings: Settings) -> None:
    tables = extract.extract(settings, min_score=0.6)
    driver = _FakeDriver(lose={"BID_ON": 1})
    driver._names = [table.name for table in tables]

    with pytest.raises(load.LoadMismatch, match="BID_ON"):
        load.load(driver, tables)  # type: ignore[arg-type]


def test_case_neighbourhood_counts_related_cases_and_rivals(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    cases = [
        {
            "case_id": "A",
            "buyer_unit_code": "U1",
            "supplier_code": "S1",
            "orders": 3,
            "quotations": 2,
        },
        {
            "case_id": "B",
            "buyer_unit_code": "U1",
            "supplier_code": "S1",
            "orders": 2,
            "quotations": 0,
        },
        {
            "case_id": "C",
            "buyer_unit_code": "U2",
            "supplier_code": "S1",
            "orders": 2,
            "quotations": 0,
        },
        {
            "case_id": "D",
            "buyer_unit_code": "U1",
            "supplier_code": "S2",
            "orders": 2,
            "quotations": 0,
        },
    ]
    rivals = [
        {
            "case_id": "A",
            "rivals": [{"supplier_code": "S9", "supplier_name": "Otro", "quotations": 2}],
        }
    ]
    answers = iter([cases, rivals])
    monkeypatch.setattr(analytics, "_query", lambda *_, **__: next(answers))
    suppliers = [
        {
            "supplier_code": "S1",
            "co_bidders": 4,
            "community": 7,
            "community_size": 5,
            "pagerank_rank": 1,
        }
    ]

    by_case = {
        row["case_id"]: row
        for row in analytics.case_neighborhoods(None, suppliers)  # type: ignore[arg-type]
    }

    assert (by_case["A"]["supplier_cases"], by_case["A"]["supplier_buyer_units"]) == (3, 2)
    assert (by_case["A"]["buyer_unit_cases"], by_case["A"]["buyer_unit_suppliers"]) == (3, 2)
    assert by_case["A"]["pair_cases"] == 2
    assert by_case["A"]["rival_count"] == 1
    assert json.loads(by_case["A"]["rivals"])[0]["supplier_code"] == "S9"
    assert by_case["A"]["supplier_community_size"] == 5
    # S2 never quoted in the graph: no community, no rank.
    assert by_case["D"]["supplier_community"] is None
    assert by_case["D"]["rival_count"] == 0


def test_results_are_written_with_a_fixed_schema_even_when_empty(tmp_path: Path) -> None:
    path = analytics.write_parquet(tmp_path, analytics.SUPPLIER_METRICS_NAME, [])

    columns = [row[0] for row in duckdb.sql(f"describe select * from '{path}'").fetchall()]
    assert columns[0] == "supplier_code" and "pagerank_rank" in columns
