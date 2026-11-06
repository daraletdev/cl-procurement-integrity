[Versión en español](METHODOLOGY_ES.md)

# Methodology

How `cl-procurement-integrity` turns Mercado Público's public data into fragmentation cases, and how far each number can be trusted.

> Results are statistical indicators based on objective patterns in public data. They are not proof of fraud or collusion, nor a legal determination. Each case requires independent documentary verification. Data source: Dirección ChileCompra.

---

## 1. Sources

| Source | What it gives | Used for |
|---|---|---|
| Monthly bulk downloads of purchase orders (`transparenciachc.blob.core.windows.net/oc-da/`) | One row per **order line**, 79–80 columns, since 2018-01 | Every order, amount, buyer unit, supplier and product |
| Compra Ágil API v2 (`api2.mercadopublico.cl`) | Quotation request: products asked, budget, each supplier's bid | Request-level signals for the cases |
| Classic API (`api.mercadopublico.cl`) | Order and tender detail | Dossiers |
| Monthly UTM series (mindicador.cl), versioned in `dbt/seeds/utm_monthly.csv` | CLP value of the UTM per month | Converting amounts to UTM |

Bulk files are Windows-1252, `;`-separated, with decimal commas and line breaks inside fields. Months are re-published by ChileCompra, so ingestion compares the ETag and records every extraction in `_extraction.json`.

The APIs are used within the official limit of 10,000 requests per day per ticket. The clients keep a persisted budget of 9,000 per day and allow bulk loads only from 22:00 to 07:00 Chile time.

## 2. Data model

Bronze is kept as delivered, as text. dbt builds the typed layers on DuckDB:

- `silver.orders` (16,892,897) and `silver.order_lines` (45,694,036).
- **The order key is `ID`, not `Codigo`**: 144 codes belong to two different orders.
- `gold.fct_purchase_orders`: one row per order, with
  - `total_amount_clp`;
  - the UTM of the month the order was sent;
  - `total_amount_utm`;
  - the main product, which is the line with the largest net amount.
- `gold.fct_quotations`: one row per Compra Ágil request, with a `request_key` that identifies identical requests (same products, quantities and units).

dbt tests check:

- uniqueness and non-nulls;
- valid dates;
- positive amounts, with known exceptions documented;
- that lines add up to the order total.

**The cap is measured on the order total with taxes.** On that amount almost no Compra Ágil order exceeds 30 UTM before 12-12-2024 or 100 UTM after it, which indicates it is the amount the platform enforces.

## 3. Legal frame

| Period | Compra Ágil cap | Regulation |
|---|---|---|
| 2020-01-01 to 2024-12-11 | 30 UTM | Ley 19.886 art. 7; DS 250 art. 13 (no splitting) and art. 10 bis (Compra Ágil) |
| Since 2024-12-12 | 100 UTM | Ley 19.886 art. 7 para. 2; DS 661 art. 16; Ley 18.575 art. 62 No. 7 |

Rules are evaluated by **purchase date**: each order is judged under the cap and regulation in force when it was sent.

The Observatorio ChileCompra recognises three exceptions: planned stages, foreseen partial deliveries and accredited emergencies. They can only be checked in the purchase file, so every case lists them as pending documentary verification.

## 4. Main rule

`rules/fragmentacion-compra-agil-v1.yaml` (30 UTM) and `-v2.yaml` (100 UTM). A case is a run of Compra Ágil orders that meet all of these:

1. They share buyer unit, supplier and main product.
2. Each was sent 7 days or less after the previous one.
3. None was cancelled, and none exceeds the cap.
4. There are at least 2 orders, and their sum exceeds the cap.

Results: 48,460 cases under v1 and 9,697 under v2.

**Score** (0 to 1). The weights are set by judgement, not calibrated:

| Signal | Weight | Measures |
|---|---|---|
| Excess over the cap | 0.25 | How far the sum exceeds the cap (1 at 5× the cap) |
| Same-day orders | 0.25 | Share of orders sent the same day as another order of the case |
| Closeness to the cap | 0.25 | Share of orders at 90 % of the cap or more |
| Identical amounts | 0.15 | Share of orders with the same amount as another |
| Number of orders | 0.10 | 1 at 10 orders |

**Priority.** A case is a priority when 2 or more of its orders are identical (same products, quantities and line amounts) and were sent the same day, each at 90 % of the cap or more. This gives 682 priority cases under v2 and 3,902 under v1. Priority orders the list; the score only breaks ties.

The criterion came out of the manual review: it was the signal that best separated probable cases from explained ones (`docs/validacion/priorizacion.md`).

## 5. Evidence levels

`cpi classify` gives every main-rule case one level and the signals behind it. Levels are checked in this order:

1. **Visible explanation**: half or more of the orders name patients, matching *paciente*, *pcte* or *ficha*. "Ficha técnica" (a product data sheet) is removed first. Purchases per patient are a usual legitimate reason to buy in parts.
2. **Strong pattern**: any of these.
   - Priority (identical orders the same day at the cap).
   - Identical requests published the same day, each budgeted at the cap. Requests for one unit of each product are excluded, because they are price lists.
   - Text that names the cap ("100 UTM", "30 UTM") in an order or its request.
3. **Compatible pattern**: identical orders the same day at any amount, identical orders on different days, or identical requests on any day.
4. **Insufficient evidence**: none of the above.

| Level | v2 | v1 |
|---|---|---|
| Strong pattern | 916 | 5,257 |
| Compatible pattern | 1,650 | 8,497 |
| Visible explanation | 206 | 909 |
| Insufficient evidence | 6,925 | 33,797 |

Request signals only exist for cases whose quotations were fetched through the API. That covers 637 of the 938 v2 cases with score ≥ 0.6. The API has no 2024 requests, so v1 relies on order signals only.

## 6. Wider rules and screens

- **Supplier rule** (`rules/proveedor/`): same unit and supplier, any product, 7 days. It gives 20,771 cases under v2. It is used for coverage against the Observatorio's published cases, not for ranking.
- **Annual rule** (`rules/anual/`, Directiva 35/2025): same unit, supplier and product class in a calendar year, at least 3 orders in 3 months, sum over 100 UTM. It gives 5,524 cases in 2026.
- **Bunching** (`cpi report-bunching`): orders per band of 5 % under the cap, compared with the mean of the four bands below. It identifies no orders. It shows whether purchases are sized to the cap, by period and by organisation.

## 7. Validation

| Check | Result | What it means |
|---|---|---|
| Sample 1: 50 cases, 5 strata, records and attachments where downloadable | Score ≥ 0.6: 26/30 probable; priority 19/20 | Compares signals; the sample favours strong strata |
| Sample 2: 20 priority and 20 non-priority with score ≥ 0.6, random, records only | 18/20 (90 %, 95 % CI 70–97 %) vs 15/20 (75 %, 53–89 %) | Priority ranks better than score alone |
| Evidence levels vs the 80 reviewed cases | Strong 50/54 probable (93 %); compatible 8/11; 7 probable cases rated insufficient | Coherence with the review, not independent accuracy |
| Observatorio's published fragmentation cases | Main rule places 186 of 271 orders in a case; supplier rule 227 | Misses are orders more than 7 days apart or of different products |

**Limits of the review.**

- The verdicts were drafted with an AI assistant from the public records.
- The author checked 10 of the 40 sample-2 verdicts against the Mercado Público pages (two orders per case) and confirmed all 10. Four reasons were corrected or completed without changing the verdict. The rest remain proposals (`revisor` column).
- Whoever drafted the verdicts could see each case's stratum.
- Attachments can only be opened by hand: the portal uses reCAPTCHA and blocks fast access. Sample 2 was read without them.

The protocol is in `docs/validacion/protocolo-revision.md`.

**In progress.** External labels from the Observatorio's alert panel: about 25,000 Compra Ágil orders, each with the public body's response (correction accepted, partly accepted or rejected).

## 8. Traceability

Each case dossier (`cpi dossier`, JSON and Markdown) contains:

- the orders, with links to Mercado Público;
- the rule, its version and the regulation in force;
- each signal and its weight;
- the exceptions pending verification;
- the case's neighbourhood in the graph;
- this methodological warning.

Every report states the command that regenerates it.

## 9. Known limitations

- **Main product.** The main product is the line with the largest amount. A purchase split across different products of the same need is only seen by the supplier rule.
- **Seven-day window.** It misses splits spread over weeks. Wider windows (14 and 30 days) were tested: they added cases without capturing any more labelled ones.
- **Microcompra** (`MC`, 2018–2022) has no rule, because its legal basis is not verified.
- **Single bidder.** One bidder is common in Compra Ágil (53 % of the fetched requests). It is not used as a fragmentation signal.
- **Names.** Buyer and supplier names appear as ChileCompra publishes them. A pattern in a case is not an accusation against any person or company.
