# Testing record
| Layer | How | Result |
|---|---|---|
| Pipeline vs V1 PBIX | `scripts/test_pipeline.py`: independent plain-Python recomputation from raw V1 CSVs; V1 audit figures plus raw data-quality checks | 41/41 pass |
| Live (timestamp) path | `tests/test_live_path.py`, synthetic fixture (never in `data/`) | 9/9 pass |
| Report JSON and layout | `scripts/validate_pbip.py` | 7 ordered pages, 98 visuals, 133 field references, zero overlapping visual pairs; all visual model references resolve |
| Phone layouts | Power BI Desktop **View > Mobile layout**; saved per-visual `mobile.json` states; `scripts/validate_pbip.py` | 98/98 visual states across 7/7 pages; portrait width 324; zero overlaps. Existing layouts were previously inspected on pages 3–7; the new PR/issue slicers and phone reflow require Desktop verification. |
| PBIR schema compatibility | Current report declares report 3.5.0 and visualContainer 2.16.0; exact schemas were unavailable, so validation used bundled report 3.3.0 and visualContainer 2.9.0 schemas. The compatibility copy substitutes the fallback `$schema` and omits the newer report `linguisticSchemaSyncVersion` field only. The declared mobile-state schema is 2.11.0 and is not available locally. | Fallback schema validation and mobile structural checks passed; **not exact-version schema validation** |
| Model references | field/relationship/sort/DAX-reference checks | 9 tables, 77 measures, 9 relationships; no unresolved references |
| DAX semantics | 50 all-time checks and 13 period-slice checks in `reference/validation_queries.dax`; expected values computed independently | Earlier successful Desktop query execution was user-reported; not independently re-run after the latest report changes |
| Desktop load, refresh and rendering | Power BI Desktop is required | Earlier open/refresh/query/render success was user-reported. The new state slicers and phone reflow have not been independently tested in Desktop. |

Run everything on Windows: `.\scripts\run_checks.ps1`.
For Git Bash or a POSIX-compatible shell: `scripts/run_checks.sh`.
**Write side effects:** both wrappers regenerate `data\model_snapshot` via `scripts\build_dataset.py --source snapshot` and rewrite `docs\EXPECTED_VALUES.md` via `scripts\compute_reference.py snapshot`. Review or back up local changes to those paths before running the wrappers. For PBIR-only validation, run `python scripts\validate_pbip.py`.

## Static page and interaction audit

| Page | Static findings |
|---|---|
| Project pulse | Five KPIs, created/activity trends, PR-outcome and issue-state breakdowns, and backlog trend. Has a `DimDate[Date]` slicer. |
| Contributor acquisition and retention | Weekly new/returning contributors, observed-to-date activity, cohort matrix and contributor table. “New” means first observed in this dataset. Has a date slicer; the disconnected cohort grid is intentionally unaffected by it. |
| Pull requests: outcomes and speed | PR event trends, merge-duration distribution, first-observed-to-first-merge analysis and PR table. Has independent date and PR outcome slicers. |
| Issue analysis | Created/closed analysis, resolution distribution, assignment breakdown and issue table. Has independent date and issue state slicers. |
| Open work and aging | Historical backlog, opened/closed trends, age buckets and oldest issues. Has a date slicer. |
| Activity sequences (date-grain approximation) | Sequence chart and commit punch-card. No date slicer; these visuals are all-time. Sequences are date-grain approximations, not exact 72-hour streaks. |
| About this report | Definitions, assumptions and source/status note; no date slicer. |

Across the report, five independent date slicers are present on the first five pages; they have no sync groups. The PR outcome slicer is confined to the Pull Requests page and uses `PullRequests[Outcome]`; the issue state slicer is confined to Issue Analysis and uses `Issues[state]`. A dedicated contributor slicer is not present. The overview's issue-state and PR-outcome charts remain same-page cross-filter sources. Static visual settings do not prove Desktop interaction behavior: confirm each state filter changes only its intended page's visuals, and verify event-date measures separately. The cohort matrix's date-slicer independence and the all-time Activity sequences page are deliberate exceptions.

## Mobile layout audit

The seven phone layouts use Power BI's built-in Phone Layout and are stored alongside their existing visuals as `mobile.json`; no report pages or visual copies were added. KPI cards are stacked full-width above the charts. Existing date slicers remain full-width on the first five pages. The About page's long methodology text needs final visual confirmation: its text containers were enlarged, but some paragraphs still show internal scrolling in Desktop, and the page contains two duplicate Data Note cards. Resolve those two presentation issues manually if they remain after reopening; do not remove either desktop visual as part of this check.

| Page | Mobile content order | Manual visual check |
|---|---|---|
| Project pulse | Date range → five full-width KPIs → trends and breakdowns → takeaway and snapshot note | Confirm chart titles/labels remain readable and end notes are not clipped. |
| Contributor acquisition and retention | Date range → five KPIs → cohort and contribution visuals → takeaway and snapshot note | Confirm the cohort matrix remains readable and date selection does not invalidate eligible cohorts. |
| Pull Requests: outcomes and speed | Date range → PR outcome filter → five KPIs → outcomes, duration trends and table → takeaway and snapshot note | Confirm filter is easy to reach, long KPI labels and the table fit the portrait width. |
| Issue analysis | Date range → issue state filter → five KPIs → issue trends, resolution visual and table → takeaway and snapshot note | Confirm filter is easy to reach and labels/table columns remain usable when vertically scrolled. |
| Open work and aging | Date range → five KPIs → aging/backlog visuals and table → takeaway and snapshot note | Confirm chart legends, age labels and long KPI labels are legible. |
| Activity sequences (date-grain approximation) | Five all-time KPIs → sequence chart and punch-card → takeaway and snapshot note | No date slicer by design; verify date-grain wording remains visible. |
| About this report | Coverage notes → definitions, assumptions and limitations | Check every paragraph for internal scrolling/clipping and decide how to handle the duplicate Data Note cards. |

## Power BI Desktop verification checklist
1. Open `pbip\GitHubRepositoryIntelligence.pbip` in a current Power BI Desktop release. If PBIR is unsupported, enable **Store reports using enhanced metadata format (PBIR)** under **File > Options and settings > Options > Preview features**, restart Desktop, then reopen the project.
2. In **Transform data > Manage parameters**, confirm `DataFolder` resolves to this checkout's `data\model_snapshot\` directory. It is currently stored as this machine's absolute path. If the checkout has moved, close Desktop, run `python scripts\set_data_folder.py`, reopen and check the parameter again.
3. Select **Home > Refresh**. Confirm all tables load without Power Query errors.
4. Open **DAX Query View**, run all of `reference\validation_queries.dax`, and compare the all-time and period results with `docs\EXPECTED_VALUES.md`. Confirm `Has Hour Precision` is `False` and date-only hour measures are blank.
5. Visit every page in order and confirm visuals render. Verify titles, labels, number/percentage formatting, legends, tooltip content, margins and navigation. Specifically check no text is clipped and the About page's repeated source note is readable.
6. On **Project pulse**, change the date range and verify created/activity and backlog visuals respond appropriately. Click the PR-outcome visual and verify it affects PR visuals only; click the issue-state visual and verify it affects issue visuals only. Confirm closed/merged measures use event dates. Compare the weekly test slice (11–17 May 2026) with `docs\EXPECTED_VALUES.md`; reset the slicer.
7. Test the date slicers separately on Contributors, PRs, Issues and Backlog; selections are not synchronized. On Pull Requests, select each PR outcome and confirm only PR visuals respond. On Issue Analysis, select each issue state and confirm only issue visuals respond. Verify closed/merged measures follow event dates. Confirm the cohort retention matrix retains eligible historical cohorts when date slicers change and Activity sequences remains all-time.
8. Select **View > Mobile layout**. Inspect all seven pages in the page order above, scroll each phone layout, and verify KPI/chart order, readable labels, usable date and state slicers, and absence of clipped content. Check About-page paragraphs and repeated Data Note cards.
9. Save the PBIP, close Power BI Desktop, reopen `pbip\GitHubRepositoryIntelligence.pbip`, and confirm all seven phone layouts and both state slicers remain intact. This is Desktop persistence validation, not physical-device testing.
10. Record any load/query/render/interaction errors and whether they persist with the verified parameter path. Do not treat static checks or an earlier user-reported Desktop run as engine validation of the current revision.

## Interpreting failures
- **Environment or configuration likely:** `DataSource.NotFound` or missing CSV errors (DataFolder path, moved checkout, permissions); missing PBIR/project support (Desktop version or preview setting); Python/dependency or script-launch errors. Correct the local setup and retry before judging the model.
- **Model or DAX likely:** refresh completes from the verified snapshot folder, but a DAX query errors or returned values differ from the documented expected values. In particular, check created-versus-closed/merged event-date measures and the date-only blank hour measures.
- **Report configuration likely:** DAX results match but a visual is blank, shows the wrong field/trend, or does not respond to a slicer as intended. Check visual bindings, filters, and interactions separately from measure calculations.
- **Phone layout configuration likely:** the desktop report opens and renders, but a phone visual is misplaced, clipped, or absent. Check the per-visual mobile state and Desktop phone-layout rendering; this is not by itself a DAX/model failure. If states disappear only after reopening, investigate PBIR/Desktop version compatibility and persistence.
- **Schema-version compatibility likely:** the local validator reports the current report/visual schema as unavailable and uses bundled older schemas. This is a validation-tool/schema availability limitation, not by itself evidence that the project is invalid or fails to open in Desktop.
