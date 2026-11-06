"""Contract for the gold tables that only exist once API responses are stored.

`cpi build` leaves the Compra Ágil models out while no API response has been fetched,
so a fresh clone has no `fct_quotations.parquet`. Readers then use an empty table with
these columns: every request signal is simply false.
"""

# Column and DuckDB type of `gold.fct_quotations`, in the model's order.
FCT_QUOTATIONS_COLUMNS: dict[str, str] = {
    "quotation_code": "varchar",
    "order_id": "bigint",
    "quotation_name": "varchar",
    "quotation_description": "varchar",
    "status": "varchar",
    "call_round": "varchar",
    "published_at": "timestamp",
    "closed_at": "timestamp",
    "hours_open": "double",
    "budget_clp": "double",
    "budget_utm": "double",
    "bidder_count": "bigint",
    "lowest_bid_clp": "double",
    "selected_bid_clp": "double",
    "selected_supplier_code": "varchar",
    "selected_supplier_name": "varchar",
    "selected_is_lowest": "boolean",
    "rejected_bid_count": "bigint",
    "lowest_bid_rejection": "varchar",
    "requested_lines": "bigint",
    "request_key": "varchar",
    "request_summary": "varchar",
    "unit_quantities_only": "boolean",
    "mentions_cap": "boolean",
    "document_names": "varchar[]",
    "fetched_at": "timestamp with time zone",
}
