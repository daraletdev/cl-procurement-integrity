"""End-to-end build of silver and gold over a small synthetic bronze layer."""

import hashlib
import json
import re
from pathlib import Path

import duckdb
import pytest

from cl_procurement_integrity import cli
from cl_procurement_integrity.ingest import compra_agil
from cl_procurement_integrity.ingest.api import PayloadStore, Response
from cl_procurement_integrity.schemas.gold import FCT_QUOTATIONS_COLUMNS

STAGING_MODEL = Path("dbt/models/staging/stg_oc_bulk__lines.sql")

ORDER = {
    "CodigoAbreviadoTipoOC": "AG",
    "Estado": "Aceptada",
    "EsCompraAgil": "Si",
    "TipoMonedaOC": "CLP",
    "CodigoUnidadCompra": "4286",
    "CodigoProveedor": "77",
}


def _write_partition(data_dir: Path, period: str, rows: list[dict[str, str]]) -> None:
    # Every double-quoted identifier in the staging model is a column of the bulk file.
    columns = sorted(set(re.findall(r'"([^"]+)"', STAGING_MODEL.read_text(encoding="utf-8"))))
    year, month = period.split("-")
    partition = data_dir / "bronze" / "oc_bulk" / f"year={year}" / f"month={month}"
    partition.mkdir(parents=True)
    con = duckdb.connect()
    definition = ", ".join(f'"{column}" VARCHAR' for column in columns)
    con.execute(f"CREATE TABLE lines ({definition})")
    for row in rows:
        con.execute(
            f"INSERT INTO lines VALUES ({', '.join('?' for _ in columns)})",
            [row.get(column, "NA") for column in columns],
        )
    con.execute(f"COPY lines TO '{partition / 'data.parquet'}' (FORMAT parquet)")
    con.close()


QUOTATION = {
    "codigo": "1-9-COT25",
    "nombre": "Mantención",
    "estado": {"codigo": "proveedor_seleccionado"},
    "convocatoria": {"descripcion": "Primer llamado"},
    "fechas": {"fecha_publicacion": "2025-02-06 12:00", "fecha_cierre": "2025-02-07 12:30"},
    "presupuesto": {"moneda": "CLP", "monto_disponible_clp": 6729400},
    "descripcion": "Si el monto supera las 100 UTM, cotizar a $1.",
    "id_orden_compra": 1,
    "productos_solicitados": [
        {"codigo_producto": 42, "cantidad": 190, "unidad_medida": "EA"},
        {"codigo_producto": 7, "cantidad": 1, "unidad_medida": "EA"},
    ],
    "resumen": {"total_ofertas_recibidas": 2},
    "documentos": [{"id": 1, "nombre": "BASES COMPRA AGIL.docx"}],
    "proveedores_cotizando": [
        {
            "id_cotizacion": 501,
            "codigo_empresa": "77",
            "razon_social": "Proveedor Uno",
            "es_emt": 1,
            "fecha_creacion": "2025-02-06T15:00:00Z",
            "valor_neto": 113099,
            "monto_total": 134588,
            "proveedor_seleccionado": 1,
        },
        {
            "id_cotizacion": 502,
            "codigo_empresa": "88",
            "razon_social": "Proveedor Dos",
            "es_emt": 0,
            "fecha_creacion": "2025-02-06T16:00:00Z",
            "valor_neto": 100000,
            "monto_total": 119000,
            "proveedor_seleccionado": 0,
            "estado": 3,
            "justificacion_inadmisibilidad": "No adjunta ficha técnica",
        },
    ],
}


def _write_quotation(data_dir: Path) -> None:
    store = PayloadStore(data_dir / "bronze", compra_agil.DETAIL_SOURCE)
    # An older response for the same code and a code the API does not know.
    store.add("1-9-COT25", Response(200, json.dumps({"payload": {"codigo": "1-9-COT25"}})))
    store.flush()
    store.add("1-9-COT25", Response(200, json.dumps({"payload": QUOTATION})))
    store.add("9-9-COT25", Response(404, json.dumps({"payload": None})))
    store.flush()


@pytest.fixture(scope="module")
def built(tmp_path_factory: pytest.TempPathFactory) -> Path:
    data_dir = tmp_path_factory.mktemp("data")
    february = {
        **ORDER,
        "ID": "1",
        "Codigo": "1-1-AG25",
        "Nombre": "Orden de Compra generada por invitación a compra ágil: 1-9-COT25 A",
        "FechaEnvio": "2025-02-10",
        "MontoTotalOC": "134588",
        "MontoTotalOC_PesosChilenos": "134588",
        "TotalNetoOC": "113099,16",
    }
    line_a = {**february, "IDItem": "10", "codigoProductoONU": "111", "totalLineaNeto": "100000"}
    line_b = {**february, "IDItem": "11", "codigoProductoONU": "222", "totalLineaNeto": "13099,16"}
    # Same visible code as order 1, but a different order: other id, month and currency.
    march = {
        **ORDER,
        "ID": "2",
        "Codigo": "1-1-AG25",
        "FechaEnvio": "2025-03-05",
        "TipoMonedaOC": "USD",
        "MontoTotalOC": "300,5",
        "MontoTotalOC_PesosChilenos": "3e+05",
        "TotalNetoOC": "150,25",
        "IDItem": "20",
        "totalLineaNeto": "150,25",
    }
    without_items = {
        **ORDER,
        "ID": "3",
        "Codigo": "1-2-AG25",
        "FechaEnvio": "2025-03-06",
        "MontoTotalOC": "1000",
        "MontoTotalOC_PesosChilenos": "1000",
        "TotalNetoOC": "840",
    }
    _write_partition(data_dir, "2025-02", [line_a, line_b, line_b])
    _write_partition(data_dir, "2025-03", [march, without_items])
    _write_quotation(data_dir)

    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setenv("DATA_DIR", str(data_dir))
    try:
        assert cli.main(["build"]) == 0
    finally:
        monkeypatch.undo()
    return data_dir


def _rows(data_dir: Path, layer: str, model: str, columns: str) -> list[tuple[object, ...]]:
    return duckdb.sql(
        f"SELECT {columns} FROM '{data_dir / layer / model}.parquet' ORDER BY 1"
    ).fetchall()


def test_orders_are_keyed_by_id_not_by_code(built: Path) -> None:
    assert _rows(built, "silver", "orders", "order_id, order_code, quotation_code") == [
        (1, "1-1-AG25", "1-9-COT25"),
        (2, "1-1-AG25", None),
        (3, "1-2-AG25", None),
    ]


def test_repeated_lines_collapse_and_orders_without_items_have_none(built: Path) -> None:
    assert _rows(built, "silver", "order_lines", "line_id, order_id, line_net_amount") == [
        (10, 1, 100000.0),
        (11, 1, 13099.16),
        (20, 2, 150.25),
    ]


def test_fact_counts_each_order_once_in_utm_of_its_month(built: Path) -> None:
    columns = "order_id, total_amount_clp, utm_clp, total_amount_utm, line_count, main_product_code"
    assert _rows(built, "gold", "fct_purchase_orders", columns) == [
        (1, 134588.0, 67294, 2.0, 2, "111"),
        (2, 300000.0, 68034, pytest.approx(300000 / 68034), 1, None),
        (3, 1000.0, 68034, pytest.approx(1000 / 68034), 0, None),
    ]


def test_net_amount_is_converted_to_pesos(built: Path) -> None:
    assert _rows(built, "gold", "fct_purchase_orders", "order_id, net_amount_clp") == [
        (1, 113099.16),
        (2, pytest.approx(150.25 * 300000 / 300.5)),
        (3, 840.0),
    ]


def test_quotation_keeps_the_latest_response_and_describes_the_process(built: Path) -> None:
    columns = (
        "quotation_code, order_id, hours_open, budget_utm, bidder_count, "
        "selected_supplier_name, selected_is_lowest"
    )
    assert _rows(built, "gold", "fct_quotations", columns) == [
        ("1-9-COT25", 1, 24.5, pytest.approx(6729400 / 67294), 2, "Proveedor Uno", False)
    ]
    request = "requested_lines, unit_quantities_only, mentions_cap, request_key"
    assert _rows(built, "gold", "fct_quotations", request) == [
        (2, False, True, hashlib.md5(b"42:190:EA|7:1:EA").hexdigest())
    ]
    assert _rows(built, "gold", "fct_quotations", "document_names") == [
        (["BASES COMPRA AGIL.docx"],)
    ]
    assert _rows(built, "gold", "fct_quotations", "rejected_bid_count, lowest_bid_rejection") == [
        (1, "No adjunta ficha técnica")
    ]
    assert _rows(built, "silver", "quotation_bids", "bid_id, supplier_code, is_selected") == [
        (501, "77", True),
        (502, "88", False),
    ]


def test_the_empty_quotations_contract_matches_the_built_model(built: Path) -> None:
    schema = duckdb.sql(
        f"describe select * from '{built / 'gold' / 'fct_quotations.parquet'}'"
    ).fetchall()

    assert {name: kind.lower() for name, kind, *_ in schema} == FCT_QUOTATIONS_COLUMNS
