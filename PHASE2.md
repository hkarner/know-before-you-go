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

## Actual validation checkpoint (2026-12-26)

Second CI run (52016258218) succeeded, including the live directory/CKAN
probe and the full streamed CSV. 2,317,268 raw rows, 327,138 within five-year
window, 301,442 accepted measurement records, 1,041 directory stations.
Excluded 15,177 unsupported units (primarily molecular copies/100 mL), 10,465
unverified qualifiers (including E, ND, etc.), 54 invalid results and 4
unparseable dates. CSV dates are US month/day/year. Latest accepted and
latest raw sample both 2026-03-05 — clearly stale as of December 2026, despite
October catalog update. The old CEDEN snapshot has May 2026 samples; do not
replace it with a claim of improved freshness. Next assess current CEDEN
annual chemistry resources, crosswalk station IDs using documented identities,
and verify more recent official county feeds. Do not pool source records
without identity/units/method validation.

Live source accepted 649 Goleta, 628 Leadbetter, 638 Refugio, 603 Carpinteria
State records (all indicators and units, not sample-day counts); Carpinteria
City had no accepted records. Ocean Beach SF several distinct stations.
Santa Cruz Main Beach needs shorthand station name confirmation; third
commit adds a specific tested search correction. These are historical data,
not current advisory or safety evidence. Live advisory ingestion, production
publication, and preview remain intentionally pending.

## Separate CEDEN and official advisory history (development candidate)

December 26 live CEDEN probe (run 52016621802): 9,257 Enterococcus records,
253 station codes, latest upstream sample December 2, 2026. The BeachWatch
program records were reported with unknown data quality (QA and batch
verification not reported). The CEDEN data dictionary explicitly says that
this category requires review before use; do not present these as validated
water quality or include them in summaries. The 2026 annual resource
`7c2faf29-d5d3-4ad6-a429-442ed337febb` is a separate series, not a replacement
or deduplicated merge. Catalog: https://publish.data.ca.gov/dataset/surface-water-chemistry-results
(public, no restrictions on public use; monthly catalog update frequency).
The annual ID is deliberately fixed to the verified resource; verify and add
new year resources before 2027 refreshes. No guessed resource IDs.

The compact pipeline requires an exact unique BeachWatch station code match
and a coarse coordinate consistency check within 1 km. Unmapped, conflicting,
ambiguous or sentinel coordinates remain excluded; no nearest-only joins.
CEDEN uses CFU/100 mL Enterococcus grab records with explicit inequalities
or equality, a known method and recognized source quality categories.
Unreviewed categories and ND are not interpreted numerically. CEDEN output
is explicitly *reported*, not independently verified. The historical
BeachWatch parser now requires SampleType=Results, as observed in the live
export. No combined-source GM; the static candidate does not export grades
or computed means at all.

Advisory history uses exact official station IDs or beach IDs, separately
labeled scope, excluding conflicting IDs, malformed/future dates and
duplicates. Never infer that a beach is open from dates, missing records or
even reported reopening dates: these are historical records, not confirmed
current conditions. No contact information, comments or description text
is exported. Official search: https://beachwatch.waterboards.ca.gov/public/advisory.php

After successful fresh BeachWatch ingestion, run:
    python -m kbyg.compact --input generated/monitoring.json --output generated/static-candidate

This produces a manifest, small statewide searchable index, and separate
per-station JSONs, with provenance, retrieval and sample dates, history and
CEDEN arrays, and official advisory history. It stages a new directory and
refuses overwrites or count/size mismatches. The 80 MB ceiling protects
deployment size; the branch-only CI uploads a one-day development candidate
artifact only after passing validation. No raw CSV, database, subscriber
data, automated emails, deployment or production changes. A future refresh
must preserve the previous successful dataset when new retrieval fails.
Fixture tests cover unmapped and ambiguous codes, coordinate conflict,
quality exclusions, advisory scope and privacy, and failed replacement.
