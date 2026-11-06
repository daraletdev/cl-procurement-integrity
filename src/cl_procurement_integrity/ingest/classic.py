"""Classic Mercado Público API: detail of purchase orders and tenders by code.

The ticket travels as a query parameter, so URLs from this API must never be logged;
`ApiClient` reports failures by path only.
"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from typing import Literal

from cl_procurement_integrity.ingest.api import ApiClient, FetchReport, PayloadStore, fetch_keys

API = "classic"
BASE_URL = "https://api.mercadopublico.cl/servicios/v1/publico"

Kind = Literal["orders", "tenders"]
ENDPOINTS: dict[Kind, str] = {"orders": "ordenesdecompra.json", "tenders": "licitaciones.json"}
SOURCES: dict[Kind, str] = {"orders": "oc_detail", "tenders": "licitacion_detail"}


def fetch_details(
    api: ApiClient,
    store: PayloadStore,
    ticket: str,
    kind: Kind,
    codes: Iterable[str],
    *,
    refresh: bool = False,
    keep_going: Callable[[], bool] | None = None,
) -> FetchReport:
    """Store the detail of each order or tender code."""
    url = f"{BASE_URL}/{ENDPOINTS[kind]}"
    return fetch_keys(
        api,
        store,
        codes,
        lambda code: (url, {"codigo": code, "ticket": ticket}, {}),
        refresh=refresh,
        keep_going=keep_going,
    )
