"""Contract for the monthly purchase-order bulk files published by ChileCompra.

Each row is one order line. Order-level columns (totals, buyer, supplier) repeat on
every line of the same order; line-level columns carry the per-item detail.
"""

from collections.abc import Iterable

# `Codigo` is the visible order code, but a few unrelated orders share one: the
# numeric `ID` is the only column that identifies an order.
ORDER_KEY = "ID"
ORDER_CODE = "Codigo"
LINE_KEY = "IDItem"

# Columns the downstream layers cannot work without. Other columns drift between
# months and are carried through bronze untouched.
REQUIRED_COLUMNS: frozenset[str] = frozenset(
    {
        ORDER_KEY,
        ORDER_CODE,
        LINE_KEY,
        "CodigoAbreviadoTipoOC",
        "Estado",
        "FechaEnvio",
        "FechaAceptacion",
        "TipoMonedaOC",
        "MontoTotalOC",
        "MontoTotalOC_PesosChilenos",
        "TotalNetoOC",
        "totalLineaNeto",
        "CodigoUnidadCompra",
        "RutUnidadCompra",
        "UnidadCompra",
        "CodigoOrganismoPublico",
        "CodigoProveedor",
        "NombreProveedor",
    }
)


def missing_required(columns: Iterable[str]) -> list[str]:
    """Required columns absent from a file, sorted for stable reporting."""
    return sorted(REQUIRED_COLUMNS - set(columns))
