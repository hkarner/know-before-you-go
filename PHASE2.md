# KBYG Phase 2 — validation branch

Development only. The existing Streamlit app, its committed snapshot, existing
workflow and local modifications are preserved. Do not deploy this branch as
production. The legacy grade code is not endorsed for use by a future UI.

## Sources and provenance

California State Water Resources Control Board, [BeachWatch public data](https://publish.data.ca.gov/dataset/beach-water-quality-postings-and-closures)
(Open Data Commons Attribution License). The catalog lists irregular updates.
Published resource IDs and field dictionaries were verified on 2026-12-26:
stations `98e628ff-d012-4982-ad32-b9f9ad8ab524`, results
`7bd961cf-abe4-433b-8033-378161237ff3`, advisories
`d5cd6a23-829c-426d-a63e-689a55a3db9c`. The station directory is independent of
results. The catalog lists 1,041 station rows and ~2.3 million bacteria results
(1.6 GB). Direct upstream access is not yet verified locally; the branch-only
GitHub Actions jobs probe the endpoints and attempt full streaming ingest.

## Run

Python 3.11+ standard library only; no paid dependencies/services or credentials.

    python -m unittest discover -s tests -v
    python -m kbyg.refresh --probe
    python -m kbyg.refresh --output generated/monitoring.json

The full refresh streams the source CSV instead of loading the entire raw file
into RAM. Only five years of explicitly recognizable measurements and public
station metadata are retained; source categories and rejection reasons are
recorded. Unknown units, qualifiers, missing methods and malformed values are
rejected instead of guessed. Check source category output against the data
dictionary **before** any public use; the allowlist is provisional until actual
records have been checked. Do not infer validity from acceptance alone: confirm
sample types, QA conventions, methods and qualifiers with the source dictionary.
Conflicting duplicate IDs fail the run. Candidate publication is atomic and
never overwrites a previous snapshot on upstream/validation failure.

CFU and MPN results are never pooled, indicators and method labels remain
separate, and inequalities remain censored observations. The descriptive
six-week GM is withheld for sparse, stale, zero, censored or same-day replicate
data. The 14-day freshness rule and five distinct days are conservative app
display choices, not official thresholds or proof of safety. The descriptive
method must additionally verify sample-type eligibility before release.
California Ocean Plan: https://www.waterboards.ca.gov/water_issues/programs/ocean/docs/oceanplan2019.pdf
Official advisory link: https://beachwatch.waterboards.ca.gov/ .
No advisory is inferred from missing rows or measurements. Advisory ingestion
and authoritative agency links remain pending actual schema/value verification.

## Next gates

1. Inspect source-probe/full-refresh CI logs; verify actual units, qualifier and
   sample-type semantics, station coordinate datum, unique IDs, date format,
   and six target beach identities. If download fails, obtain official CSVs or
   use verified CKAN filtered pagination. Adapt parser only from evidence.
2. Validate actual five-year coverage; add independently checked reference
   fixtures for method-specific comparisons and source-specific exclusions.
3. Split validated output into station index and per-station historical files;
   retain source modification and retrieval time, last successful manifest
   and explicit stale/unavailable indicators. Do not commit raw data.
4. Build isolated branded preview only after the core dataset is verified.
   Keep main, Streamlit, existing local app and production unchanged.
5. Secure alerts separately: rotate documented credentials, review Supabase
   RLS and sender, disable sends until opt-in/unsubscribe/dry run validated.

The fixture tests use synthetic station names/measurements; they are not
evidence that any specific station is actually monitored or that water is safe.
