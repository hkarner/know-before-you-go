# Know Before You Go (KBYG)

A personal, non-commercial California coastal monitoring explorer for beachgoers and surfers. KBYG is **not an official advisory service** and does not label beaches safe or assign A–F grades. Always consult current local health-agency advisories before water contact.

## Project status

- Production: <https://know-before-you-go-ca.vercel.app/> (Vercel Hobby, connected to `main`).
- Existing Streamlit site: <https://know-before-you-go.streamlit.app/> (legacy rollback, left operational).
- Prior review alias: <https://kbyg-review.vercel.app/> (same Vercel project; follow branch-specific preview deployments for development review).
- New website: `preview/` — dependency-free, static HTML/CSS/JS installable web app. Local-only favorites, sampling-date update checks, RSS, region/monitoring-area browse, named location search, plain-language sample ratings, reported advisory warnings and separate measurement tabs, and a generalized geographic station map.
- Legacy Python/Streamlit files are retained for rollback, not used by the new web frontend. Do not run the legacy alert job for the new website. Credentials and subscriber data must never be committed or stored in Notion.

## Data and methods

The authoritative station directory comes from the California State Water Resources Control Board's [BeachWatch data](https://publish.data.ca.gov/dataset/beach-water-quality-postings-and-closures). Multiple stations may represent one reported beach or monitoring location. Directory status describes the source's listing, not current safety or proven current monitoring. Names and mapped coordinates may be approximate; surf-name suggestions are geographic search aids, not independently verified station identities. A physical beach missing from the directory may still exist; monitoring may simply be unavailable.

- BeachWatch: the accepted five-year historical measurement window, with explicit sample type, date, indicator, unit, method, qualifier, and station ID checks. The app plots only exact results and retains limit-qualified results in tables. Distinct units and methods are never pooled.
- [CEDEN](https://publish.data.ca.gov/dataset/surface-water-chemistry-results): recent annual chemistry resources, Enterococcus only, structurally matched by unique exact station code plus coordinate consistency. Source QA may be unknown. Retain CEDEN separately internally, without pooling with BeachWatch, calculating compliance, or inferring current safety. Its annual catalog is discovered dynamically; there may be a delay creating the next year's resource.
- Historical official advisory records preserve reported date and scope, not current status. Link to official agency sources for current postings/closures. Source acquisition and sample dates are independent; a fresh pull can still contain stale samples. Missing, stale, or sparse records are **not** evidence of safe water.

## Reproduce the public-data snapshot

Python 3.11+ and Node.js (test runner only); no paid services or runtime dependencies. From repo root:

```sh
python -m unittest discover -s tests -v
node --test preview/core.test.js
node --check preview/app.js
python -m kbyg.refresh --output generated/monitoring.json
python -m kbyg.compact --input generated/monitoring.json --output generated/static-candidate
python -m kbyg.direct
python -m kbyg.current_advisories
python scripts/prepare_preview.py --candidate generated/static-candidate --preview preview
```

Use a new candidate path if it already exists; never overwrite a last-known-good production snapshot with a failed fetch or invalid schema. The isolated `KBYG Phase 2 data validation` GitHub Actions workflow runs fixture checks, live source probe, validated ingestion, and publish to the isolated development branch during testing, or to main for approved daily/manual refreshes. It fetches the credited Malibu photograph and assembles the public station assets. The Vercel project uses the `preview` root and static output (`.`), with no serverless functions or persistent writable database. The website reads `/dataset/manifest.json`, the station directory, and per-station data and public RSS files on demand. The browser does not query an external monitoring API or send email.

## Hosting, maintenance and rollback

KBYG is personal and non-commercial. Vercel Hobby is free; verified December 26, 2026: 100 GB fast data transfer, 10 GB fast origin transfer, 1 million CDN requests, and up to 100 deployments/day, shared within the account. Public GitHub repository standard runners are free. See [Vercel Hobby](https://vercel.com/docs/plans/hobby), [Vercel limits](https://vercel.com/docs/limits), [Vercel fair use](https://vercel.com/docs/limits/fair-use-guidelines) and [GitHub Actions billing](https://docs.github.com/en/actions/concepts/billing-and-usage). Hosting is free within these limits, not an SLA or an unlimited service; quota exhaustion can pause the site. Do not enable upgrades, paid add-ons or domain purchases.

Production owner approved migration on December 26, 2026. Production URL: [Know Before You Go California](https://know-before-you-go-ca.vercel.app/). Credential rotation and repository history cleanup remain separate follow-up security tasks; keep the Streamlit rollback intact. The workflow is configured for a daily scheduled direct/advisory refresh at 13:23 UTC on the default branch, reusing the validated historical snapshot for at most seven days. GitHub scheduled workflows only run from the default branch. The schedule cannot run from the isolated development branch. Use a least-privilege Actions token to publish validated public snapshots and a separately scoped, secret-stored deployment hook only if the Git integration needs an explicit deployment trigger. Never print a deploy hook URL. Confirm the new deployment is READY and contains the expected snapshot before switching visitors or labeling data updated. On any failure, leave the last-good snapshot available with its true retrieval time and show failure/status limitations. Use the previous deployment for rollback; leave old Streamlit live until the owner approves retirement. Review actual data/version growth, usage and stale source health periodically. The schedule is activated on main; the post-merge manual refresh passed all three jobs ([run 52069491250](https://github.com/hkarner/know-before-you-go/actions/runs/52069491250)) and published the validated snapshot. Scheduled execution itself still needs observation. The preview branch remains available for changes.

## Privacy and design

No accounts, tracking, remote favorites storage, subscriber data, email sending, server-side personal locations or AI APIs. Device geolocation is requested only after the user chooses Near me; results are computed locally. Local saved-station checks run when KBYG is opened or updated, not while the app is closed. RSS readers may poll public station feeds; they are not real-time safety alerts. Native widgets and background push are not provided in this release. NOAA buoy and marine forecast links are external resources, not ingested live surf forecasts.

Surf heritage typography: Fraunces and Atkinson Hyperlegible Next (SIL OFL 1.1 notices in `preview/assets/type/`). Hero image: Dylan Sauerwein, Malibu wave, [Unsplash](https://unsplash.com/photos/blue-ocean-waves-during-daytime-DpVcFpQr1dA) ([license](https://unsplash.com/license)); illustrative only, not current conditions. Original creator mark retained. Generalized California outline: [Natural Earth](https://www.naturalearthdata.com/about/terms-of-use/) public-domain geometry. Station points use the source coordinates. See `preview/README.md` and `PHASE2.md` for development history.

## More frequently updated water measurements
The California Water Boards’ [Safe to Swim FIB export](https://publish.data.ca.gov/dataset/surface-water-fecal-indicator-bacteria-results) provides a standardized, more frequently updated view of BeachWatch and CEDEN. The separate `kbyg.fib` processor validates a rolling 365-day window with exact station identity, coordinate consistency, method, units and reported quality. The app displays three distinct measurement sources, never pooled, with the newest sample date and provenance visible. Some recent observations are qualitative presence only (CEDEN qualifier P) and are not charted or interpreted as quantified results; unknown QA is marked. Source retrieval dates do not establish current conditions or official advisory status. No added service, credentials or cost.

The public [BeachWatch Monitoring Data Search](https://beachwatch.waterboards.ca.gov/public/result.php) additionally exposes recent Enterococcus sampling data not yet included in the two downloadable statewide sets. Run `python -m kbyg.direct` after compacting and before preparing the static preview; performs bounded public read-only queries for official monitoring areas, filters recent records, verifies exact station/county/beach and geographic consistency, and refuses publication on failed area queries. Direct form results lack QA/sample type fields, so they are explicitly reported observations. The website's newest available sample may be from this source; it is not current conditions or an official advisory. Use `python scripts/prepare_preview.py` after the augmentation.

## Reader-friendly monitoring summary

See [the dedicated methodology](preview/methodology.html). The five rating labels are limited to the latest comparable reported marine Enterococcus result(s), using a single-sample reference of 104 organisms/100 mL. No geometric mean, composite grade, clearance or compliance determination is calculated. Same-day high reports take precedence; method/unit pairs and directional qualifiers are explicit. The previous 30 days are examined only for same-method/unit high observations, not a geometric average. Results over 14 days old are outdated; 8–14 days are aging. Missing and incompatible results remain unknown. Official state advisory reports with no documented end are prominently surfaced, with scope, date and source checked time; incomplete state records are not live local status. The 16 local agency links are derived from the official state directory and checked for reachability weekly. On query failure, prior unresolved reports remain; no absent row means clearance. Local advisory content and surf forecasts are still accessed through official links, not assumed from reachability.

## Search and community resources

The contributed 150-row surf-name inventory is stored in `preview/surf-candidates.js`. Independently sourced mappings stay separate; approximate suggestions are visibly unverified and only return county-matched stations within 5 km when coordinates are available. Missing coordinates receive no invented mapping. ZIP search runs entirely on-device using California representative ZCTA points from the 2026 U.S. Census Gazetteer. It does not resolve street addresses, postal-only ZIPs, or driving distance. Generate/update using `python scripts/zip_centers.py <Census archive>`; the public reference is downloaded and validated during CI when missing. Surfrider Blue Water Task Force observations and volunteer cleanup listings are linked directly and never included in ratings or represented as official closures. No paid services or volunteer registration data are accessed.
