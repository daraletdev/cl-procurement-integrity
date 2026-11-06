[Versión en español](README_ES.md)

# cl-procurement-integrity

**Reproducible, explainable screening of Chilean public procurement for purchase-splitting patterns.**

The pipeline reads every purchase order published by Mercado Público since 2018: 16.9 million orders and 45.7 million order lines. Data run to 09-10-2026. It applies versioned legal rules and returns cases that can each be traced back to source data, rule version and the regulation in force on the purchase date.

> Results are statistical indicators based on objective patterns in public data. They are not proof of fraud or collusion, nor a legal determination. Each case requires independent documentary verification. Data source: Dirección ChileCompra.

---

## Findings at a glance

| | |
|---|---|
| **682 priority cases** | Under the current cap of 100 UTM, the same buyer unit sent 2 or more *identical* orders (same products, quantities and line amounts) to the same supplier on the same day, each at 90 % of the cap or more. The 682 cases hold 2,891 orders. |
| **2.1× more orders right under the cap** | 29,923 Compra Ágil orders fall between 95 and 100 UTM, against about 14,200 expected from the four bands below. The pile-up sat under 30 UTM while that was the cap and moved to 100 UTM when the law changed. |
| **341 purchases split at the request stage** | Among the 637 cases whose quotations were fetched, 341 have 2 or more *identical* quotation requests published by the unit on the same day, each budgeted at 90 % of the cap or more. In 72 of them the request text names the 100 UTM cap. |

![Compra Ágil orders per band under the 100 UTM cap](docs/img/bunching-100-utm.svg)

---

## Correcting my own headline

An earlier version of this project led with one case: a military regiment had issued "144 identical orders of $4.88M on a single day" to one supplier, $702M in total. **That case was an ETL artifact.**

- It is one purchase order, `3365-52-AG25`, of $5.8M with 144 line items. The old pipeline copied the order total onto every line.
- The old rule counted each line as an order. In April 2025 it reported 711 supplier pairs and $103.4B CLP. Counting each order once leaves 18 pairs and $2.0B.

The full rebuild in this repository started from that error. The verification is in [`docs/informes/caso-emblema-3365-52-AG25.md`](docs/informes/caso-emblema-3365-52-AG25.md). The old figures are kept in `legacy/` for reference only and are not cited anywhere.

---

## The problem

Chilean law makes public tender the general rule. **Compra Ágil** is a fast quotation-based procedure for small purchases, capped at **30 UTM before 12-12-2024 and 100 UTM since** (1 UTM ≈ USD 70).

Splitting a purchase to stay under that cap is prohibited:

- **Ley 19.886** art. 7, para. 2;
- **DS 661** art. 16 (previously DS 250 art. 13);
- **Ley 18.575** art. 62 No. 7, as a breach of administrative probity.

ChileCompra's **Observatorio** already sends automated fragmentation alerts to public bodies. This project does not replace it. It is a **public, reproducible and explainable complement**: every rule, threshold and figure here can be inspected and rebuilt with one command.

---

## How it works

```
Mercado Público bulk downloads + Compra Ágil API v2 + classic API
  → bronze   raw Parquet, immutable, with extraction metadata (ETag, row counts)
  → silver   typed orders and order lines, amounts in CLP           (dbt + DuckDB)
  → gold     facts per order, UTM of the order's month, quotations  (dbt tests)
  → rules    versioned YAML, evaluated by purchase date
  → cases    score, priority flag, evidence level, dossier per case
  → graph    Neo4j, only for relational context (co-bidding, neighbourhoods)
```

**Main rule** (`rules/fragmentacion-compra-agil-v*.yaml`): an alert is raised for orders that meet all of these.

- They share the same buyer unit, supplier and main product.
- They were sent within 7 days of each other.
- No single order exceeds the cap, but their sum does.

Version 1 applies the 30 UTM cap and version 2 the 100 UTM cap. Each version cites its legal basis and dates of validity.

**Evidence levels.** Every case gets one level and the list of signals behind it (`cpi classify`):

| Level | Signals | v2 cases |
|---|---|---|
| Strong pattern | Identical orders or requests on the same day at the cap, or text naming the cap ("if the amount exceeds 100 UTM…") | 916 |
| Compatible pattern | The same purchase repeated, on the same day or on different days | 1,650 |
| Visible explanation | Half or more of the orders name individual patients | 206 |
| Insufficient evidence | None of the above | 6,925 |

Two wider rules extend coverage without being used for prioritisation:

- **Supplier rule:** same unit and supplier, any product.
- **Annual rule:** same unit, supplier and product class in a calendar year, following ChileCompra's Directiva 35/2025.

---

## Validation and limits

| Check | Result |
|---|---|
| First review sample: 50 cases in 5 strata, read against the order records and, where downloadable, their attachments | Score ≥ 0.6: 26/30 probable. Priority flag: 19/20. |
| Second review sample: 20 priority and 20 non-priority cases, drawn at random, records only | 18/20 (90 %, 95 % CI 70–97 %) and 15/20 probable |
| Evidence levels against all 80 reviewed cases | Strong pattern: 50/54 probable (93 %) |
| Cases the Observatorio has publicly reported as fragmentation | Main rule reaches 186 of 271 orders; supplier rule 227 |
| Orders piling up under the cap | 2.1× expected, and the pile-up moves with the legal cap |

What these numbers do **not** show:

- **The review is not independent.** The verdicts were drafted with an AI assistant from the public records. The author checked 10 of the 40 in the second sample against the Mercado Público pages and confirmed all 10; the rest remain proposals. Whoever drafted the verdicts could see each case's stratum. The samples compare signals; they do not estimate population precision.
- **No documentary exceptions.** The Observatorio's exceptions (planned stages, partial deliveries, emergencies) cannot be checked from bulk data. Every case carries them as pending verification.
- **Score weights are not calibrated.** Priority ranks the cases; the score only breaks ties.

The full method is in [`docs/METHODOLOGY.md`](docs/METHODOLOGY.md); the protocol and results are in [`docs/validacion/`](docs/validacion/). An external validation against the Observatorio's own alerts and the public bodies' responses is in progress.

---

## Reproduce

Requirements: Python 3.11+, [uv](https://docs.astral.sh/uv/), about 15 GB of disk. Docker is needed only for the graph.

```bash
git clone https://github.com/daraletdev/cl-procurement-integrity.git
cd cl-procurement-integrity
uv sync
cp .env.example .env               # API ticket only needed for quotations

uv run cpi ingest-bulk --start 2018-01 --end 2026-10   # bronze, ~6 GB
uv run cpi build                   # silver and gold with dbt (~11 min)
uv run cpi detect                  # cases, priority flag and evidence levels
uv run cpi report-cases            # docs/informes/casos-fragmentacion.md
uv run cpi report-bunching         # docs/informes/tope-compra-agil.md and charts
uv run cpi dossier --top 20        # dossiers in data/dossiers/
```

The figures in this README come from these commands, except the review samples (`cpi review-sample` and `cpi review-score`, with hand-written verdicts) and the quotation counts, which need the Compra Ágil API (`cpi fetch-quotations`). `uv run dagster dev` runs the same steps as scheduled assets. The API clients keep a persisted daily budget under the official quota of 10,000 requests and allow bulk loads only between 22:00 and 07:00 Chile time.

---

## Design decisions in 2 minutes

- **The grain comes first.** An order and an order line are different entities. Confusing them produced the false headline above.
- **One definition per rule.** Thresholds live in versioned YAML with their legal citation and validity dates. Amounts are converted with the UTM of the order's own month, never a fixed rate.
- **The cap is measured on the total with taxes.** On that amount almost no order exceeds the legal cap, which indicates it is the amount the platform enforces.
- **DuckDB and Parquet, not a graph database, for detection.** Windows and aggregations are simpler and faster in SQL. Neo4j is kept for relational questions only.
- **Deterministic signals first.** Language models are an optional future signal. They would sit behind an interface and only enter the score after a hand-labelled evaluation.

---

## Repository

```
src/cl_procurement_integrity/   ingest, schemas, detection, reports, dossiers, graph, orchestration
rules/                          versioned rules (YAML)
dbt/                            staging, silver and gold models with tests
docs/informes/                  reports (Spanish); most are regenerated by a cpi command
docs/validacion/                review protocol, samples and results
tests/                          pytest, including a full build on synthetic bronze
legacy/                         previous system, kept only for reference
```

Reports and dossiers are written in Spanish, the language of the source data and of the institutions that would act on them.

## Future work

- **Collusion screens** over Compra Ágil quotations: cover bids, winner rotation and co-bidding communities. The code and tests exist; the baseline load is paused.
- **External validation** against the Observatorio's alert decisions.
- **Similarity models** for "same requirement" written in different words, evaluated against a labelled set before use.

## License and data

Code under the [MIT License](LICENSE). Data: Dirección ChileCompra (Mercado Público), used under its terms of use. Unmodified data must cite ChileCompra as the source.
