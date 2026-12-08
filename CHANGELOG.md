## v3.9.14 — 2026-12-08 — One presentation for every screen

**Labels and headings, one style everywhere.** Field labels, column headers, section headings, buttons and short choices were a mix of ALL CAPITALS (forced by the stylesheet), Title Case and sentence case. They now follow one rule, ERPNext's: **Title Case** (*From Date*, *Cost Center*, *Show Zero Values*, *Net VAT Payable*), with acronyms kept (VAT, GL, FY, KPI, EBITDA, ZATCA, FB, ERPNext) and units in brackets left as they are (*Title Size (pt)*). Prompts and empty states (*Pick a document…*, *No rules defined*) and explanations stay as sentences.
- Over 600 labels across the screens, 75 Desk field labels in 22 Insight DocTypes, and the labels the server sends were brought into line. The column headers of exports (Excel, PDF, print) follow from the same labels.
- **Type scale.** One size and weight per role: field labels 12px medium, column headers 12px semibold, section titles 12.5px semibold, captions 11.5px. Text is no longer forced into capitals anywhere except small status badges (*Draft*, *High*…). The smallest 9–10px labels are gone.
- **Controls.** Every text box looks like every select (raw browser inputs on the ageing and statement filters are styled); selects on the ageing / VAT / cash-flow filter bars no longer clip their text; a checkbox now sits on the same line as its text on every screen; numeric column headers line up with their numbers; multi-select placeholders read *All Cost Centers* in the normal face instead of small italics.
- **Arabic** keeps every translation: the dictionary lookup ignores case, so a label that changed only its capitals finds its Arabic.
- **Kept that way:** a build check fails if a sentence-case field label, column header or heading, or an uppercase rule outside a status badge, comes back.

## v3.9.13 — 2026-12-08 — P&L ends with Net Profit; a currency choice on every report

**Fix — the P&L by dimension / combination exports had no Profit or Loss line.** Their Excel and Print ended with one *Total* that added income and expenses together (the reported export: 23,264,337.27 = 6,985,070.83 revenue + 16,279,266.44 expenses). They now end, like the screen, with **Total Income**, **Total Expense** and **Net Profit / Net Loss** (Income − Expense; the reported export: Net Loss 9,294,195.61), for the total column and every dimension column. Trial Balance and Balance Sheet pivots keep their own totals.

**New — presentation currency on every report.** The currency choice the Trial Balance, Balance Sheet and P&L already had is now on the General Ledger, the report Run tab (custom statements, with their budgets and prior years), AR/AP Ageing and Bill-wise, the Cash Flow statement and the Statement of Account. One rule everywhere: every figure converts at one rate, the latest ERPNext Currency Exchange rate on or before the report's end date (or the inverse of the opposite rate). Report formulas are worked out after converting, so a percentage row stays a percentage. The screen and every export (Excel, PDF, print) say which currency and rate were used.
- A missing rate is said plainly and the figures stay in the company's currency; nothing is converted at a guessed rate.
- A genuine 1.0 rate (e.g. a pegged currency) is now treated as a rate. The Trial Balance, Balance Sheet and P&L used to call it "no rate found".
- AR/AP ageing shown in party currency is not converted again.
- Statutory returns (VAT, Zakat) stay in the company's currency.

## v3.9.12 — 2026-11-25 — General Ledger: every selected account, no request-size error

**Fix — "API report.general_ledger failed: 400 — Request Line is too large (4560 > 4094)".** The ledger sent the selected accounts in the URL; 25 accounts with long (Arabic) names passed the web server's 4,094-byte limit. The ledger now goes by POST (no length limit), and any other Insight request whose URL would be too long switches to POST automatically.

**Change — all selected accounts in one ledger.** Running the General Ledger now produces every selected account (a whole group ticked in the tree included), in chart-of-accounts order, on screen and in print, PDF and Excel. The accounts are fetched in batches of 25 and joined into one ledger with one report total; a counter shows progress on large selections. Pages are still available from the *Accounts per page* list (5 / 10 / 25); the default is *All accounts*. Supplier and customer ledgers (grouped by party) are fetched in one request so a party is never split.

## v3.9.11 — 2026-11-25 — General Ledger in chart-of-accounts order everywhere

**Fix — the General Ledger listed accounts in the order they were picked** (e.g. 5/1/01/01/004, 5/1/01/01/005, then 4/1/01/01/001 in between), on screen and in print, PDF and Excel. Accounts now follow ERPNext's chart-of-accounts tree (each level by account name, parents before names), whatever order they were picked in:
- the server orders each ledger's account blocks by the tree, so the screen and every export (all built from that one result) agree;
- pages, the *Ledger contents* list and the selected-account chips use the same order, so page 1 holds the first accounts of the tree.

Tests: the reported export's order comes out as 4/1/01/01/001 … 4/1/01/02/002, then 5/1/01/01/001 … 5/1/01/01/007; parents decide before names; a parent loop cannot hang the sort.

## v3.9.10 — 2026-11-25 — Deploys on a Node 18 bench again

**Fix — Frappe Cloud build refused the app ("Incompatible Node version found", expected >=22.6.0, found 18.16.0).** v3.9.8 declared the front-end build's Node requirement in `reportManager/package.json` `engines`. Frappe Cloud checks that field against the bench's Node before building the image, although a bench never builds Insight's front end (the built files ship in `neotec_insight/public/insight`). The requirement is now declared as `devEngines` (for whoever builds the front end), with `.nvmrc` = 22 and a guard at the start of `npm run build` / `npm run check` that prints a clear message on an older Node. A test fails if an `engines` field returns to any package.json in the app.

No change to the app's behaviour; everything in v3.9.9 is included.

## v3.9.9 — 2026-11-25 — Release review of v3.9.8, and a full audit of the same defect types

Fixes every open finding of the v3.9.8 release review, then the same kinds of defect wherever else they occurred, each with a test written from its acceptance check.

### Company access, whatever the route
- **Every Insight endpoint checks its own arguments (327 functions).** A new decorator (`insight_api`, in place of `frappe.whitelist`) runs the company, report and dimension checks on the arguments the function actually receives: through Desk, `/api/method`, `/api/v1/method`, `/api/v2/method`, a session or an API token, and for direct internal calls. The request hook stays as a first line and now recognises all three route forms. A test fails if an endpoint is added without the decorator.
- **Companies named inside payloads, configs and filters** (dict or list-of-conditions form, `=` / `in`) are checked; exclusions (`!=`, `not in`) are not refused.
- **Records named by argument** (bank account, accounts, bank transaction, bank slip, allocation rule, and a voucher by type and number) must belong to a company the user may see, for company-restricted users.
- **Company lists and defaults** (company pickers, the default company, the AI settings report list) use permission-filtered lists, so a restricted user is never offered or defaulted to another company.
- **Schedules:** listing uses record permissions; saving, deleting and *Run now* check the record itself.
- **Export packs** use the shared finance rule and check the company.

### Group view
- **One period for the whole group.** Every company is measured over the same twelve calendar months, those of the reference company's fiscal year (the first company unless another is chosen in the new *Fiscal calendar of* picker). A company whose own fiscal year differs is restated to those months and named on screen. FY2026 with a January-start and a July-start company is now twelve months, not eighteen.
- **A failed calculation is never a zero.** A KPI whose formula failed (directly or through the rows it is computed from) or that is missing from the report is marked *Calculation failed* / *Not in report* for that company, and the group figure for that KPI is withheld with the company and row named. A genuine zero is still shown as zero.

### Bank reconciliation
- **The drafted charge journal has its own link** (*Draft Journal* on each statement line), independent of match suggestions, and the journal's remark names the statement and line. Re-matching never replaces a drafted line's suggestion; retrying the draft returns the same journal; a re-read that would drop a drafted line is refused. Lines drafted in v3.9.8 are migrated (patch `v3_9.bank_draft_link`).

### Budget import
- **No unusable cell becomes an amount.** The reader keeps an error value (#DIV/0!, #REF!…), a formula without a saved result, text and TRUE/FALSE apart from blanks and numbers. Any of them stops the import before anything is written, with the cell named (e.g. *E7: error #DIV/0!*). The server checks again.
- **Blank leaves the stored amount unchanged; 0 writes 0.** The template now comes with blank month cells, and the import asks for confirmation saying so.
- **Books the user may not edit** (approved, locked, someone else's draft) refuse the import.
- **Custom accounting dimensions** are offered for the template and the import, and books are identified by the dimension field as well as the value, so the same value under two dimensions is two books. The budget book accepts custom dimensions (it refused them before) and checks the dimension exists.

### Scheduled reports
- **Re-checked when the queued job runs:** a schedule disabled, deleted or no longer due since it was queued sends nothing (*SKIPPED* is recorded), and a schedule already delivered today is not sent twice.

### Other silent fallbacks found by the audit
- **Budget formulas:** a failed budget formula is listed with the report (as actual formulas already were), not passed off as zero.
- **Party ledger:** if the party opening balances cannot be read, the ledger fails with an error instead of printing running balances from a zero opening.
- **Row drill:** if the prior year cannot be read, the comparison column is left out instead of showing zeros.
- **Multi-year trend (CFO briefing):** a year or branch that could not be produced, or whose formulas failed, is listed under the chart; the headline sentence is withheld and the status is amber.
- **Cash-flow budget import:** error values, text and formulas without a saved result are listed in the preview and block the import (they were skipped silently).
- **Head-count paste:** a cell that is not a number in a row of figures is named and nothing is written (it was skipped silently).

### Build tooling
Vite 6.4.6 (fixes the advisories on 6.4.3) and minimatch 11.0.3 under the TypeScript lint parser. `npm audit` reports 0 vulnerabilities, development dependencies included. Releases used are at least two weeks old.

### Tests
25 Python tests and new front-end cases for the review and audit items; 824 Python tests pass; TypeScript, ESLint, seven front-end test scripts and the production build pass.

### To verify on staging
Token and `/api/v1` calls with a company-restricted user; the group view with a January- and a non-January-start company and live rates; the bank flow (draft, re-match, re-read) on MariaDB with two workers; a queued schedule disabled before the worker runs; a budget import with an error cell over an existing budget.

## v3.9.8 — 2026-11-25 — Release health check: access, delivery, banking and group figures

Fixes every finding of the v3.9.7 release health check, each with a test written from its acceptance check.

### Access and delivery
- **Company scope after token authentication (H1).** Frappe checks API keys and tokens after its before-request hook, so a token call was still "Guest" when the company scope ran. The scope check now runs again once the caller is known (auth hook, once per user per request). The group view also checks each selected company itself, and its company picker lists only companies the user may read.
- **Private bank statement PDFs (H2).** Reading a PDF statement goes through the same file check as CSV/Excel statements: the user must be able to read the File, it must be a PDF inside the site's files, and at most 25 MB. Refused before the file is parsed.
- **Scheduled reports (H3).** The recipient policy and the responsible user are set on the schedule record itself, so a save from Desk follows the same rules as a save from Insight. Whoever creates a schedule, or changes its report, recipients, WhatsApp numbers or enabled state, becomes the user it runs as. Recipients are checked again at send time: a recipient disabled since, or a domain removed from `insight_schedule_allowed_domains`, stops the send and records the failure.
- **Control findings (H4).** Changing the status of findings checks every finding's company and write permission first. One refused finding refuses the whole batch and nothing changes.

### Banking
- **Re-reading a statement keeps its history (H5).** Lines are matched by their stable line key: bank transactions, matches, accepted and reconciled states and notes are kept. If a line that already has a bank transaction, or is accepted or reconciled, would disappear (a different file), the re-read is refused and the statement is unchanged.
- **One draft per bank charge (H6).** Drafting charges locks the statement while it works and reuses a line's existing draft journal (draft or submitted) instead of creating another. A cancelled draft is replaced.

### Group view
- **Failed companies are shown, not zeroed (H7).** Each company has a status. When one fails, it is listed as failed and the group total is withheld; a company whose figures are genuinely zero is shown as zero. Each company can be selected once.
- **Translation by calendar month (H8).** Each company's fiscal months are converted to calendar months before a rate is looked up, so a July-start company's July uses July's rate. Figures are grouped by calendar month across companies. A month without a rate is listed (company, currencies, months) and the group total is withheld until the rate is added; a genuine 1.0 rate is not treated as missing.

### Spreadsheet library (H9)
The third-party spreadsheet library (two open advisories, no fixed release on the public registry) is removed. Insight's own small writer and reader (`src/utils/sheet.ts`, on the zip library already shipped) produce the Excel downloads of the budget grid, pivots, Studio and the account map, and read the budget template on import (cached values only, formulas never run, size-bounded). The budget import now takes `.xlsx`; an old `.xls` file must be saved as `.xlsx` first. `npm audit --omit=dev` reports no vulnerabilities.

### Reliability
- **Recovery snapshots.** An incomplete capture is never deduplicated into "skipped": it is stored and flagged every time, so an operation that requires a snapshot is refused on each attempt. Only a complete stored snapshot is reused.
- **Workbook tests.** The LibreOffice workbook checks use a fixture in the repository (unique temporary directory and profile per run, exit status checked, error cells reported) instead of a path on one machine. They skip when LibreOffice is not installed.
- **Node version.** The front-end build needs Node 22.6 or later (it runs TypeScript test fixtures directly); `package.json` now says so.

### Tests
18 Python tests for H1–H8 and snapshots, a front-end test for the new writer and reader (including the server's budget template and a copy re-saved by a spreadsheet application); 799 Python tests pass.

### To verify on staging
Real API-key/token calls, mail delivery to a staging mail sink, ERPNext parity for the group view with live rates, and the bank flow (read, draft, re-read, accept, reconcile) with a real statement.

## v3.9.7 — 2026-11-25 — General Ledger account tree in ERPNext's order

### Changed
The General Ledger's account picker (*Browse tree*) listed accounts in their internal position (`lft`), so top-level groups appeared as 1, 3, 5, 4, 2, 6 and unnumbered accounts came first. It now follows ERPNext's chart-of-accounts tree:
- **Order:** each level is sorted by account name, so 1/0 Assets, 2/0 Liabilities, 3/0 Equity, 4/0 Revenue, 5/0 Costs, 6/0 Operating Expenses. Within a group, numbered accounts come before unnumbered ones (e.g. *3/1/… Capital & Equity* before *Retained Earnings*; *5/1/…* before *Direct Expenses* and *Indirect Expenses*).
- **Collapsed:** top-level groups open collapsed.
- **Labels:** rows read "1/0/00/00/000 - Assets", with ERPNext's dash.

Ticking a group still selects every account under it (nested-set range). The Statement of Account's account list keeps its own order (receivable/payable first).

### Tests
1 Python test (order and fields) and a front-end test reproducing the reported tree; 781 Python tests pass.

## v3.9.6 — 2026-11-15 — ERPNext's options on the Statement of Account and the Ageing

### Statement of Account (Statement from = General Ledger)
ERPNext's General Ledger options, sent to the same server function as the General Ledger:
- **Options:** Disable Opening Balance Calculation, Show Opening Entries (on by default, as before), Include Default FB Entries, Show Cancelled Entries, Ignore Exchange Rate Revaluation and Gain / Loss Journals, Ignore System Generated Credit / Debit Notes.
- **Filters:** Finance Book, Voucher No, Against Voucher No.

### Ageing (AR / AP)
ERPNext's Accounts Receivable / Payable filters, applied to the Payment Ledger calculation shared by the Ageing screen and the ageing pack:
- **Party account:** receivable or payable account.
- **Cost Center:** one or several.
- **Finance Book:** with *Include Default FB Entries*.
- **Group:** Customer / Supplier Group.
- **In Party Currency:** amounts in the account's currency.
- **Ignore Exchange Rate Revaluation and Gain / Loss Journals.**

The pack designer offers the same filters on each AR / AP sheet. They apply with *Allocation: Actual*; the FIFO estimate does not use them.

### Tests
4 new; 780 total. Earlier ageing test stand-ins now accept named query parameters.

## v3.9.5 — 2026-11-12 — Trial Balance: Insight is the default engine

- **Default:** *Calculation* defaults to **Insight**, on screen and on the server when no engine is given. Since v3.9.3 Insight matches ERPNext exactly, and it is faster and handles several cost centres and projects.
- **ERP:** stays available as a cross-check.
- **Saved choice:** uses a fresh browser setting, so every user starts on Insight; a later switch to ERP is remembered.

## v3.9.4 — 2026-11-12 — ERP engine: group rows restored (tree, visuals, net totals)

### Fixed
With *Calculation = ERP (default)*, group accounts (Assets, Liabilities, …) were missing: 163 rows against Insight's 229. The adapter looked ERP's rows up in Insight's chart list, which holds posting accounts only. Without group rows:
- **No tree:** there were no bold group rows, expand/collapse or group subtotals.
- **Gross totals:** the opening and closing totals fell back to ERP's gross Total row (50,480,533.73 instead of 46,941,856.33).

Group accounts are now loaded too, so the ERP view has Insight's full tree and visuals, and its totals are net.

### Confirmed
With full precision (v3.9.3), the Insight engine now matches ERPNext exactly on the reported data: 46,941,856.33 / 78,113,874.19 / 58,365,706.37, Net 0.000.

### Tests
1 new; 776 total.

## v3.9.3 — 2026-11-12 — Trial Balance: full precision (the 0.01); "ERP (default)"

### Fixed: the remaining 0.01
Amounts on this company carry 3 decimals (e.g. 170,084.427). Insight rounded every account to 2 decimals and then added them, so the totals drifted by 0.01. On the reported export, the period debit total moves from …701.96 to …701.97 when rounded per account first. Both engines now keep full precision (6 decimals) for every account, group and total; the screen rounds only for display (the Decimals setting), as ERPNext does.

### Changed: naming
*Calculation:* **ERP (default)** / **Insight**. The engine line reads "ERP Trial Balance".

### Tests
772 total, plus a rounding case for the ERP engine.

## v3.9.3 — 2026-11-12 — ERP engine: halala-exact totals; renamed "ERP (default)"

- **Totals:** each account's figures from the ERP report are rounded to 2 decimals before the net opening and closing totals are added, as ERPNext does. Unrounded values (e.g. 23,582,680.0600000002) could leave 0.01 in the totals.
- **Renamed:** *ERPNext (exact)* is now **ERP (default)**, and the engine line reads **ERP Trial Balance**.

### Tests
1 new; 772 total.

## v3.9.2 — 2026-11-12 — ERPNext engine: net opening/closing totals

### Fixed
With *Calculation = ERPNext (exact)*, the Total row showed opening 50,480,533.73 and closing 64,008,828.45: ERPNext's Total row adds each side gross. ERPNext's screen shows the sum of the netted top-level accounts (46,941,856.33). Opening and closing totals are now built that way; the period totals stay ERPNext's own (78,113,874.19 on both sides, no TB difference).

### Tests
1 new (the reported figures); 765 total.

## v3.9.1 — 2026-11-12 — v3.8.6 + Trial Balance calculated by ERPNext's own report

Built on v3.8.6 (ERPNext's rules in Insight's engine for the General Ledger and Trial Balance), adding the ERPNext engine from v3.9.0, which was built on v3.8.5 in parallel.

### Trial Balance: Calculation — ERPNext (exact) / Insight
- **ERPNext (exact)** (default): runs ERPNext's own Trial Balance on the server and shows it in Insight's screen. Same code and rounding as ERPNext, so the figures are identical.
- **Insight:** Insight's engine, which since v3.8.6 follows ERPNext's rules (Is Opening entries, finance books, period closing, disabled accounts).
- **Automatic fallback:** Insight's engine runs when the selection does not fit ERPNext's report (several cost centres or projects, a subset of root types) or if ERPNext's report fails (logged). A line beside the run time says which engine produced the figures and why.
- **Re-run and cache:** the setting re-runs the report when changed, is remembered in the browser, and is part of the result cache key.

### Tests
764 total: v3.8.6's 761 + 3 for the ERPNext engine.

## v3.8.6 — 2026-11-12 — General Ledger and Trial Balance: ERPNext's rules

Both reports were checked line by line against ERPNext's own General Ledger and Trial Balance (v15 and v16).

### General Ledger: ERPNext's options
| ERPNext option | Default | Effect |
|---|---|---|
| **Finance Book** | none | shown when the site has finance books |
| **Include Default FB Entries** | on | entries in the company's default book are included |
| **Show Opening Entries** | off | off: entries marked *Is Opening* inside the period are part of the opening balance. On: they are listed as rows |
| **Disable Opening Balance Calculation** | off | on: every account opens at 0 and only the period's entries are shown |
| **Show Cancelled Entries** | off | on: cancelled entries are listed (an *Is Cancelled* column is available) |
| **Ignore Exchange Rate Revaluation and Gain / Loss Journals** | off | those journals are left out |
| **Ignore System Generated Credit / Debit Notes** | off | those journals are left out |
| **Voucher No / Against Voucher No** | empty | only that voucher |

- **Headings:** options that change which entries or balances are shown print in the heading of every export.
- **Party grouping** uses the same opening rule.
- **Statement of account** is unchanged: it keeps listing opening invoices as lines.

### Changed results (both reports)
- **Entries marked *Is Opening*:** an opening entry dated inside the period (for example opening balances posted on 1 January) was counted as period movement. It now counts in the opening, as ERPNext. Closing balances are unchanged. Accounts Settings → *Ignore Is Opening check for reporting* is respected.
- **Finance books:** on sites with finance books, entries posted only to a book other than the selected or default one were added on top of the main books. They are now left out, and with a book selected, entries with no book are included, as ERPNext. Sites without finance books are unaffected.

### Trial Balance
- **With Period Closing Entry for opening balances — off** now does what ERPNext does: Period Closing Vouchers are left out of the opening, so income and expense accounts open with what they held before the last closing and retained earnings without the transfer. It has an effect only when a Period Closing Voucher was submitted before the period. In 3.8.5 it showed full income and expense history instead.
- **Disabled accounts** with a balance are listed, so the report still balances.
- **Party lines** under a receivable or payable account follow the row's period (From date), finance book and options; they add up to the account row. They used to run from the fiscal-year start.
- **ERPNext options** re-run the report when ticked.

### Scope
The pivot, multi-period and combo views of the Trial Balance and the Balance Sheet keep their behaviour.

### Tests
17 new; 761 total. The reports' SQL runs against an in-memory copy of GL Entry: every General Ledger option, the opening-entry and finance-book rules in both reports, the period-closing option with and without a closing, disabled accounts, and party lines adding up to the account row. One 3.8.5 test was updated for the corrected period-closing option.

## v3.8.5 — 2026-11-12 — Trial Balance: ERPNext's options

### Added (alongside Insight's existing options)
| ERPNext option | Default | Effect |
|---|---|---|
| **With Period Closing Entry for opening balances** | on | income and expense accounts open from the fiscal-year start (prior years closed to equity), as ERPNext. Off: full history, as before v3.8.4 |
| **Period Closing Entry for current period** | on | off: Period Closing Vouchers are left out of the period columns |
| **Show unclosed fiscal year's P&L balances** | off | on: prior-year income and expense not closed to equity stay in the opening |
| **Include Default FB Entries** | on | with a finance book selected, entries with no book or the company's default book are included too |

- **Cache:** the options are part of the result cache key, so toggling one re-runs the report.
- **Scope:** they apply to the main Trial Balance run. The pivot and multi-period views keep their behaviour.

### Tests
4 new; 744 total. They cover the defaults (Round Off opens at 0 and the closing voucher is in the period), unclosed P&L or the option off (opening 0.01), the period closing entry off (voucher left out), and the default-book condition.

### Next
General Ledger: ERPNext's options.

## v3.8.4 — 2026-11-12 — Trial Balance opening for income/expense; General Ledger account options

### Fixed: Trial Balance showed prior-year amounts in income/expense openings
Income and expense accounts restart at zero each fiscal year (the prior year is closed to equity). The Trial Balance summed their opening from the beginning of time.
- **Effect:** Round Off showed a 0.01 opening that ERPNext shows as 0.00, and the totals carried a 0.01 TB Difference.
- **Now:** their opening counts only from the fiscal-year start to the day before the report's From date, as in ERPNext's Trial Balance. That is zero for a report starting on the first day of the year. Balance-sheet accounts are unchanged.

### Fixed: General Ledger listed accounts without transactions
The options *Show accounts without transactions / with zero closing balance / having only opening balance* reached the server as text. "0" is true in Python, so unticked boxes acted as ticked, and empty accounts (e.g. Main Cash with 0.00 opening and no entries) were listed. They are now converted to numbers. A scan of every report endpoint found no other unconverted yes/no option.

### Tests
3 new; 740 total. They cover Round Off with a 0.01 prior-year amount opening at 0 from 1 Jan, a July start counting Jan–Jun only, the bank keeping its history, and the General Ledger flags being converted.

## v3.8.3 — 2026-11-11 — Allocations with several cost centres; hide rows on conditions

### Added: allocation rows with several cost centres
Allocation rows were computed only for a single selected cost centre; with several selected they were hidden. They now show, combined by a new setting on the run screen, **Allocation with several cost centres** (appears when more than one cost centre is selected; remembered in the browser):

| Mode | What the allocation row shows |
|---|---|
| **Combined — allocations between selected centres cancel** (default) | the sum of each selected centre's allocation; the source's credit offsets the shares it gives to other selected centres, so only flows into or out of the selection remain |
| **Combined — only what is charged into them** | the shares received by the selected centres; credits back to a source are ignored |
| **One row per cost centre** | one row per selected centre, labelled with its name; the combined (cancelling) figure still feeds totals and formulas |

Example: Procurement (source, −300) allocates 200 to Finance and 100 to GMO. With Procurement + Finance selected, the row shows −100, +200, or two rows (−300, +200) respectively.

### Added: hide a row on a condition
Row editor → **Hide row when**: never / every month is zero / the period total is zero / the period total is negative / the period total is positive. Display only: the row still counts in totals and formulas. It also applies to the per-cost-centre allocation rows.

### Tests
4 new; 737 total. They cover the three modes on the example above (visibility, totals using the cancelling figure) and every hide condition. Existing reports are unchanged.

## v3.8.2 — 2026-11-11 — Report printing: % columns, cost centre heading, Trial Balance net values

### Fixed: unticked % columns still printed
The P&L screen's **% Growth / % of Revenue / % Achieved / Variance** ticks were not passed to Excel, PDF, CSV or Print: every export fell back to "on". All four now follow the ticks.

### Added: % on the total column only
New tick-box **"% on total column only"**: the months print figures only, and the % and variance columns appear only under the total (Yearly) column.

### Added: cost centre in the heading
Exports name the selected cost centre(s) in the subtitle, e.g. "FY 2026 · Jan–Dec · Cost centre: GMO · Actuals only · month".

### Trial Balance: net values (as ERPNext)
New **"Net values (as ERPNext)"** option, on by default, applied on screen and in every export.
- **Rows:** each account, group and party row shows opening and closing as one net figure (Dr − Cr).
- **Total:** the sum of the netted top-level groups.
- **Period columns:** unchanged.

Every account already matched ERPNext. Group rows and the Total were added up gross (each side separately), so the reported Trial Balance showed an opening of 50,480,533.74 against ERPNext's 46,941,856.33. With net values they agree. Untick the option for the gross view.

### Next
Allocation printing options (source cost centre: detailed rows or net only, per report; several cost centres: user-selectable mode).

### Tests
A Node group reproduces the reported Trial Balance figures netting to ERPNext's 46,941,856.33, and checks the % toggles wiring. Python suite unchanged.

## v3.8.1 — 2026-11-10 — Health check of 3.8.0 (Neotec AI connection)

### Health check
733 Python tests (731 from 3.8.0 + 2 new), lint and behaviour checks clean; TypeScript and ESLint clean; the four front-end test scripts pass; the production build succeeds; the Insight AI Settings form is valid, with *AI Engine* defaulting to *Insight built-in*.

Security review of the coworker tools:
- **Read-only:** inputs go through Copilot's own validation, and output is limited to 100 rows.
- **Permissions:** finance-read is required. People tools additionally check people access inside the tool itself, so coworkers cannot bypass it.
- **Company scope:** company permission is checked through Copilot's company resolution.

### Fixed: bank-slip reading had no fallback
With AI Engine = Neotec AI, a gateway failure made slip reading (text and image) fail, although 3.8.0 states that Insight's own connection answers instead. Both now log the failure and fall back to Insight's own model, as Copilot and the CFO brief already did.

### Fixed: coworker tools returned empty column names
Copilot columns are `{key, label}`; the tool runner read `fieldname`, so every column name came back as `None`. Tools now return `columns` (keys) and `column_labels`.

### Fixed: the screen showed "v3.7.5"
3.8.0 updated the app version but not the front-end's (`reportManager/package.json`), so Insight's header still read v3.7.5 after deploying 3.8.0. Both are now 3.8.1.

### Tests
2 new; 733 total. They cover a gateway failure falling back to Insight's own model with the failure logged, and coworker tool columns.

## v3.8.0 — 2026-11-10 — Neotec AI connection

### Added: use the Neotec AI gateway (optional)
**Insight AI Settings → AI Engine** now offers **Neotec AI** beside **Insight built-in**. With Neotec AI 4 installed and
this set, every Insight model call goes through Neotec AI's gateway: its providers and routes, fallback that respects
data residency, personal-data masking, compression and the shared usage log (Neotec AI Call Log, app "neotec_insight").
- **Covered:** Copilot (planning and explaining), Studio's AI builder, AI analysis, questions about outside databases,
  the **CFO brief** narrative and the **bank-slip reader** (text and images; images use Neotec AI's Vision route).
- **Fallback:** if the gateway fails and Insight's own connection is configured, Insight's connection answers instead.
- **One click:** Neotec AI's Coworker Setup → Connected apps switches this setting.

### Added: Copilot tools for Neotec AI coworkers
All 17 read-only Copilot tools (KPIs, trends, top accounts and parties, ageing, cash position, dimensions, headcount,
people cost, Saudization, compliance overview, control findings, profit bridge, variance drivers, working capital
cycle, GL anomalies, find records) are offered to Neotec AI coworkers as `insight_*` tools, with the same validation,
company scope and permissions. Finance tools are granted once to the Finance Analyst, people and compliance tools to
the HR & Labor Law Advisor.

### Unchanged
Without Neotec AI, or with AI Engine = Insight built-in, Insight behaves exactly as in 3.7.5.

### Tests
`tests/test_v3_8_neotec_ai.py`: tool schemas for every Copilot tool, integration spec, routing off without the app.

## v3.7.5 — 2026-11-09 — Trial Balance: Net column; choose columns to print/export

### Added: Net column in the Trial Balance
**Net = Closing Debit − Closing Credit** for every account, party line and the total, on screen and in every export.

### Added: Columns chooser on every report
A **Columns** button beside **Layout** in the export bar lists the report's columns as checkboxes. The choice applies to **Print, PDF, Excel, CSV and Image**, is remembered per report in this browser, and **Show all** resets it.
- **Always kept:** the first column (account / party).
- **Unchanged rows:** rows spanning several columns (sections, gaps) are left as they are.
- **Where:** it lives in the shared export bar, so every report has it, not only the Trial Balance.

### Tests
A Node group for the column filter covers hidden columns removed from headers and rows, the first column kept, spanning rows untouched, and no change when nothing is hidden. 726 Python tests pass.

## v3.7.4 — 2026-11-08 — Ageing: pending documents only

### Fixed: settled invoices still listed for Oracle (Invoiced 1,083,261.79 instead of 595,199.63)
Fully settled USD invoices left with a few halalas of exchange or rounding difference were counted as open documents. Their full invoiced and paid amounts went into the row, and their leftovers (−0.06 in total) pulled Outstanding to 395,312.45.
- **Rule:** a document is **pending** only when its remaining balance is at least **1.00**, configurable per AR/AP sheet as *Ignore leftover balances below* (new number option in the pack designer). Smaller leftovers are not listed, as in ERPNext's report and the reference workbook. The Ageing screen uses the same rule.
- **Result:** Oracle shows Invoiced 595,199.63 · Outstanding 395,312.51 (all 31–60), with only its pending documents in the detail sheet. Parties left with only such leftovers (Tawuniya 0.01) disappear.

### Fixed: payments aged by their own date
A Payment Ledger row for a payment can carry a due date taken from a linked invoice. Payments are now aged from their own date, as ERPNext does, so Digital Twins' old overpayment sits in 121+ as in the reference.

### Tests
2 new; 726 total. They cover Oracle with three settled invoices carrying +0.02 / −0.03 / −0.05, Tawuniya with 0.01, and an old Digital Twins overpayment with a recent due date on its row. The reference figures come out, and the threshold is an option.

## v3.7.3 — 2026-11-08 — Ageing screen aligned with ERPNext and the pack

### Changed
The on-screen Ageing tab, with its default "actual" allocation, now reads **ERPNext's Payment Ledger** through the same function as the ageing pack (`ledger_rows`). The screen, the pack and ERPNext's own Accounts Receivable / Payable report therefore show the same figures:
- **Allocation:** payments, returns and journals count against the document they were allocated to, including exchange gain/loss journals.
- **Accounts:** all receivable/payable accounts are included.
- **Ageing:** each document is aged by its own due date.
- **Paid column:** Paid = payments + credit/debit notes + adjustments, as ERPNext shows it.
- **Unchanged:** exclusions, includes, Top N / Others and totals.

The note under the table states the source. The FIFO view remains GL-based, as an alternative. Sites without a Payment Ledger keep the GL engine.

### Tests
2 new; 724 total. The screen endpoint returns Oracle as ERPNext's AP report (595,199.63 / 199,887.12 / 395,312.51, all in 31–60). Exclusion still works, and FIFO stays on its own path.

### Note
The Bill-wise view still builds its per-invoice statement from the GL.

## v3.7.2 — 2026-11-08 — AR / AP ageing pack from ERPNext's Payment Ledger

### Fixed: pack figures differed from ERPNext's Accounts Payable / Receivable report
For Oracle Systems Limited, ERPNext's AP report showed Invoiced 595,199.63 · Paid 199,887.12 · Outstanding 395,312.51, all in 31–60 days. The pack showed Paid 707,017.59 with Adjustment −509,361.34, and part of the balance in 121+ days.

**Cause:** the pack's engines rebuilt the matching of payments to invoices from the GL. That misses links ERPNext made through reconciliation, misses exchange gain/loss journals posted against invoices, and leaves old balances on a second payable account. Historic payments therefore appeared "unallocated", and settled USD invoices kept SAR residue.

**Now:** the pack reads **ERPNext's Payment Ledger**, document by document, as ERPNext's own report does.
- **Documents:** every invoice, return, journal and unallocated payment is a document with its own entry and the settlements allocated to it. **Paid** = payment entries, **Credit/Debit Note** = returns, **Adjustment** = journals and other vouchers (ERPNext's "Paid" = Paid + Adjustment).
- **Ageing:** each document's outstanding is aged by its own due date (or posting date); not-yet-due is kept separate.
- **Accounts:** all receivable/payable accounts are included.
- **Detail sheet:** each party's documents are the same documents, so party totals match the summary by construction. The "Exchange / rounding differences" line is no longer needed.
- **Any report date:** the rule works for past dates too (Payment Ledger rows are dated), so the v3.7.1 "today only" limit is gone.
- **Sign guard:** if a site stores supplier invoices with the opposite sign, it is normalised.
- **Fallback:** sites without a Payment Ledger (pre-v13) keep the GL engine.

### Tests
3 new; 722 total. Oracle's document pattern from the ERPNext exports reproduces the AP report exactly (figures, all in 31–60, the same three documents). An AR customer with a credit note, payment, not-yet-due invoice and unallocated advance lands in the right columns and buckets. A LibreOffice recalculation shows the check rows at 0 and every party "✓ matches summary".

### Note
The on-screen Ageing tab still uses the GL engine.

## v3.7.1 — 2026-11-07 — Ageing pack: "open" means the invoice's own outstanding

### Fixed: USD supplier invoices inflated Invoiced / Paid (reported: Oracle)
The prepared report showed Oracle at **595,200 / 199,887 / 395,313**, while the pack showed **2,299,869.59 / 1,886,583.35 / 395,312.50**. The Outstanding agreed; the "open invoices" did not.
- **Cause:** USD invoices paid at different exchange rates leave small SAR remainders in the ledger. The ledger-based engine treated each of those invoices as still open.
- **New rule:** an invoice is **open when its own outstanding (in its currency) is not zero**, which is ERPNext's rule. **Invoiced** is the SAR total of those invoices. Paid / Debit Note come from settlements applied to them. **Adjustment** holds everything else between Invoiced and the ageing balance (exchange differences, rounding), so the row still balances exactly.
- **Detail sheet:** lists the same open invoices at their own outstanding, plus an **"Exchange / rounding differences"** line when needed, so the party total still matches the summary.
- **When it applies:** the invoice's outstanding is a current figure, so the rule is used for report dates of today or later. Packs dated in the past keep the ledger-based method.

### Tests
2 new; 719 total. They reproduce the Oracle case: 17 residue-only invoices are excluded, the prepared report's figures come out, the residue goes to Adjustment, and the detail lists only the open invoice plus the differences line. They also confirm the rule is used only for current dates. Earlier ledger-path tests are pinned to that path.

## v3.7.0 — 2026-11-05 — Expense Audit (company): steps 1–2

### Added: Performance → Expense audit
Company spending, computed from the bank and card statements already imported in Operations → Reconcile. Personal finances are out of scope. Every figure is computed from the statement lines; nothing is estimated.

**Step 1 — Clean**
- **Accounts:** per account, the bank, currency, first and last date, and number of lines. Overlapping statements count each line once.
- **One cleaned table**, downloadable as CSV: date, account, payee, middleman, cost centre, kind, direction, amount, currency.
  - **Payee names** are cleaned from Saudi bank text: names after TO:/FROM, government and utility billers (MOL, GOSI, EJAR, SE…), clear transaction types (Corporate payroll, Bank fees), else the first meaningful comma-separated part. References, IBANs, bank codes, channel words and dates are removed, and card-processor prefixes are stripped ("SQ *JOES COFFEE 4421" → "Joes Coffee").
- **Money moving between your own accounts is removed** from spending and income:
  - transfers naming the company (4+ character names, whole words);
  - "My Account In Another Bank";
  - same-amount out/in pairs across two company accounts within 3 days.

  Refunds are separated. Card-bill payments with no card statement imported are listed.
- **Middleman charges** (Apple, Google, PayPal, Amazon, Stripe, Paddle, Microsoft) are grouped by amount and day of month, so each hidden subscription shows on its own line.

**Step 2 — First look**
- **Totals:** money in, out and left, for the period and per month.
- **Cost centres, biggest first,** each with its top payees: payroll, loans and financing, rent, government and visas, taxes and Zakat, utilities, telecom, bank fees, software and subscriptions, advertising, professional services, travel, food and catering, other.
  - **Fees** are recognised by the bank's transaction type, not by the word "fee" in a description.
  - **Keywords** match as whole words, so "Current account" is not Rent.
- **Recurring charges** (weekly, monthly, quarterly, yearly) with price, yearly cost, last date, next renewal and price rises.

### Statement reader: rows from the drawn table lines
Where a bank draws row lines (Riyad Bank does, under the date cells), each description is assigned to the row between the same two lines rather than to the nearest date. A long description no longer spills into the next row: on the Riyad statement, the Taj Advertising payment had picked up the next row's text. Amounts and the balance proof were never affected. Pages without drawn lines keep the nearest-date rule.

### Verified on a real Riyad Bank statement (May 2026)
- **Lines:** all 124 lines; only the 900,000 own-account transfer is internal.
- **Totals:** spending 1,322,738.90 equals the statement's debits; money in is 183,389.05.
- **Fees:** 28 fee lines (305.39), the 10,000 international transfer excluded.

### Tests
5 new; 717 total. They cover payee cleaning, cost centres (fee by type, whole words, billers), internal moves (own name, pairs, customer receipts kept as income, short abbreviations not matching inside names), recurring detection (price rise, an Apple subscription, next renewal), and the endpoint end to end (overlapping statements counted once, totals, card payments flagged).

## v3.6.9 — 2026-11-05 — Ageing pack: every party included; mismatches flagged

### Fixed: customers after the 20th showed ageing but no invoices
The bill-wise engine capped its party list at **20**, a limit meant for the Ageing screen. The pack (since v3.6.6/v3.6.7) passed it every party, so the **21st party onward was dropped silently**. Those parties showed:
- Invoiced / Paid of 0;
- empty detail sections;
- ageing buckets (from the other engine) that did not reconcile. On the reported workbook, the AR check row read −37,491.09.

`billwise` now takes `max_parties`. The screen keeps its 20; the pack asks for all parties, for both the summary amounts and the detail sheets.

### Added: per-party reconciliation flag
Each party's invoice detail (open invoices − unallocated) is checked against its ageing balance. A party that does not reconcile is **highlighted on its row**, and a red warning line under the table gives the count. A gap can no longer hide in the check total.

### Tests
4 new; 712 total. They cover the real bill-wise engine with 25 customers (all returned to the pack, including the 25th), the screen still showing 20, the pack asking for all parties, and a mismatching party being highlighted and counted.

## v3.6.8 — 2026-11-05 — Ageing pack: received split into Paid / Note / Adjustment

### Changed
On open invoices, what has been settled is now shown by **how** it was settled, not as one Received figure:

| Column | Settled by |
|---|---|
| **Paid Amount** | Payment Entries |
| **Credit Note** (AR) / **Debit Note** (AP) | return invoices |
| **Adjustment** (new) | Journal Entries and any other voucher (write-offs, contra, exchange differences…) |

- **Source:** each settlement is classified from the bill-wise engine's allocation rows, which record the settling document and the invoice it was applied to.
- **Unallocated items** follow the same rule.
- **Residual:** anything the rows do not explain (rounding) goes to Adjustment, so **Outstanding = Invoiced − Paid − Note − Adjustment** always holds.

### Layout
The new **Adjustment** column follows Credit/Debit Note. Outstanding moves to column G, and Not Yet Due, the buckets and Total Due move one column right. Every formula moves with them: Outstanding, Total Due, the check row, the Dashboard links and the detail sheets' "matches summary" checks.

In "All invoices" mode, Adjustment is 0 (that mode separates notes only).

### Tests
708 total. The reported customer example now asserts the split (Paid 1,700 · Note 100 · Adjustment 100, Balance 4,100). The column-letter expectations of earlier tests were moved to the new layout, and the LibreOffice recalculation check still matches every party total.

## v3.6.7 — 2026-11-05 — Ageing pack: Invoiced / Paid cover open invoices only

### Changed
A customer's Invoiced and Paid columns added up every invoice, including fully settled ones. With Inv001 (1,000, 400 received), Inv010 (3,000, fully received) and Inv045 (5,000, 1,500 received), the report showed 9,000 / 4,900 / 4,100.

It now shows **6,000 / 1,900 / 4,100**: only invoices still open count.
- **Invoiced:** the sum of the open invoices.
- **Paid / Received:** what has been settled on those invoices, including credit/debit notes applied to them, plus payments not yet allocated. So Balance = Invoiced − Paid, and it equals the ageing Outstanding.
- **Source:** the figures come from the bill-wise engine used by the detail sheets, so each party's summary line and its detail section agree.
- **Option:** *Invoiced / Paid columns cover → Open invoices only* (default) or *All invoices*, which gives the previous figures with credit/debit notes in their own column.
- **Footnote:** the sheet's footnote states which basis was used.

### Tests
2 new, including the reported example; 708 total. The credit-note column test now selects "All invoices", where that column applies.

## v3.6.6 — 2026-11-05 — Ageing pack: the documents behind each balance

### Added: AR / AP detail sheets with drill-down
Each AR and AP ageing sheet now gets a detail sheet ("AR Ageing Detail", "AP Ageing Detail"), placed after the summaries.
- **Contents:** for every listed party, the **open invoices** (date, document, type, age, bucket, amount, settled, outstanding) and any **unallocated payments** (shown as negative). The detail comes from the same bill-wise engine as the Ageing screen.
- **Drill down:** each **party name** on the summary is a link to that party's section, and **↩ summary** links back.
- **Open in ERPNext:** each **document number** opens the Sales/Purchase Invoice, Journal Entry or Payment Entry (absolute link, version-aware desk path).
- **Party total check:** each section ends with a party total and a check against the summary's Outstanding ("✓ matches summary").
- **Option:** *Add a detail sheet* on each AR / AP sheet in the pack designer (on by default). Parties hidden as zero balances get no detail section.

### Tests
3 new; 706 total. They cover the links in both directions, the document links, the option off, and a LibreOffice recalculation with every party total matching the summary. One existing test now checks the first three sheets, since the detail sheets follow them.

## v3.6.5 — 2026-11-05 — Ageing pack: zero balances hidden by default

### Changed
AR and AP ageing sheets no longer list parties whose outstanding is 0 (fully settled).
- **Negative balances are kept:** advances or overpayments (e.g. a supplier at −5,889.20) still show.
- **Option:** **Show parties with a zero balance** on each AR / AP sheet in the pack designer (off by default); it can also be passed from the Ageing screen's download.
- **Totals:** the Outstanding, ageing-bucket and Total Due totals, the check row and the Dashboard are unchanged. The Invoiced, Paid and Debit/Credit Note column totals cover the listed parties only.

### Tests
3 new; 703 total. They check that settled suppliers are hidden while the open and negative ones remain, that the option brings them back, and that the option is offered on both sheets.

## v3.6.4 — 2026-11-04 — People & Payroll: defined (master) payroll corrected

### Fixed: "Defined (master)" and "Next payroll" overstated the salary bill
The total summed **every employee's latest Salary Structure Assignment**:
- **People who had left:** employees who had left still had their last salary counted.
- **Future-dated assignments:** an increment dated next month already counted as current.

Now it counts **the assignment in effect on the date** (`from_date` ≤ as of), only for **employees still employed**: status Active, or a relieving date after the as-of date (serving notice).
- **Selection:** the latest assignment is chosen by comparing effective dates, not by relying on query order.
- **Knock-on figures:** "Defined (master)", "Next payroll" and the variance against processed payroll all use the corrected figure.
- **EOSB provision:** the wage behind it also uses the assignment in effect today, not a future-dated one.

### Added: Check employees
Next to *Defined vs processed*, **Check employees** lists every employee with an assignment: their Base, effective date, status, and whether they are **counted** or **excluded** (and why: *Left — relieved …*, *assignment only from …*). The counted total, the excluded total and the figure previously shown are given, so the change is explained employee by employee.

### Tests
3 new; 700 total. They cover:
- an employee with an older and a current assignment;
- an employee who has left;
- an employee whose only assignment starts later;
- a future increment, and its taking effect on its date;
- an employee serving notice;
- the previous total reproduced exactly.

## v3.6.3 — 2026-11-03 — One place for bank reconciliation

### Changed: Operations → Reconcile is the single reconciliation place
There were two paths: the Bank tab's older *Statement Import / Reconcile / Report* buttons, and the newer Reconcile tab. They are consolidated into **Reconcile**, keeping the best of each.
- **Statements (main flow, steps 1–4):**
  - **Upload:** accepts **PDF, CSV or Excel**. PDFs are read with the bank formats; CSV and Excel with the existing reader. Every file goes through the same **running-balance proof**, with the line order detected from the balances.
  - **Then:** Bank Transactions → matching → review → ERPNext reconciliation.
- **Matching:** the reference, amount + party and combination passes, plus **invoice numbers** from the old path. An invoice number in the bank text, in any spacing (`INVOICE ACC SINV 2026 00244`), matches the Payment Entry that settles that invoice. Validated AI suggestions cover the rest.
- **Bank fees** (from the old path): *Draft entries* splits **fee and input VAT** automatically when the line states them and they add up (Dr Bank charges 5.00 + Dr Input VAT 0.75 / Cr Bank 5.75), using the saved charges and VAT accounts.
- **Merchant settlements:** the card-settlement import, a different kind of file, is kept as its own view.
- **Report:** the printable Reconciliation Report.

### Changed: Bank tab = payment/transfer slips
The Bank tab is the slip reader again, with a pointer to Reconcile for statements. The old duplicate matching screen is removed; its server endpoints remain for compatibility.

### Tests
3 new; 697 total. They cover the invoice-number pass winning over an equal-amount look-alike, an Excel statement proven with the fee split into charges and VAT, and the single-place screens.

## v3.6.2 — 2026-11-01 — Bank Format Mapper: define new banks without code

### Added: Reconcile → Bank formats…
Teach Insight a bank's statement layout from one sample PDF:
1. **Upload a sample statement.** The mapper lists the lines that look like a column header (several words, at least three known column words) as word chips.
2. **Pick the header line.** Each column (Date, Details, Reference, Cheque no., Transaction type, Credit/deposit, Debit/withdrawal, Balance) is **suggested automatically** from English and Arabic keywords (e.g. Credit / Deposit / دائن / إيداع, Balance / الرصيد). Every suggestion can be changed from a dropdown.
3. **Date format and line order** are suggested from the file: the date format that parses the most dates, and the order (newest or oldest first) in which the balances prove.
4. **Test on the sample** runs the real reader and the running-balance proof: *✓ N lines read, every balance proven*, with opening, credits, debits, closing and a preview. Failing lines are shown first, in red.
5. **Save** creates or updates an **Insight Bank Format**. Saving is refused unless the sample proves, so a half-mapped format can never be saved.

Saved formats are used at once by Reconcile (format selector) and by the Bank tab's statement import (all formats are tried). Existing formats can be opened and edited in the mapper. Only Accounts or System Managers can define formats.

### Improved reader
- **Phrase-aware headers:** words with a small gap between them form one phrase ("Transaction Date"), mapped by its meaning and labelled by its first word.
- **Repeated first words:** labels may name an occurrence (`Transaction#2`), so "Transaction Date" and "Transaction Type" on one line are told apart.
- **Riyad Bank check:** mapped blind from the sample, the Riyad Bank layout comes out identical to the built-in format: 124 lines, every balance proven.

### Tests
5 new; 694 total. They cover:
- a synthetic second bank (oldest first, repeated "Transaction" headers, Deposit/Withdrawal, dd-Mon-yyyy) taken from inspection to test, save and the Bank tab's import;
- Arabic headers;
- a mapping that does not prove being refused on save;
- required columns, and managers only.

## v3.6.1 — 2026-11-01 — Bank tab: statement import reads PDFs

### Fixed: "Please export the statement as CSV or Excel — PDF statement parsing isn't reliable…"
The Bank tab's statement import (`statement_reader`) refused PDFs. It now reads them with the bank-format reader introduced in v3.6.0:
- **Format selection:** every **Insight Bank Format** is tried, and only one that reads the lines **and proves every running balance** is used.
- **Refused clearly:** a PDF that reads but does not prove is refused, with the number of failing lines. A layout matching no format names the formats tried and explains how to add one; scanned (image) PDFs are noted as unreadable this way.
- **Same downstream handling:** PDF lines go through the importer's own normaliser, so they get the same direction, fee/VAT split, invoice reference and counterparty IBAN as CSV/Excel lines. CSV and Excel are unchanged.
- **Upload:** the file picker now accepts PDF.

### Fixed: fee and VAT split on PDF text
Extracted PDF text can place an Arabic word between "FEE" and its amount ("FEE تحويل , 0000000000000.50 SAR"). The fee pattern now allows that.
- **On a 124-line Riyad Bank statement:** 28 fee lines were split, none were missed, and fee + VAT equals the line's debit on every one.

### Tests
5 new; 689 total. They cover PDF lines in the importer's shape, an unproven PDF refused with its reason, an unknown layout naming the formats tried, the upload accepting PDF, and the fee split with interleaved Arabic.

## v3.6.0 — 2026-11-01 — Bank reconciliation from statement PDFs

### Added: Operations → Reconcile
1. **Read:** upload a bank statement PDF for a company Bank Account. Lines are read from each word's position on the page, so multi-line Arabic/English descriptions and empty debit or credit cells come out right. A row is anchored on its date; other words belong to the nearest row.
2. **Prove:** every running balance is checked in posting order (previous + credit − debit = balance). The screen shows the period, opening, closing, credits, debits and *✓ N lines proven*. A line that breaks the chain is highlighted, and **nothing can be posted until the statement proves**.
3. **Bank Transactions:** one submitted ERPNext Bank Transaction per line. A stable line key prevents duplicates, including identical fee lines on the same day.
4. **Match:** three rule passes against unreconciled Payment Entries and Journal Entries on the bank's GL account:
   - a reference appearing in the bank text (amount and direction agree);
   - amount and date, preferring the party named in the text;
   - 2–3 entries of one party adding up to the line.
5. **AI suggestions:** for the rest, through Insight's own AI client. Every suggestion is re-checked by the same rules (exact amount, direction, date within 7 days, each entry used once) and capped at 90% confidence, so a person accepts it.
6. **Review:** accept, skip or reset lines, or **Accept all ≥ 90%**. **Draft entries** for unmatched lines such as bank fees (charges account vs bank).
7. **Reconcile:** accepted lines go through ERPNext's own `reconcile_vouchers`, so the standard Bank Reconciliation Statement agrees.

### Bank formats are settings
**Insight Bank Format** holds the column header labels, the date format, whether lines are newest or oldest first, and the footer words to ignore. **Riyad Bank — Account Statement** is included (newest first, dd/mm/yyyy).
- **Header detection:** the column header is found on the line of the date label, so identical words elsewhere on the page (a "Transaction Type" field in a details box) are ignored.
- **Verified on a real statement:** a 13-page, 124-line Riyad Bank statement for May 2026 read completely, with every balance proven (opening 421,771.61 + credits 1,083,389.05 − debits 1,322,738.90 = closing 182,421.76).

### Technical
- **PDF reading:** uses PyMuPDF, already an Insight dependency, so no new package is needed on client sites.
- **Backups:** bank formats and statements are included.

### Tests
7 new, on a synthetic statement in the Riyad layout (real statements hold bank data and are not shipped); 684 total.
- **Reading:** the decoy header, the balance proof including a misread line, and distinct keys.
- **Matching:** all three passes with no entry used twice, and the AI validator.
- **End to end:** read → transactions (never twice) → match → accept → reconcile; a balance error blocks posting.

## v3.5.0 — 2026-11-01 — Insight Controls: continuous finance checks

### Added: Compliance → Controls
Checks run every day in the background, and on demand with **Run now**:

| Control | Default severity | Setting |
|---|---|---|
| Possible duplicate purchase invoice (same supplier bill number, or same amount within N days) | High | days apart |
| Possible duplicate sales invoice (same customer and amount within N days) | Medium | days apart |
| Negative stock (item below zero in a warehouse) | High | — |
| Large round cash/bank journal without a cheque/reference number | Medium | smallest amount |
| Stock received at an unusual rate (vs the item's 90-day average in that warehouse) | Medium | % away |
| Possible duplicate stock entry (same type, date, warehouses and value) | Medium | — |
| Payment not allocated to any invoice after N days | Low | days |

Each control can be switched on or off, with its severity, threshold and look-back adjusted (**Rules**).

### Findings that live across runs
Every issue is one **Insight Control Finding**, with first seen / last seen; re-runs never raise it twice.
- **Statuses:** Open → Acknowledged → Fixed or Dismissed (with a note).
- **Self-closing controls** (negative stock, unallocated payments) close the finding when the cause disappears and reopen it if it returns.
- **Other controls** close a finding when its document is cancelled or deleted.
- **A person's dismissal is never undone** by a later run.

### Notifications, screen and Copilot
- **Notifications:** new High findings notify Accounts Managers.
- **Screen:** clickable document links, severity counts, filters, and bulk Acknowledge / Mark fixed / Dismiss / Reopen.
- **Copilot:** "show open findings", "any duplicate invoices?" and "فواتير مكررة" summarise open findings by control and severity.

### Safety
- **Permissions:** only Accounts or System Managers change statuses or rules; reading needs finance access and respects company scope.
- **Isolation:** each control runs on its own per company, so one failing check is logged and the others still run.
- **Plain SQL:** the checks use plain SQL, so they behave the same on Frappe v15 and v16.
- **Backups:** rules and findings are included; findings hold the audit trail of decisions.

### Tests
10 new; 677 total. They cover every lifecycle path, the detection logic, the runner end to end (seeded rules, no duplicates on re-run, close and reopen, failure isolation), manager-only status changes, and Copilot routing.

## v3.4.7 — 2026-11-01 — Letterhead images span the page width

### Changed: a single-image letterhead fits the printable width
A letterhead whose header (or footer) is one image printed at the image's own size, centred, so its logos sat inside the page instead of at the margins.
- **Fit page width:** such an image is now drawn at **100% of the printable width**, with its height in proportion, so its left and right parts reach the margins.
- **Follows the page:** this follows the chosen **orientation** (portrait or landscape) and **paper size** (A4, A3, Letter, Legal) automatically.
- **Other letterheads:** letterheads made of several images or HTML are printed as designed.
- **Setting:** *▤ Layout → Letterhead image size*: **Fit page width** (default) or **As designed**.
- **Image-based letterheads:** headers and footers built from the letterhead's images use the full width too.

### Tests
Fitting a single image (fixed size removed, either quote style), several images and text-only HTML left unchanged, the "As designed" option, and the server-built image letterheads; 667 total.

## v3.4.6 — 2026-11-01 — Letterhead printed as designed; custom header & footer images

### Fixed: the ERPNext letterhead's header looked different and its footer was missing
Insight used only the letterhead's logo and text fields to rebuild its own header band; the letterhead's own header and footer (images or HTML) were not printed.
- **As designed:** with a Letter Head chosen in ▤ Layout, Print and PDF now print its **header and footer as designed in ERPNext**. The header sits above the report title and period; the footer is in the repeating footer on every page.
- **No duplication:** Insight's band hides its own logo, company, address and VAT number, since the letterhead carries them.
- **Image-based letterheads (Source = Image):** the header and footer are built from their images when the HTML is empty.
- **Previous behaviour available:** *Letterhead style → Insight band* uses only the letterhead's logo and details, as before.

### Added: header & footer images in ▤ Layout
- **Images:** **up to 3 images** for the header and 3 for the footer, uploaded from the dialog as public files. One image prints on the left; two on the left and right; three on the left, centre and right. The images can be used with or without a letterhead.
- **Size and rules:** image height (mm), a line under the header and a line above the footer.
- **Footer text:** extra lines, escaped as plain text.
- **Layout method:** images are placed with a plain table so the PDF engine lays them out reliably.

### Note
Excel keeps the letterhead's logo and details in its header rows; header and footer images apply to Print and PDF.

### Tests
A Node group for the header/footer frame (letterhead as designed, band style, image placement, escaping, empty) and 2 Python tests for image-based letterheads; 667 total.

## v3.4.5 — 2026-10-29 — Statement: click a document number to open it

### Added: document links
- **General Ledger source:** **Voucher no.** opens its own document (Sales Invoice, Payment Entry, Journal Entry…) and **Against voucher** opens the invoice it settles.
- **Ageing source:** each open **invoice** and each **unallocated payment** opens its document.
- **Everywhere:** links work on screen (new tab), in the **PDF** (clickable) and in **Excel** (HYPERLINK cells).
- **Version-aware:** links use the desk path for the running version (`/app` on v15, `/desk` on v16).
- **Off the machine too:** exported links are absolute, so they work when the file is opened elsewhere. Opening one still needs an ERPNext login with access to that document.

### Tests
Link building, encoding and per-column targets in the Node test; 1 Python check; 665 total.

## v3.4.4 — 2026-10-29 — Statement: one line per invoice

### Changed: invoices print at their total on one line
In this ledger a Sales Invoice posts its receivable as two lines (e.g. 10,000 revenue and 1,500 VAT), so the statement showed every invoice twice. **One line per voucher** (Statement, General Ledger source; on by default) merges consecutive lines of the same voucher — same voucher, date and against-voucher — into one line at the voucher total (11,500), with the running balance taken from the voucher's last line.
- **Unchanged:** totals and the closing balance stay the same, and separate payments stay on separate lines.
- **Raw lines:** untick the option to see the raw ledger lines. The choice is remembered.

### Tests
A Node test using the lines from the customer's statement, run in every build, and 2 Python checks; 664 total.

## v3.4.3 — 2026-10-29 — Statement: customer above the table

### Fixed: the customer line printed inside the letterhead band
On Statement of Account the "Customer: …" line sat between the title and the company's address, name, VAT number and period. Documents now have a **party block**, printed directly **above the table's column headings**:
- **Print and PDF:** it is a row in the table header, so it repeats at the top of every page of a long statement. It is left-aligned, with the name in bold.
- **Excel:** it sits directly above the column headings.
- **CSV:** it is listed after the title lines.

The header band keeps the company's identity and the period; the Statement no longer puts the party in the subtitle. Other reports are unchanged.

### Tests
3 new; 662 total. They check the order (letterhead band, then the party, then the column headings), the party repeating in the table header, and the Excel placement.

## v3.4.2 — 2026-10-29 — PDFs: table lines and header shading restored

### Fixed: no row borders in PDFs (statements, GL and every other report)
The shared print styles colour table rules and shading with CSS variables (`var(--th-rule)`, `var(--th-strong)`, `var(--th-head-bg)`). Server-side PDFs are rendered by wkhtmltopdf, whose QtWebKit engine does not support CSS variables, so every border and background written that way was silently dropped. The PDFs lost their row lines, header shading and the rules above totals, while browser Print looked right.

The PDF pipeline (`api/pdf.py`) now resolves every `var(--name[, fallback])` to its value before rendering:
- **Nested variables:** a variable defined through another variable is resolved.
- **Overrides:** later `:root` declarations win, as in the browser cascade.
- **Fallbacks:** a fallback is used when a variable is undefined.
- **Inline styles:** they are resolved too.

Because the fix sits in the PDF pipeline, it applies to every PDF Insight produces: Statement, General Ledger, financial statements, VAT and packs. The **Table lines** setting in ▤ Layout (grid / rows / none) now takes effect in PDFs as well.

### Tests
4 new; 659 total.

## v3.4.1 — 2026-10-29 — Statement accounts, all GL fields, column print order

### Fixed: Statement from General Ledger failed with "Select at least one account"
- **Server default:** a statement for a customer or supplier no longer needs an account. With none chosen, the company's **receivable** (customers) or **payable** (suppliers) ledger accounts are used. A plain General Ledger with no account still asks for one, and an empty party list (`"[]"`) does not count as a party.
- **Account selector:** the Statement has an optional **Accounts** selector (searchable; receivable and payable accounts listed first) to narrow it to specific accounts.

### Added: all GL Entry fields, including Against Voucher
The GL engine now also returns **Against Voucher Type**, **Against Voucher**, **Against**, **Finance Book**, **Is Opening**, **Account Currency**, and debit/credit in account currency. The General Ledger and the Statement offer all of them in the field picker, along with Party Type and Party.

### Added: column print order ("print placement")
The field pickers in the General Ledger and the Statement show the chosen columns as a **Print order** list:
- **Arrange:** ↑ / ↓ move a column and × removes it; clicking "＋ field" adds it at the end.
- **Applies everywhere:** the order is used on screen and in Print, PDF, Image and Excel (e.g. Voucher No, Against Voucher, Remarks, Debit, Credit, Balance).
- **Default:** the Statement's GL view starts as Date, Voucher no., Against voucher, Remarks, Debit, Credit, Balance.

### Tests
5 new; 655 total. They cover receivable/payable defaults for customer and supplier statements, a plain ledger still requiring an account, against-voucher fields selected and returned, and both screens following the picker order.

## v3.4.0 — 2026-10-28 — Report layout and letterhead per report; Statement of Account

### Added: "▤ Layout" on every exporting report
General Ledger, Balance Sheet, Profit & Loss, Trial Balance, Allocation and the new Statement each have a **Layout** button next to the company-wide **⚙ Setup** (Brand Kit). It holds settings for **that report only**:
- **Letterhead:** any ERPNext Letter Head (or the Brand Kit's own identity). It supplies the logo, company name, VAT number, address and contact lines, and footer text.
- **Positions:** logo, title, company, header text/address, period, footer text and "printed on" can each be left, centre, right or hidden, plus page numbers.
- **Page and text:** orientation, paper size (A4, A3, Letter, Legal), title size, table text size and table lines (grid, rows, none).

Every setting has a "Default" that keeps the Brand Kit's value. Settings are saved per report and company, in the browser.
- **All outputs:** Print, PDF, Image and Excel all resolve the brand through one function, so the layout and letterhead apply to every output.
- **Letterhead indicator:** the chosen letterhead's name shows on the Layout button.

### Added: Reports → Statement (Statement of Account)
A statement for one customer or supplier, with a choice of source:
- **General Ledger:** the opening balance, every transaction with running balance (date, voucher, remarks, description, against, cost centre, project, debit, credit, balance), totals and the closing balance. Uses the GL engine with a party filter.
- **Ageing (open items):** each open invoice with date, age, bucket, invoice amount, paid/adjusted and outstanding; unallocated payments; the bucket summary; and the balance due as at the chosen date. Uses the bill-wise engine.

A **Fields** picker per source (remembered) chooses the columns. Exports go through the same bar, with the same Layout and letterhead. Orientation switches to landscape when more than seven columns are shown, unless the layout says otherwise.

### Tests
4 Node groups (`npm run test:print`, also run in every build) and 4 Python checks; 650 total.
- **Print logic:** "Default" never overrides the Brand Kit; report settings win element by element without changing the Brand Kit itself; the letterhead mapping turns its footer into plain text with scripts dropped.
- **Wiring:** every exporting report has its own layout key, exports apply layout and letterhead, and the Statement uses both sources.

## v3.3.1 — 2026-10-27 — Top customers by the amount actually due

### Changed: Top 5 ranks by overdue, not total balance
The Top 5 ranked by total outstanding, which includes invoices not yet due, so a customer whose whole balance was current could top the list.
- **Ranking:** it now ranks by **Due (overdue) = outstanding − not yet due** and shows that amount in bold, with Outstanding alongside for context. Customers with nothing overdue are left out.
- **Heading:** "Top 5 AR Customers by Overdue Balance".
- **Option:** "Rank top tables by" on the Dashboard sheet switches back to total outstanding.

### Changed: AR sheet has a "Not Yet Due" column (as AP)
The column is needed to show what is actually due. It is on by default and can be switched off per sheet. The sheet still reconciles: Total Due includes Not Yet Due, so Outstanding − Total Due = 0.

### Fixed: blank amounts in previews
Top-table amounts were formulas linking to formulas, which email, WhatsApp and Drive previews show as blank.
- **Top tables:** the amounts are now written as values, since the ranking is fixed at download time anyway.
- **Rest of the workbook:** it is flagged to recalculate fully when opened in Excel. The dashboard note says which figures are live.

### Tests
2 new; 646 total. They include a customer with the largest balance, all of it not yet due: it is excluded from the overdue ranking and first when ranking by outstanding. Recalculated in LibreOffice: no errors, check rows 0.

## v3.3.0 — 2026-10-27 — Ageing pack: Top 5 receivables, header and colours

### Added: Top 5 AR customers table on the Dashboard (always printed)
"Top 5 AR Customers by Outstanding Balance" (#, Customer Name, Outstanding) is printed under the two ageing summaries, as in the client's template.
- **Ranked over all customers:** it is ranked over **all** customers on the AR sheet, whatever is selected on the Ageing screen (the screen's Top N, party filters and exclusions do not apply), and customers with no balance are skipped.
- **Live links:** each amount is a link to that customer's Outstanding cell (`='AR Ageing'!F{row}`). The template's `LARGE()` approach can pair the wrong name with an amount when two balances are equal; this cannot.
- **Options on the Dashboard sheet:** the number of rows (default 5; 0 hides the table) and an optional Top N **suppliers** table (default off).

### Added: header and colour settings (Dashboard sheet options)
- **Header text:** a header title (blank = "AR & AP Ageing Report — Executive Dashboard") and a header subtitle (blank = the company name), also used on the AR and AP sheets.
- **Colours, as hex:**

  | Setting | Default | Used for |
  |---|---|---|
  | Heading | `57257D` | sheet titles, table header rows, Top N bar |
  | Summary bars | `262626` | dashboard section and total bars |
  | Text | `1A1A2E` | body text |
  | Totals | `7030A0` | total rows, Top N amounts |
  | Banding | `F7F5FA` | alternate rows |

  The defaults are the client's template colours. An invalid colour falls back to the default.
- **Template styling:** Arial; 16 pt titles; 9 pt tables; 8 pt grey row numbers and report details; white bold header text; total rows with a thin top and double bottom border.

Existing packs need no change: an empty Dashboard configuration gives the template look with the Top 5 table.

### Tests
4 new; 644 total. Recalculated in LibreOffice: 59 formulas, no errors; the Top 5 evaluates in the right order, with zero balances skipped.

## v3.2.1 — 2026-10-27 — Ageing pack: server error fixed, download from the Ageing tab

### Fixed: "Cannot convert {'key': 'b30', 'en': '0–30 Days', …} to Excel"
The ageing engine returns each bucket label as a bilingual object (`key`, `en`, `ar`), and the pack wrote those objects into the header row, which Excel refused. Labels are now written as text in the pack's language (English, Arabic, or both).
- **Why the tests missed it:** v3.2.0's tests used a fake engine that returned plain strings. They now use the real label builder, and they reproduce the reported error when the old line is put back.

### Changed: download from the Ageing tab
The pack lived only under Compliance → Export Packs. The **Ageing (AR/AP)** tab now has **⬇ Download pack**, which builds the AR & AP Ageing workbook (dashboard, AR, AP) for the company and **As of** date on screen, using the screen's slabs, days or months, and due/posting basis.
- **Server side:** `generate_pack` accepts `overrides` for these options only (slabs, `based_on`, mode); unknown keys and invalid values are ignored.
- **Pack created if missing:** the pack is created on the fly if the site has not migrated since v3.2.0 or the pack was deleted.

### Tests
11 new; 640 total. Recalculated in LibreOffice: 44 formulas, no errors, both check rows 0.

## v3.2.0 — 2026-10-21 — "AR & AP Ageing" download pack

### Added: a month-end ageing pack, built like the VAT pack
Reports → Packs now includes **AR & AP Ageing**, laid out like the client's month-end workbook. Pick the period; the **To** date is the report date.
- **Dashboard:** AR and AP ageing summaries, each bucket and Total Outstanding, plus "Over 90 days, % of total". These are **live formulas linked to the two detail sheets**, moved to the front.
- **AR Ageing:** one row per customer. Columns: #, Party Name, Invoiced Amount, Paid Amount, Credit Note, Outstanding, the ageing buckets (0–30 … 121+ Days) and Total Due.
- **AP Ageing:** the same per supplier, with Debit Note and a separate **Not Yet Due** column.

### How the figures are built
- **Same engine as the Ageing screen:** GL-based, with payments matched to the invoices they settle.
- **Notes shown apart from payments:** credit and debit notes (return invoices posted to the party account) are shown on their own, so Paid + Note = the engine's settled amount and Outstanding is unchanged.
- **Formulas, not pasted values:** Outstanding (= Invoiced − Paid − Note), Total Due (sum of buckets), the total row and the dashboard are all formulas.
- **Check row:** every sheet has "Outstanding − Total Due (should be 0)", plus a source note and the generation time.
- **Layout:** Arial; header, banding and total row in the template's style; panes frozen at C10.

### Options and pack setup
- **Options per sheet:** the ageing range (default 30, 60, 90, 120), age from due or posting date, and (AP) whether to show Not Yet Due separately.
- **Pack setup:** the pack is seeded on migrate and never overwritten once edited; it can be copied or rearranged in the pack designer like any pack.
- **Engine flag:** the ageing engine gained an optional `split_not_due` flag. It is off by default, so the Ageing screen is unchanged.

### Tests
4 new; 629 total.
- **Layout:** the sheets, headers, report date and frozen panes match the template.
- **Notes and formulas:** notes are split from payments, and the formulas and dashboard links are right.
- **Seeding:** the pack is seeded once.
- **Recalculation:** recalculated in LibreOffice, all 44 formulas evaluate with no errors; Outstanding equals Total Due on both sheets and both check rows read 0.

## v3.1.1 — 2026-10-21 — headcount cross-tabs (Saudi / non-Saudi per department)

### Fixed: "Department wise saudi and non-saudi employee head count" gave departments only
Headcount grouped by one dimension, so the Saudi split was dropped and the explanation wrongly said nationality was not in the data.

### Added: a second dimension as columns
- **Saudi split:** "Saudi and non-Saudi" (also "saudi vs", "non-saudi", "السعوديين وغير السعوديين") splits each row into **Saudi · Counted as Saudi · Non-Saudi · Nationality missing**. It uses the same values as Insight Saudization Rules (GCC counted as Saudi by default) and adds each row's **Saudi share %**.
- **Any second field:** "by department and gender", "branch wise by nationality" and the like put the second field's values as columns (top 8, plus Other).
- **Totals and charts:** every row has a Total, and the chart shows one bar series per column.
- **Unknown fields refused:** a second field that does not exist is refused, with the choices listed.
- **Plain share:** the title gives the overall plain Saudi share and points to the Saudization estimate for the weighted Nitaqat view.

### Tests
3 new, including the reported question; 625 total.

## v3.1.0 — 2026-10-21 — Nitaqat-style Saudization estimate and a compliance overview in the Copilot

### Added: Insight Saudization Rules (Desk → Insight Saudization Rules)
One settings page holds everything the estimate depends on. It is pre-filled with commonly published values, and the page states plainly that every value must be **verified in Qiwa**: MHRSD sets them and revises them, and band thresholds depend on the company's activity and size.
- **Who counts as Saudi:** the values meaning Saudi, plus other nationalities counted as Saudi (GCC by default).
- **Part-time:** which employment types are part-time, and their weight.
- **Disability:** a disability check field and its weight.
- **Wage rules:** the monthly wage source (Salary Structure Assignment, an Employee field, or not used), the full-count wage, a floor below which a Saudi does not count, and the weight in between.
- **Bands:** the thresholds for your activity (Platinum, High Green, Medium Green, Low Green; below that is Red).

Only System Managers and HR Managers can edit; Accounts Managers can read. The page is included in backups.

### Added: Copilot — Saudization estimate
Ask "What is our Saudization?", "nitaqat band" or "سعودة". You get a table by category:
- Saudi;
- part-time;
- below the full-count wage or the wage floor;
- disability;
- counted as Saudi;
- non-Saudi;
- nationality missing.

Each category shows its weight and how many count as Saudi. The title gives the weighted %, the band and **how many more Saudi hires reach the next band**.
- **Unknown wages:** an employee whose wage is unknown is counted fully and listed for checking.
- **Labelled as an estimate:** a closing line states that the figures come from the rules page and must be verified in Qiwa.
- **Separate from headcount:** headcount by nationality now labels its figure "Saudi share (plain count)" and points to this estimate, so the two are not confused.

### Added: Copilot — compliance overview
Ask "Are we compliant?", "iqama status", "ZATCA", "GOSI" or "امتثال". You get a checklist with a status (OK, Attention, Unknown or Info) and a reason for each area:
- the Saudization band (estimate);
- employee records missing nationality, ID/iqama number or bank account, or with no such field on Employee;
- IDs or iqamas expired or expiring within 60 days, when an expiry date field exists;
- the VAT position for the period (from the ZATCA return);
- the Zakat estimate.

Each area is checked on its own: a missing permission or module marks that line "Unknown", with the reason, and the rest of the overview still reports. The people areas need HR, payroll or executive access.

### Tests
9 new; 622 total. They cover:
- every weighting;
- the bands, including no thresholds set;
- the gap formula (23 of 61 needs 3 hires to reach 40%);
- the end-to-end estimate with wages from salary structure assignments;
- the overview surviving a failing area;
- HR access enforced;
- routing in English and Arabic.

## v3.0.2 — 2026-10-21 — headcount by nationality, with Saudization

### Fixed: "employees by nationality" answered by department, or not at all
Headcount could only group by a fixed list (designation, department, branch, grade, employment type, company, status).
- **Unknown grouping:** when a question asked for anything else, the built-in rules **silently fell back to department**, which looked like an answer but wasn't.
- **No route:** the AI planner had no tool that fitted, so it answered "couldn't map".

### Changed
- **Any Employee field:** headcount groups by any readable Employee field, resolved from the wording ("by nationality", "nationality wise", "حسب الجنسية", "by job title", "by gender"…).
  - **Matching:** the fieldname, a `custom_` field, or the label, so a site's `custom_nationality` is found.
  - **Excluded:** pay and other numeric fields.
- **No silent fallback:** a grouping that matches no field is **refused**, with the list of fields that can be used. Department is only the default when a question names no grouping at all.
- **Share column:** each group shows its share %.

### Added: Saudization
Grouping by nationality adds the **Saudization share** (Saudi employees ÷ active employees) to the title, e.g. "Saudization 38.5% (23 Saudi of 61)".
- **Saudi detection:** "Saudi", "Saudi Arabia" and the Arabic forms all count as Saudi.
- **Wording:** "Saudization", "Nitaqat", "سعودة" and common misspellings route there directly.

The People access rule still applies: HR, payroll or an executive role.

### Tests
4 new, including both reported questions and a site with a custom nationality field; 616 total.

## v3.0.1 — 2026-10-21 — headcount means employees; payables with POs on the Ageing screen

### Fixed: "headcount by designation" counted designations, not employees
Asked "What is the total headcount across all 99 designations?", the Copilot listed 99 job titles with a count of 1 each.
- **The cause:** it had searched the *Designation* list. Its document shortlist ranks by word overlap with the question, so "designation" made the Designation doctype the top match.

### Added: people tools in the Copilot (HR or payroll access needed)
- **Headcount** counts **employees**, active by default, by designation, department, branch, grade, employment type, company or status (status includes leavers). The total is in the title.
- **People cost** totals payroll from **submitted salary slips** in the period (gross pay, net pay, employees paid), by department, designation or branch. Needs HRMS.
- **Routing:** people questions are matched before finance ones. Any question that mentions employees or staff together with a grouping goes to Headcount, and payroll wording goes to People cost, in English and Arabic. "Expenses by department" is still the finance split.
- **AI guidance:** the AI planner is told never to answer headcount by counting Designation or Department records.
- **Permissions:** both tools apply the v2.90 People rule (HR, payroll or executive access) and read Employee and Salary Slip through permission-checked queries.

### Added: payables including open purchase orders, from the Ageing screen
With **Payables (AP)** selected, links to *Accounts Payable with PO* (detail) and *Accounts Payable Summary with PO* appear beside the AR/AP switch. They open in a new tab with the company and "Both" (invoices and POs) filled in.
- **Where the reports live:** they stay the site's own Script Reports and are not copied into Insight. They are adapted from ERPNext's Accounts Payable report (GPL-3.0), and Insight is MIT-licensed; linking keeps the licences separate.
- **When a link shows:** only when the report exists, is enabled and the user's roles allow it (`ageing.linked_reports`). To make these reports available on every site, package them in a separate GPL-licensed companion app.

### Tests
7 new, including the reported question; 612 total. The two v2.99.1 tests that used "employee by designation" for the grouped record-search path now use a question that path still serves.

## v3.0.0 — 2026-10-20 — AI designs dashboards and financial statements

Describe what you need; the AI drafts it from the Analysis Pack, Studio and your chart of accounts; the server checks every detail; you review before anything is saved. Opened from **✨ Design with AI** in Performance → Designer.

### Dashboards
- **Example request:** "a CFO dashboard with margins, cash cycle and top customers".
- **What the AI proposes:** visuals with a type, a data source (any of the 9 analyses or any saved Studio report) and a size.
- **Server checks:** every source must exist and the type must be known; anything else is left out with a note. The visuals are packed into the 12-column grid (KPIs first, then charts, then tables).
- **Review:** the draft opens unsaved in the editor, to adjust and **Save**.
- **AI off:** you get a built-in **CFO starter** (ROE, margin, cash cycle and concentration KPIs, profit bridge, working-capital trend, what moved profit, top customers, journals worth a second look).

### Financial statements
- **Example request:** "a management P&L with gross profit, EBITDA, below-the-line items and allocations at the bottom", or a balance sheet.
- **What the AI receives and proposes:** it sees your company's postable accounts with 12-month activity and your allocation rules. It proposes sections, account rows (with the accounts behind each), formula rows and allocation rows.
- **Server checks:**
  - **Rows:** keys must be unique and well-formed.
  - **Formulas:** must parse and may only refer to rows **above** them, using the same validator as the report engine.
  - **Accounts:** must be this company's accounts (matched by ID or by plain name); unknown accounts are left out with a warning. An account is mapped to one row only.
  - **Allocations:** rules must exist.
  - **Schema:** the whole definition must pass the report schema.
  - **Retry:** a refused draft gets one corrected retry with the reasons.
- **Coverage:** the review lists active accounts the statement leaves out, with their share of activity.
- **Saving:** **Create draft report** re-checks the draft on the server, so a draft altered after review is refused. It is saved as an **inactive** report with its account mapping (marked auto-suggested), to refine in Reports → Rows and then activate. Only report managers can design or save statements.

AI work runs as background jobs (no gateway timeouts). Endpoints: `ai_design.start_design`, `ai_design.save_statement`.

### Tests
10 new; 605 total. They cover:
- the statement checker on good and bad drafts: duplicate and malformed keys, forward references in formulas, unknown rules, row kinds and accounts, double-mapped accounts, coverage;
- the corrected retry;
- saving re-checked, inactive and mapped, with tampering refused and non-managers refused;
- the dashboard source and type checks, the grid flow, the CFO starter with AI off, and an AI-drafted board.

## v2.99.1 — 2026-10-20 — Copilot answers grouped questions from any module

### Fixed: "employee by designation" came back empty
The Copilot picked the right source (a record search on Employee, grouped by designation), but read the answer from the wrong place:
- **The cause:** Studio returns a grouped search under `groups`, not `rows`. The Copilot read only `rows`, so **every grouped question in every module** came back empty: employees by designation or department, items by group, invoices by customer, and so on. The model then made up a reason ("the source file…").
- **The fix:** a new `studio.flat_result` turns a grouped result into one summary row per group (the group value, its **count**, and the subtotal of each numeric column), largest group first. The Copilot and the Designer both use it, and the Designer's grouped Studio visuals had the same flaw.

### Improved
- **Charts:** a grouped answer now gets a bar chart as well as the table.
- **Honest empty answers:** when nothing matches, the Copilot says so plainly (no matching records for the period, or not covered by your permissions) instead of asking the model to explain an empty table.
- **Any subject area:** the explanation prompt no longer assumes finance. It explains HR, sales, operations or finance data in that data's own terms.

### Tests
4 new, reproducing the reported question; 595 total.

## v2.99.0 — 2026-10-20 — Dashboard designer

### Added: Performance → Designer
Build your own dashboards on a 12-column grid.
- **Visuals:** KPI, bar, line, area, pie, waterfall, table and pivot. Each draws from an **Analysis Pack** analysis or a saved **Studio report**, and its type can be changed at any time.
- **Edit mode:** drag a visual by its header to move it, or by its corner to resize it. Overlapping visuals are pushed down, never stacked.
- **Page filters:** company, from/to dates and cost centre, applied to every visual with **Apply**.
  - Analyses take company and period.
  - A Studio report gets company, dates (on its posting/transaction date) and cost centre only where its document has that field. The filters a report defines as "ask on run" are left out.
- **Click-to-filter:** clicking a bar, slice, table row label or pivot row filters every *other* visual that has the same column. A chip shows the active filter and clears it.
- **Pivot:** choose rows, optional columns and the value field, with row, column and grand totals.
- **Save and share:** boards are stored as **Insight Board** records.
  - The owner (or a System Manager) edits and deletes.
  - Roles listed under **Share** can open the board read-only.
  - Each visual runs with the viewer's own permissions, so sharing a board never shares data a viewer could not otherwise see.

Endpoints: `boards.list_boards`, `get_board`, `save_board` (POST), `delete_board` (POST), `sources`, `run_visual`. Saved layouts are cleaned on the server: known visual types and sources only, positions clamped to the grid, at most 30 visuals. Boards are in backups.

### Tests
6 new Python tests and a Node test of the screen logic (`npm run test:board`, also run in every build). 591 total. They cover:
- the sharing rules (owner, shared role, anyone else, People-only);
- layout cleaning;
- page filters reaching analyses, and reaching Studio reports only through fields that exist;
- the grid (clamping, push-down that leaves no overlap, the next free row);
- pivot totals, KPI selection, click-to-filter (never filtering the visual clicked), and chart shaping including the waterfall.

## v2.98.0 — 2026-10-20 — Studio across several documents

### Added: links two levels deep
Studio columns could follow one link (`customer.territory`). They can now follow two: `customer.territory.parent_territory`, or from a line-item source `item_code.item_group.parent_item_group`.
- **Go further:** each linked document's panel has a **Go further** list of *its* links; pick a field there.
- **Checked at every level:** each document type on the path must be readable, the final field must be one the user may see (never a Password field), and each level is fetched in one permission-aware batch. A linked record the user cannot read gives blanks.

### Added: totals from related documents
A new **Totals from related documents** card adds columns totalled from documents that point at each row. For example, a Customer report with *Invoiced* (sum of Sales Invoice grand total, submitted only), *Invoices* (count), *Paid* (from Payment Entry) and *Open orders* (from Sales Order).
- **Measures:** sum, count, average, minimum and maximum, with an optional label and a "submitted only" option.
- **Choices:** any document with a Link to the report's document type that the user can read, including custom fields and line-item tables (e.g. quantity sold per Item, from Sales Invoice Item, with the invoice's permissions applied).
- **Permissions and limits:** totals count only related records the user may read. They are computed in Python, so they work the same on Frappe v15 and v16. Up to 8 related columns per report, and up to 200,000 related rows per column.
- **Saved and grouped:** related columns are saved with the report, restored when it is reopened, and total up like any numeric column when grouping.

Endpoint: `studio.list_related` (the choices). `run_query` accepts `related` and three-part column paths.

### Tests
9 new; 585 total. They cover:
- a Customer report with territory and parent territory two levels deep;
- invoiced amount and invoice count with drafts excluded, and the maximum including drafts;
- unreadable records left blank or not counted;
- invalid paths and specs dropped (a link that does not point back, a non-numeric field, an unknown measure, an unreadable document);
- `run_query` still an endpoint, with its helpers not exposed.

The test site now applies record permissions whatever fields are selected, as Frappe does; all earlier tests still pass under that stricter model.

## v2.97.1 — 2026-10-20 — CFO Briefing and Analysis back under Performance

### Fixed: Briefing, Dashboard and Analysis showed as separate top-level sections
This was a regression in v2.97.0. Older saved menus have three top-level sections (Briefing, Dashboard, Analysis), which are folded into Performance when the menu loads. The fold only runs on a section in the exact old layout, and v2.97.0 added the new Analysis tab to that description. A saved old-layout menu (Analysis = Financial Health + Group) therefore no longer matched, the fold was skipped, and the new tab landed in a fresh Performance section beside the old ones.

The fold now lives in `utils/menuFold.ts`:
- **Exact old layout:** it is described exactly as it shipped.
- **Folds in either state:** a section still in that layout folds whether or not a Performance section already exists, which repairs menus left by v2.97.0.
- **Hand-made sections stay:** sections someone changed by hand (other tabs added) are left as they are.
- **Hidden tabs stay hidden, and a renamed Performance keeps its name.**
- **Standard order:** CFO Briefing, Dashboard, Financial Health, Analysis, Classification, Group.

### Tests
Six Node cases, including the exact menu from the report. They run with `npm run check`, in every build, and from the Python suite. 576 total.

## v2.97.0 — 2026-10-20 — Analysis Pack

### Added: Performance → Analysis
Nine analyses of the GL, P&L and balance sheet:

| Analysis | What it shows |
|---|---|
| **Profit bridge** | A true waterfall from revenue through cost of sales and the largest expense groups to net profit, with gross and net margin |
| **What moved profit** | The accounts that changed profit most against the comparison period, signed by their effect on profit (income up helps, expense up hurts), with totals helped and hurt |
| **Common-size P&L** | Every line as % of revenue, now vs comparison, with the change in percentage points |
| **Common-size balance sheet** | Current and non-current assets and liabilities and equity as % of total assets, with cash, receivables and inventory, vs the year-end comparison |
| **Working-capital cycle** | DSO, DPO, DIO and the cash conversion cycle for each of the last 12 months, on trailing-12-month revenue and cost of sales |
| **Return on equity (DuPont)** | ROE = net margin × asset turnover × equity multiplier, with the component that changed most |
| **Customer concentration** | A Pareto of revenue by customer: how many customers make 80%, the top-1 share, and the HHI with its level |
| **Expense Pareto** | How few accounts make up 80% of costs |
| **Journal entries worth a second look** | Manual journal lines scored by round amounts, postings on the Saudi weekend (Friday/Saturday), the last day of a month, and amounts over 3× the account's usual size. Flags are prompts to review, not findings |

- **Period and comparison:** pick the dates (default: this fiscal year to date), compared with the same dates last year or the period before.
- **Shared figures:** balance and P&L figures come from the same building blocks as Financial Health, so the two agree. Equity is taken as assets − liabilities, so profit not yet closed is included.
- **One dataset shape for every analysis:** headline figures, columns, rows, chart and notes. The coming dashboard designer will bind to this shape.
- **Copilot:** four new tools answer "show the profit bridge", "what moved profit vs last year?", "how is our cash conversion cycle?" and "any suspicious journal entries?" (English and Arabic phrasing).

Endpoints: `analysis_pack.list_analyses`, `analysis_pack.run_analysis` (finance permission and company scope apply).

### Tests
16 new; 574 total. They check the finance itself:
- the bridge adds up to net profit, with correctly floating bars;
- the signs of the effect on profit;
- the day counts behind DSO, DPO and DIO;
- the DuPont identity;
- the Pareto count and HHI;
- each anomaly rule, including Sunday being a working day in KSA;
- the comparison periods;
- the standard shape for all nine analyses;
- People-only users refused;
- Copilot routing to the new tools.

## v2.96.1 — 2026-10-20 — riding out AI provider overload

### Fixed: "The provider is overloaded or down … high demand"
Gemini returned HTTP 503 during a demand spike, and the client gave up after one retry two seconds later. AI calls now run in the background (v2.95.1), so they can wait properly:
- **Patient retries:** a busy, rate-limited or unreachable provider (408, 429, 500, 502, 503, 504, 529, or a network error) is retried up to **three times**, waiting about 3, 8 and 20 seconds, or the provider's own `Retry-After`.
- **Optional fallback model:** new **Fallback model** section in Insight AI Settings. If the main model is still busy after the retries, the fallback is tried once.
  - It can be another model on the same provider (e.g. `gemini-2.5-flash`), or a different provider with its own endpoint and key (e.g. Claude).
  - A wrong key or model name **fails at once and never falls back**, so configuration problems are not hidden.
- **Clear message:** when everything is busy, the message names each model's error and suggests trying again in a few minutes.
- **Try again** button on the Financial Health AI analysis.

Patch: `v2_96.ai_fallback_fields`.

### Tests
6 new; 558 total. They cover:
- growing waits, and honouring Retry-After;
- the "try again" message;
- falling back on the same provider and to Claude with its own key;
- no fallback on a bad key.

## v2.96.0 — 2026-10-18 — any AI provider: Gemini, OpenAI, Claude, Azure, Ollama…

### One AI client for every feature
AI analysis, Studio's AI builder and the Copilot each had their own OpenAI-format request code. They now all use `utils/ai_client.py`. The **AI Provider** setting picks the wire format:

| Provider | Covers |
|---|---|
| OpenAI-compatible | OpenAI, Google Gemini (`…/v1beta/openai/`), Ollama, Groq, Mistral, DeepSeek, OpenRouter, vLLM, LM Studio |
| Anthropic (Claude) | Native Messages API: `x-api-key`, `anthropic-version: 2023-06-01`, `max_tokens`, top-level `system`. The endpoint may be left blank. |
| Azure OpenAI | `/openai/deployments/<deployment>/chat/completions?api-version=…` with an `api-key` header |

- **Plain-language errors:** wrong key, unknown model, quota or rate limit, provider outage, with the provider's own message attached. Gemini's list-wrapped error format is understood.
- **Automatic retry:** a rate-limit or server error is retried once.

New settings: **AI Provider**, **Max Answer Tokens**, **Timeout (seconds)** and **Azure API Version**. Existing setups (your Gemini configuration included) keep working unchanged as *OpenAI-compatible*; patch `v2_96.ai_provider_fields` sets that default.

### Test AI connection
A button on Insight AI Settings (`ai.test_ai_connection`, System Manager) makes one short call. It shows the provider, model and response time, whether the endpoint is **outside your network** (so figures leave your servers), and the reply or the error. The AI status endpoint also reports the provider and that flag.

### Tests
14 new; 545 total. They cover:
- the exact request each provider receives (your Gemini URL with its trailing slash, Claude's headers and required `max_tokens`, Azure's deployment URL);
- response parsing, including multi-part content;
- error translation;
- one retry on rate limits, and no retry on a bad key;
- unreachable endpoints;
- Claude ready without an endpoint;
- the internal/external endpoint check;
- no feature keeping its own request code.

## v2.95.1 — 2026-10-18 — AI no longer times out at the gateway (504)

### Fixed: "API health.health_ai_analysis failed: 504 — Gateway Timeout"
The AI analysis waited up to 120 seconds for the model inside one web request. Frappe Cloud's gateway ends web requests before that, so a slow model, a long prompt or a cold start returned 504. The Copilot (up to two model calls) had the same exposure. Raising timeouts cannot fix it, because the gateway limit is not the app's to change.

AI work now runs as a **background job** (`utils/ai_jobs.py`):
- **Instant reply:** the screen gets a job id at once and polls `ai.ai_job_status`, showing elapsed seconds and giving up after 15 minutes. No web request waits on the model.
- **Same permissions:** the job runs on the long queue as the user who started it, so the same permission checks apply. Access is also checked before queuing, so a user without rights is refused immediately.
- **Private results:** only that user can read the job's result. Only listed functions (the health analysis and Copilot `ask`) can be queued.
- **Fallback:** if background workers are unavailable, the work runs inline instead of failing.

New endpoints: `health.start_health_ai_analysis`, `copilot.start_ask` (both POST) and `ai.ai_job_status`. The earlier synchronous endpoints still work.

### Fixed: gateway error pages shown as raw CSS
The error message stripped HTML tags but kept the text of `<style>` blocks, which is the CSS in the report. Style and script contents are now dropped, and 502, 503 and 504 are explained in plain words.

### Tests
10 new; 531 total. They cover:
- the inline fallback, and the queued path executed by a worker as the owner, with the original user restored;
- errors reported, not raised;
- other users refused the result;
- only listed functions queueable;
- People-only users and users without source access refused before anything is queued;
- both screens using the job path.

## v2.95.0 — 2026-10-18 — Copilot designs reports from any ERPNext document type and from outside databases

### ERPNext: every document type, including custom apps
Record searches were limited to 16 common document types. They now cover **every document type the user can read**, including custom apps such as AlphaX and Neotec doctypes. Frappe's own system modules are excluded.
- The model sees a shortlist ranked by relevance to the question (`copilot_core.rank_doctypes`).
- Its choice is validated against what the user can actually read.
- Results still go through Studio's permission-checked query and can be kept with **Save as report**.

### Outside databases: MariaDB/MySQL, PostgreSQL, SQL Server
- **Insight Data Source** (System Manager) holds a connection:
  - host, database and user, with the password in Frappe's encrypted store;
  - TLS;
  - **Allowed Tables** and **Allowed Roles**;
  - a row limit and a timeout.

  **Test connection & read tables** reads and caches the table structure.
- **Copilot:** pick the source in the new **Data** selector and ask. The model writes one SELECT from the allowed tables' structure, and Insight checks and runs it.
  - The answer comes with a table and/or chart, a written explanation, and the **query used**.
  - **Save as report** creates an *Insight Source Report*. Saved reports appear as one-click chips and are re-checked on every run.
- **Drivers:** MariaDB/MySQL and PostgreSQL use drivers that ship with Frappe. SQL Server loads `pymssql` only if it is installed, with a clear message otherwise, so it cannot break a build.

**Safety — three layers**
1. **The database account:** use a SELECT-only user. The README has the exact commands for each database.
2. **The session:** read-only transaction mode and a statement timeout.
3. **`utils/sql_guard.py`** checks every statement:
   - exactly one SELECT/WITH and no comments;
   - nothing that can act from inside a SELECT: data-changing CTEs, `SELECT … INTO`, `FOR UPDATE`, sleep, file and remote-execution functions (including PostgreSQL's `query_to_xml`, which runs SQL given as text);
   - only allowlisted tables, with comma joins refused because they would let a table escape the check (found while testing the guard);
   - an outer row cap that the query cannot override.

   A refused query gets one corrected retry; a second refusal stops with the reason.

Only the table structure and up to 60 result rows reach the AI model, which stays on your infrastructure with a self-hosted model. Both new doctypes are in backups; the password is not.

### Tests
21 new; 521 total. Outside-database queries run for real against SQLite standing in for the source, covering:
- aggregates and joins;
- the row cap overriding the query's own LIMIT;
- refused queries never reaching the database;
- the retry, and saved reports re-checked after tampering;
- role-based access to sources;
- custom ERPNext doctypes accepted only when readable.

## v2.94.0 — 2026-10-18 — Insight Copilot

### Added: ask anything, on any screen
A ✨ **Ask Insight** button (or Ctrl/⌘+K) opens the Copilot on every screen. Ask in plain English or Arabic and get:
- a written answer;
- the figures as a **table** or a **chart** (bar, line or pie, with a Chart/Table switch);
- **CSV export**;
- three **follow-up suggestions** you can click.

Record searches ("unpaid sales invoices over 50,000") can be kept with **Save as report**, which creates a Studio report. A period picker covers this year, last year, this quarter and the last 30 days.

**How it answers — and why the numbers can be trusted**
1. **Plan.** Common questions go through a built-in planner, instantly and with no AI needed (top customers or suppliers, who owes us, ageing, expenses by cost centre, project, department or branch, monthly trend, biggest expenses, cash position, key figures). Anything else goes to the model configured in Insight AI Settings, which may only **pick one tool and fill its options**.
2. **Validate.** `copilot_core.validate_plan` refuses unknown tools, unknown or out-of-range options, bad dates and periods over five years. A plan that fails never touches the database.
3. **Compute.** Eight read-only tools compute the figures here, with the asking user's permissions:
   - the finance gate and company scope apply;
   - cost-centre, project, department and branch rows the user cannot read are left out;
   - record searches use Studio's permission-checked query, readable fields only.
4. **Explain.** The model explains the computed figures and suggests follow-ups, using only numbers present in the data. If AI is off or the model fails, a factual summary is written from the data instead.

The model never writes SQL and never produces a figure. Questions are limited to 30 per user per minute, and People-only (HR) users don't see the Copilot.

Endpoints: `copilot.ask` (POST), `copilot.examples`, `copilot.save_as_report` (POST).

### Fixed: AI analysis showed raw Markdown
Financial Health's AI analysis printed `###`, `**bold**` and `---` literally. A new Markdown renderer (`components/Markdown.tsx`) formats headings, bold, italics, lists, rules and inline code. It builds the elements directly and never inserts HTML, so text from a model cannot inject markup. The Copilot uses the same renderer.

### Tests
16 new; 500 total. They cover:
- the validator, including hostile plans (SQL in an option, unknown tools, foreign doctypes such as User) that never reach the database;
- the built-in planner in English and Arabic;
- charts and summaries computed from the data only;
- answers with and without AI, and the fallback when the model fails;
- People-only users refused;
- cost centres hidden from users who cannot read them.

The tests caught two bugs before release: a planner pattern that missed "top 10 customers", and a parameter name that hid the translation function inside the tools.

## v2.93.0 — 2026-10-15 — runs on Frappe v16 as well as v15

Frappe Cloud refused the app on a v16 bench ("Version 16 is not supported by branch main") because `pyproject.toml` declared `frappe >=15,<16`. Only widening that number would have let the app install and then fail at runtime, so the code was first checked against every item in Frappe's "Migrating to version 16" page and its query-builder migration guide. One branch now serves both versions; sites on v15 are unaffected.

### Changed for v16 — every change also behaves identically on v15
- **Query-builder syntax.** v16 sends `get_all`/`get_list` through the query builder, which rejects SQL inside field strings.
  - Aggregates: the VAT ledger reconciliation (`sum(credit)`) now aggregates in SQL; the Recover summary (`count/min/max`) now counts in Python. Both would have failed on v16.
  - Aliases: seven `field as alias` and backticked fields (party pickers, equity lists, VAT voucher search, pack designer, Studio value suggestions) now select plain fields and copy them to the alias name with `compat.with_aliases`. Studio uses `distinct=True`.
- **Desk route `/app` → `/desk`.** `utils/compat.py` reads the running Frappe version.
  - Backend links (GL drill to ERPNext's General Ledger, seeded Quick Links) use `desk_url`.
  - Quick Links stored in the database as `/app/...` are translated on read, so links saved before an upgrade keep working.
  - The screen gets the prefix with the access profile at startup; all 13 frontend desk links and "Back to ERP" use it.
- **Implicit sort changed** from `modified` to `creation`. Twelve reads that take "the first row" — default company, company address, fiscal year by date, account match in the map importer, and others — now state `order_by="modified desc"` explicitly, so both versions pick the same row.
- **`has_permission` hooks** must return `True` explicitly on v16. The report-definition hook now always returns a real `bool`.
- **Checked, no change needed:** the `doc_events` hooks don't commit (forbidden on v16); there are no `set_value` calls on Singles with a `None` name, no class overrides, no `flags.in_test`, no bleach, no removed modules (Blog, Newsletter, Energy Points, Transaction Log), and no view-specific translation hooks.
- **`pyproject.toml`:** `frappe = ">=15.0.0,<17.0.0"`. v17 stays excluded until it has been reviewed the same way.

### Python 3.14
v16 requires Python 3.14. All 192 files compile under CPython 3.14.4 with warnings treated as errors, and the full suite passes on 3.14 as well as 3.12.

### Tests
12 new (`test_v2_93_frappe16.py`); 484 total. They cover:
- no SQL in query field strings and no function keys in filters;
- an explicit order on every first-row read;
- no hard-coded `/app` links in Python or the frontend;
- the version helpers;
- the declared support range;
- boolean `has_permission` returns and non-committing document hooks;
- a warning-free compile.

Each was checked to fail when the old code is put back.

### Still to verify on a real v16 bench
The run-time behaviour was tested against a simulated Frappe, not a live v16 site. After deploying, check the following:
- Desk links open on `/desk`.
- These pages load: the VAT ledger check, Backup → Recover, party pickers, Studio value suggestions and Account map.
- The Insight icon appears on v16's new desktop screen.

## v2.92.0 — 2026-10-15 — report.py split, continued (no behaviour change)

`api/report.py` goes from 8,971 to about 6,690 lines. Six areas moved out unchanged, plus the helpers they share:

- **`report_shared.py`** — permission gates, report resolution and accounting-dimension discovery (15 helpers). `report.py` imports them back, and the module never imports `report.py` (tested), so the split cannot form an import cycle. `utils/balance_execution.py` now imports its dimension helper from here directly.
- **`saved_dashboards.py`** — saved dashboards.
- **`liquidity.py`** — liquidity, projection and sensitivity.
- **`analytics.py`** — ratios, rolling-12, fragility radar and multi-year trend.
- **`variance_notes.py`** — variance commentary.
- **`group_view.py`** — multi-company group view.
- **`equity.py`** — changes in equity.

Each was a leaf, called by nothing else in `report.py`, and needed only the shared helpers. That was checked mechanically before moving.

### Guarantees, each a test
- **Same addresses, same methods:** all 97 endpoints `report.py` exposed in v2.90.0 still resolve at `api.report.<name>` with the same whitelist decorator.
- **Same function, any load order:** each new module imports cleanly on its own, before or after `report.py`, and `report.<name>` is the same function object as `<module>.<name>`.
- **Regression check widened:** the older `_default_company` regression check now covers the new modules too.
- **Allowlist updated:** the list of read endpoints allowed to refresh a cache was updated for `get_fragility_radar`'s new module.

A section banner left behind by the v2.91.0 move was removed. `docs/architecture.md` has the module map and the rule for moving further areas.

3 new tests; 472 total.

## v2.91.0 — 2026-10-15 — maintenance release (no behaviour change except one bug fix)

The follow-up the 2.89.6 health check asked to keep separate from the security fixes.

### Fixed: custom accounting-dimension labels in the P&L drill-down
Two places in `api/report.py` imported `list_accounting_dimensions` from `utils.dimensions`, a module that has never existed. The error was caught silently, so dimension headings in the P&L hierarchy always fell back to a title-cased field name (e.g. "Business Division" from `business_division`) instead of the label set in ERPNext. They now import from `utils.balance_execution`. A new test checks that every in-app `from … import` resolves, so a dangling import cannot hide behind a `try/except` again.

### Smaller main bundle: 2.02 MB → 1.10 MB (623 KB → 323 KB gzipped)
- **Loaded on demand:** SheetJS (430 KB) and jsPDF/autotable (390 KB) now load when an export is clicked, instead of with the app for every user. Budget import loads SheetJS when a file is chosen.
- **Unchanged behaviour:** the PDF and account-map exports behave the same; a failed library load shows a message.
- **Vite warnings cleared:** both "dynamic import will not move module" warnings are gone.

### Lint: 83 warnings → 0, and the build now allows none
- **Mechanical fixes:** stale disable comments removed; expression-statements rewritten as `if` (set toggles, `x && f()`); needless regex escapes removed; unused imports removed.
- **Dead code removed:** dead functions (`applySiteNumFormat`, `exportBsCsv`, `exportTbCsv`, `escapeHtmlTb`) and unused locals removed. Unused props are prefixed `_`.
- **Hook dependencies:** all 30 were reviewed by hand, none changed. Each was deliberate (an effect that reads a value once to choose a default, or a function recreated every render) and is now marked `eslint-disable-next-line … -- deliberate: <reason>`. None reads a value that could be stale in a way that changes figures.
- **Gate:** `npm run lint` and `npm run build` run ESLint with `--max-warnings=0`.

### Python: behaviour-relevant Ruff findings → 0
- **Closures and dead variables:** a closure over loop variables in Studio time-intelligence is now explicitly bound (it was safe, now it is obviously safe). Seven dead variables are gone, including a stray chained assignment in the liquidity projection.
- **Loop and length checks:** loop variables shadowing `_()` or unused are renamed. The two `zip()` calls declare `strict=True`.
- **Unused imports:** 15 removed, after a check that no module imports those names from where they were.
- **Remaining:** 298 Ruff findings, all style (semicolon-joined lines, import order, deliberate Unicode punctuation in comments). A test now holds app code at zero for the behaviour rules (B023, F841, F402, B007, B905, F401, F811, F821, F823).

### `api/report.py` split begins
- **Moved unchanged:** Company brand → `api/brand.py`, Backup Export/Import → `api/config_backup.py`.
- **Addresses unchanged:** `report.py` re-exports every moved name, so every `neotec_insight.neotec_insight.api.report.<name>` address the screen, desk scripts and saved links use still works.
- **Guarded:** a new test pins all 97 endpoints `report.py` exposed in v2.90.0 and checks each still resolves with the same whitelist decorator (same HTTP methods).
- **Next:** the "Saved Dashboards" section turned out to span 56 functions across unrelated areas (equity, group consolidation, sensitivity). It needs untangling before it can move, so it is the next step, not part of this release.

### Tests
3 new (import resolution, Ruff behaviour rules, endpoint preservation); 469 total. The "every screen call has an endpoint" test now follows re-exports, as Frappe does.

## v2.90.0 — 2026-10-15 — security and correctness release

All thirteen findings of the 2.89.6 health check were confirmed and are fixed; details and test references are in `docs/HEALTH_CHECK_RESPONSE_v2.90.0.md`.

- **Access (HC-01–04)**
  - One access policy (`utils/access.py`) is enforced on every Insight API call: company, report and dimension scope against User Permissions.
  - People data needs HR or payroll access, not ledger access.
  - Uploaded files are read only with File permission, within type, size and location limits.
  - Report Studio offers, filters and joins only readable fields (never Password fields), and fetches linked records through permission checks.
- **Correctness (HC-05–07, HC-12)**
  - `IF` evaluates only the chosen branch, and formula arity is validated.
  - Failed formula cells are listed on the Run screen instead of passing for 0.
  - Fiscal-year and account caches are per site and invalidated across workers.
  - CFO briefing: AR/AP as at the chosen date from the Payment Ledger; like-for-like revenue windows; cash-based runway over full months; no row caps.
  - Statement import reports submitted, draft, failed and skipped lines separately, and retries earlier drafts.
- **Release gates and dependencies (HC-08–09)**
  - 11 TypeScript errors fixed. The type check fails on any compiler error, and ESLint runs in every build.
  - frappe-react-sdk removed; jsPDF 4.2.1, jspdf-autotable 5.0.8 and Vite 6.4.3. Audit entries go from 19 to 1 (xlsx; its usage is bounded).
- **Hardening (HC-10, HC-11, HC-13)**
  - The PDF converter can load only inline images and this site's own resources.
  - 62 endpoints that change data accept POST only.
  - Snapshots before risky changes no longer affect the caller's transaction, are required for destructive operations, and incomplete ones are marked.
  - Restores report dangling links and flag a different app version.
  - Scheduled reports run as the person who last saved them, with a recipient policy.
- **Other**
  - ERPNext is declared in `required_apps`.
  - The README now has a requirements table, the access model and the backup limits.
  - Patch: `v2_90.security_fields`.
- **Behaviour changes:** see the "Behaviour changes" section of the response document. Users limited to several companies must now choose a company; People access moves from ledger access to HR or payroll access; schedules run with their saver's permissions.
- **Tests:** 51 new; 466 total.

## v2.89.6 — 2026-10-13

### Fixed: an Account Map import could wipe a report's mappings with no trace

`map_importer.apply_map_to_report` (replace mode, the default) raw-deleted every Account Flag Mapping of the report, committed, and only then inserted the sheet's rows. A sheet whose codes or names matched no account left the report with no mappings: every row showed *Unmapped* and 0. A raw delete also writes nothing to the Deleted Document log, so the lost mappings could not be recovered from it.

Replace is now applied safely:
- The sheet is applied as an upsert first.
- Only then are the report's mappings the sheet did not mention removed, after a snapshot and through `delete_doc`, so they are logged and restorable.
- If the sheet matched no account, nothing is removed and a warning says so.

### Added: recover a report's account mappings

- **Backup → Recover → Account mappings of this report** shows how many accounts are mapped now, and every place the mappings can be brought back from: the Deleted Document log, and each snapshot that holds them, with its count and date.
- **Restore** adds the missing mappings. Accounts already mapped are left as they are, and nothing is deleted.
- **Snapshot indexes** now carry mappings per report.
- **Endpoints:** `recovery.mapping_sources`, `recovery.restore_mappings`.

### Added: the Run screen says when a report has lost its account map

When no source row of a report has any account bound, the Run screen shows one warning at the top: "This report has no account mappings, so every row is 0." A **Recover mappings** button opens Backup → Recover directly. Previously this looked like a report with no activity.

6 new tests; 415 total.

## v2.89.5 — 2026-10-13

### Found: why the report rows, the pool and the allocation all went together

On the affected site, `consolidated-p-and-l` is now, row for row, the stock preset the app ships: it ends at *Net income = ebitda - total_below*. The rows the site had added are gone: *Total Expenses* (`fml_5aew2`, the GMO pool row), *Net Operating Income (Before Allocation)*, *GMO Allocation* (`alc_zorb3`), *Sales & Marketing Allocation* (`alc_xttqu`), and the allocation terms in Net income. A report linked from allocation rules, account mappings and budgets cannot be deleted normally, so it was force-deleted. The likeliest path is the backup Replace-import in v2.88.x:

1. It deleted the report first and re-inserted it from the file, and kept going when an insert failed. That gap was closed in v2.89.0.
2. The next migrate's preset sync found the slug free and re-created the stock preset under the same name.

Without the pool row the allocation had nothing to spread.

### Added: Backup → Recover

- **Report versions.** Every earlier version of a report is collected from three places: its version history (every saved change keeps the previous definition), deleted copies in the Deleted Document log, and automatic snapshots.
  - Each version shows its row count, allocation rows, which pool rows it holds or lacks, and its last formula.
  - The version that still holds the rows the allocation rules read their pool from is listed first (★).
  - One click puts it back over the current report, after a snapshot of the current one.
- **Deleted records.** Every deleted, not-yet-restored record of every Insight doctype (allocation entries, account mappings, rules, budgets …) is listed by type with counts. Selected records can be restored. A record whose name is in use again is skipped, or written over if you choose.
- **Diagnose:** when the pool row is missing and an earlier version of the report still has it, Diagnose now offers **Restore this version** before suggesting another row.
- **Endpoints:** `recovery.report_versions`, `recovery.restore_report_version`, `recovery.deleted_summary`, `recovery.deleted_list`, `recovery.restore_deleted` (System Manager only).

### Fixed: the stock preset no longer re-creates itself over a deleted report

A preset is installed once. If the site had the report and it was deleted, after_migrate now leaves it missing and writes an Error Log entry pointing to Backup → Recover. It no longer puts the shipped original in its place without a trace.

10 new tests replay the loss end to end: custom report, forced delete, stock preset re-seeded, then version found, restored and the pool readable again. 409 total.

## v2.89.4 — 2026-10-13

### Fixed: Paste figures looked filled in but was empty

The grey example in the text box (`Audit & GRC,8,8…` / `GMO,16,16…`) looked like real figures, so it was taken for pasted data. The box was in fact empty, which kept Check and Import disabled. Import was also disabled until a separate Check had run, and the screen never said so.

- **Example:** it now begins "Example — type or paste over this", uses neutral cost centres, and the window says when the box is empty.
- **One step:** **Import** checks first, then imports only if every line matched a cost centre. Otherwise it lists the unmatched names and writes nothing.

### Fixed: the Diagnose window drew transparent over the page

It used class names that were not in the stylesheet. It now uses the same window style as Paste figures. A new test checks that every class used by the allocation and backup windows exists in the CSS.

### Improved: picking the pool row

Each row in the pool-row picker now shows its January and year-to-date figures, with rows that have figures listed first, so the right row can be recognised by its numbers. The same applies on the Report warning and in Diagnose.

2 new tests; 400 total.

## v2.89.3 — 2026-10-13

### Fixed: figures shown on Data entry but missing from the Report

The Report counted only allocation entries stamped with the company picked at the top of the screen; the Data entry grid counted all of the rule's entries. Any entry carrying a different company — restored, pasted or captured under another selection — appeared on the grid and was silently left out of the allocation. An entry belongs to its rule, and the rule to one company, so the Report now reads by rule only (`utils/allocation.load_entries`).

### Added: Diagnose — where did the allocation go?

A **Diagnose** button beside Run, also on the "no entries" warning, checks every link the Report depends on and offers a fix where one is broken:

| Check | Fix offered |
|---|---|
| Rule exists and is active; screen company vs the rule's company | — |
| Figures stored for the year: count, cost centres, head-count total, amount total | Paste figures |
| Figures stored under an impossible year (e.g. 202 — saved while the Year box was half typed in v2.88.x) | Move to this year |
| Figures stored in another year while this year is empty | Move to this year |
| Figures carrying another company | Counted anyway (explained) |
| Figures on excluded cost centres | Listed (ignored by design) |
| The pool: found and how much, or why not | Pick the row |
| The computed result: amount charged to cost centres, and months with a pool but no head count | — |
| Snapshots holding this year's figures; deleted entries that can be restored | Find my data |

- **Move between years:** new endpoint `allocation.move_entries_year`. It takes a snapshot first, keeps target months already filled unless told otherwise, and never touches frozen months.
- **Endpoint:** `allocation.diagnose`.

7 new tests; 398 total.

## v2.89.2 — 2026-10-13

### Fixed: the Allocation grid lost its cost centres along with the figures

The grid built its rows only from stored figures, so when GMO Allocations' entries were gone, all seven cost centres (Audit & GRC … Main) went with them. There was nothing left to type into.

- **The rule remembers its layout:** which cost centres it has and which table each is on (head count or amount). The layout is stored on the rule in a new hidden field, `layout_json`, which is also in every backup.
- **Seeded automatically:** the first time a grid opens, the layout is built from every entry the rule has ever had, in any year.
- **Kept up to date:** Save, Paste figures, Capture from HR and snapshot restore all update it. Removing a row with × takes it off.
- **Rows survive missing figures:** they show with blank cells in a new year or after a loss. Excluded cost centres stay hidden.
- **The "no entries stored" warning now depends on stored figures,** not on visible rows. It also tells you the rows are there to fill.

### Fixed: an empty pool now says why

Pool 0 in every month ("no pool") looked the same whatever the cause. The screen now names the cause:

| Cause | What the screen shows |
|---|---|
| The pool report could not be run | The error (also logged) |
| The row key is no longer in the report — usually because the report was rebuilt or re-imported, which gives rows new keys | A searchable list of the report's rows and **Use this row**; the choice is stored with its label |
| The row was found but is zero for that cost centre and year | That |
| The report or the row setting is missing | That |

The rule also stores the chosen row's label (new field `pool_row_label`). If a later rebuild changes the key again, the pool is found by label and the key is updated on its own.

`_pool_from_report_row` keeps its signature for the P&L engine. The new `_pool_with_status` returns the reason as well. New endpoint: `allocation.set_pool_row`.

Patch `v2_89.allocation_rule_layout_fields` adds the two fields. 14 new tests, including pasting the original IRSAA head counts and the Main amounts by cost-centre name; 391 total.

## v2.89.1 — 2026-10-13

### Fixed: snapshot and recovery reads were heavy enough to tie up database connections

Reported as `OperationalError (1040, 'Too many connections')` while opening a Deleted Document. 1040 is the database server's connection limit, so the request that fails is whichever one arrives when the server is full. Two things this app added made it likelier:

- **The backup export read records one at a time:** one query per record plus one per child table. Harmless for an occasional manual export, but from v2.89.0 the export also runs automatically (daily, before every restore, before bulk allocation changes). On a site with tens of thousands of budget cells or flag mappings, one snapshot kept a connection busy for minutes while other requests queued behind it. It now reads each doctype in bulk: one query for the records and one per child table, whatever the record count. A test pins it at under 15 queries for 328 records.
- **"Find my data" (allocation recovery)** read up to 5,000 full Deleted Document records on every open and every "Check again". It now reads only those that mention the rule.
- **The daily snapshot runs on the long-job queue** (`daily_long`), so it never competes with the short jobs that keep the site responsive.

Bundles are unchanged in format; v2.89.0 bundles and snapshots restore as before. 1 new test; 377 total.

## v2.89.0 — 2026-10-13

### Fixed for good: allocation figures can no longer disappear without a way back

GMO Allocations lost its head-count and amount entries. The exact event could not be reconstructed from the code, but the review found every path that could remove or hide them without a trace. All are closed, and an automatic safety net now sits underneath.

**Figures that looked lost but were not.** The Year box reloaded on every keystroke, so typing 2026 also requested years 2, 20 and 202. Whichever reply arrived last won: an empty year-202 grid could land on the 2026 screen and raise the "no entries" warning while the figures were still in the database. The box now commits only a complete four-digit year, and every grid and report load carries a sequence number so a late reply is discarded. Rule and company switches get the same protection.

**Save can no longer erase figures unnoticed** (`utils/allocation_guard.py`, `allocation.save_grid`):
- Refused if the rule-year changed since the grid was loaded (`get_grid` returns `entry_count`, the screen sends it back). An empty or out-of-date grid cannot be saved over real figures.
- Frozen months are never changed or deleted by a Save. They show greyed and read-only, and are reported if touched.
- More than one row's worth of deletions caused by blank cells needs an explicit confirmation.
- Typing over a captured head count sets *Manually Overridden*, so the next capture keeps it. Typing the captured value back clears it.
- Unchanged rows are not rewritten.
- A snapshot of the rule's entries is taken before anything is deleted or overridden.
- `Insight Allocation Entry` now keeps full version history (`track_changes`).

**Capture from HR leaves Amount rows alone.** A cost centre on the Amount table (e.g. Main at 45,000) is no longer given a head count by a capture. It shows as "amount table — not captured".

### Added: automatic snapshots (`Insight Backup Snapshot`)

A compressed copy of everything Insight holds is kept on the site and restorable in one click from **Backup → Snapshots**.

- **When they are taken:**
  - daily, skipped when nothing changed;
  - before every `bench migrate`;
  - before every restore;
  - before bulk allocation changes (save with deletions or overrides, capture, paste-overwrite).
- **Retention:** 30 daily, 20 pre-migrate, 20 pre-restore, 60 pre-change and 50 manual snapshots are kept. Pinned snapshots are never removed.
- **Loss alert:** every full snapshot compares record counts with the previous one. A table that empties, or loses half its rows, puts ⚠ on the snapshot and writes an Error Log. After every migrate the counts are checked against the pre-migrate snapshot.
- **First upgrade:** the table does not exist yet during the first migrate onto 2.89.0, so that snapshot is written as a private file and adopted into the table by `after_migrate`.
- **Recovery from the Allocation tab:** "Find my data" now lists the snapshots holding the rule's entries. You can check what a restore would add, then restore. Missing entries are added, existing ones are kept and frozen ones are never touched. If the rule itself is gone it is restored too (`allocation.snapshot_candidates`, `allocation.restore_from_snapshot`).
- **Endpoints** (`api/backup.py`, all System Manager only): list, take, download, compare with now, restore (merge/replace), pin, delete.

### Changed: the backup covers everything, including features not yet written

- **Discovered, not listed.** The export is built from the installed doctypes of the module. The registry now only labels and orders areas. Any doctype a future release adds goes in under "Other (added automatically)" the day it ships.
- **Data is part of the backup.** VAT Adjustments, Payment Orders, Bank Slips and Cash Flow classifications (Overrides) were previously excluded; they are now included as data areas. Only the snapshot store itself is excluded, since nesting snapshots would double every backup.
- **Restore order is derived from Link/Table fields,** including links held in child tables, so a record is never restored before what it points to.
- **Restore is all-or-nothing.** Any failing record rolls the whole restore back and the screen says so; `allow_partial=1` keeps what succeeded. A snapshot is taken before every restore.
- **Replace keeps record history.** It updates matching records in place and deletes only records of the bundle's own doctypes that the bundle does not hold, so attachments, comments and version history survive. Doctypes the bundle does not carry are never touched.
- **Older bundles still restore.** Doctypes in a bundle that this site lacks are skipped and listed, not fatal.
- **Backup screen:**
  - three tabs: Export / Import, Snapshots, Coverage;
  - Merge (now the default) or Replace on import;
  - a "Setup only (no data)" shortcut for sandbox exports;
  - the Coverage tab lists every doctype backed up and the reason for each exclusion.

### Health check (full report: `docs/HEALTH_CHECK_v2.89.0.md`)

- Seven Cash Flow Forecast doctype folders had no `__init__.py`. They imported only as implicit namespace packages, which a non-editable install can drop. Added.
- No compile errors, no undefined names, every doctype JSON valid with matching controller, every child table reference valid, every hook path resolvable. All frontend API calls resolve to a whitelisted backend method; this check is now a test. Typecheck clean against baseline; build reproducible.

### Tests

64 new; 376 total, all green.
- `test_v2_89_data_safety.py`: backup plan covers every doctype, link order, snapshot helpers, save planner, endpoint cross-check.
- `test_v2_89_end_to_end.py`: export, merge, replace, rollback, snapshots, migrate hooks, guarded save and snapshot recovery, run end to end against an in-memory site (`tests/_fakefrappe.py`) with real commit/rollback.

### Upgrade

Push to GitHub; Frappe Cloud migrates. The patch `v2_89.install_snapshot_store` creates the snapshot store. A first snapshot is taken on that migrate.

## v2.88.14 — 2026-10-13

- The paste importer can write the **Amount** table as well as Head count (a radio in the dialog; `import_head_counts(..., basis="amount")`), so fixed amounts such as Main at 45,000 a month can be restored. The button is now "Paste figures".

## v2.88.13 — 2026-10-13

### Added: paste head counts into an allocation rule

The head-count entries for GMO Allocations were gone from the database (nothing under another rule name, nothing in the Deleted Document log), so they have to be re-entered.

- New "Paste head counts" button on Allocation > Data entry, and next to "Find my data" on the missing-entries warning (`allocation.import_head_counts`). One cost centre per line: name, then Jan..Dec, comma or tab separated, so a copy from Excel works.
- Cost centres are matched by name, ignoring case and spacing around hyphens, against the display name, the full name and the name without its company suffix. Unmatched or ambiguous names are listed and skipped.
- Blank months are skipped (so they can be filled by Capture from HR); frozen entries are never touched; existing values are only replaced when ticked; "Check" shows the result before anything is written.
- 10 new tests; 312 total.

## v2.88.12 — 2026-10-13

### Added: find and recover head-count entries when a rule's grid is empty

After a rule was restored, "GMO Allocations" came back with its pool and credit but an empty head-count table, so the report allocated nothing, with no hint why.

- The Allocation tab shows a warning when the selected rule has no entries for the year, with a "Find my data" popup (`allocation.entries_diagnostic`).
- It looks for entries left pointing at a rule name that no longer exists and offers "Move to this rule" (`allocation.reattach_entries`, System Manager; skips duplicates).
- It looks for deleted entries in the Deleted Document log, shows who deleted them and when, and offers "Restore" (`allocation.restore_deleted_entries`, System Manager).
- If neither exists it says so and lists the ways back: site backup, a v2.88.11+ configuration bundle, or Capture from HR.
- 4 new tests; 302 total.

## v2.88.11 — 2026-10-13

### Fixed: allocation head-count values were not in the configuration backup

The backup carried Insight Allocation Rule (with its department map and excluded cost centres) but `Insight Allocation Entry` was on the exclusion list, so the head counts (manual and captured, frozen flags, evidence) were left out. Restoring after a loss, or a replace-import, brought back an empty allocation.

- `Insight Allocation Entry` is now registered, after the rule, and shares one backup checkbox with it: "Allocation rules & driver values".
- Merge-import matches entries by rule + cost centre + month, not by name (entry names are random hashes), so merging a backup into a site that already has the same figures updates them instead of failing on the duplicate check.
- 7 new tests; 298 total. Still excluded, with reasons: Cash Flow Override, Bank Slip, Payment Order, VAT Adjustment.

## v2.88.10 — 2026-10-13

### Added: a popup that explains why the Allocation rule picker is empty

"No rules defined" was the only message whether nothing existed, the rule had been deleted, it belonged to another company, it was inactive, or the read had failed. The Allocation tab now opens an alert explaining which it is (`allocation.rules_diagnostic` now returns a `reason`):

- **Deleted**: lists the rule, who deleted it and when from the Deleted Document log, with a link to restore it.
- **Rule missing, data kept**: head-count entries with no rule; shows the exact title to create so they reattach.
- **Other company / inactive**: lists the rules that exist and why they are hidden.
- **Read error**: shows the server error and what it usually means.
- **None exist**: says so, and that this may be a different site from where the rules were set up.
- A "Why is this empty?" button reopens it; "Check again" re-runs the check.
- 8 new tests; 291 total.

## v2.88.9 — 2026-10-12

### Fixed: a replace-import could wipe configuration the bundle did not contain

`import_configuration(mode="replace")` cleared every doctype in the backup registry, then restored only what the bundle held. A bundle made before an area existed (Allocation Rules joined the registry in 2.87.3) therefore deleted that area's records and put nothing back. It now clears only the doctypes present in the bundle.

- 3 new tests; 283 total.
- If rules were lost this way: Desk > Deleted Document > filter DocType = Insight Allocation Rule > Restore.

## v2.88.8 — 2026-10-12

### Fixed: Allocation showed "No rules defined" when the company list failed to load

The Allocation page requested rules only after a company was selected. `report.list_companies` returns an empty list on any database error (it logs and swallows it), so a transient failure left the Company dropdown blank, no rules were ever requested, and the page said "No rules defined" with no error.

- The company list is retried twice before giving up, and a failure now shows "Could not load the company list."
- With no company selected the page now requests every active rule and takes the company from the first one, so the rule picker no longer depends on the company call succeeding.
- The empty-state diagnosis also works without a company.

## v2.88.7 — 2026-10-12

### Fixed: doctype changes in 2.88.x were not applied on migrate

Frappe re-syncs a doctype only when its JSON `modified` is newer than the database copy. 2.88.1 (VAT Adjustment: Reclassify, target_box) and 2.88.5 (Allocation Rule: Excluded Cost Centres) changed the JSON without bumping it, so a site could keep the old definition: the Reclassify option and Target Box field missing, and the exclusion list not saved.

- `modified` bumped on Insight Allocation Rule and Insight VAT Adjustment.
- New patch `patches.v2_88.reload_changed_doctypes` force-reloads the four affected doctypes, so it no longer depends on timestamps.
- Allocation grid and exclusion no longer assume the field exists, and say "Run Migrate Database" if it does not.

## v2.88.6 — 2026-10-12

- Allocation tab: when the rule picker is empty it now says why (`allocation.rules_diagnostic`): every rule on the site with its company and Active flag, or the read error, or a note that the Excluded Cost Centres table is missing and Migrate Database must be run. Previously "No rules defined" gave no clue whether nothing existed, the filter hid it, or a read failed.

## v2.88.5 — 2026-10-12

### Fixed: frozen zero rows never got captured; Added: exclude cost centres from an allocation

- **Red "drift" rows (Aug 2026 showed Stored 0 vs Counted 5-7 and were skipped).** Those rows had been frozen while holding 0 and were never captured. A frozen, never-captured, zero, hand-entered row is now treated as a placeholder, so capture writes it (action "update"). Frozen rows that hold a real figure still report drift and are left alone.
- New "Also re-open and overwrite N drifted (frozen) rows" option in the capture dialog (`capture_commit(..., refresh_drift=1)`) for the deliberate case. Rewritten rows are re-opened unless "Freeze these months" is ticked.
- Month chips show ◐ for a partly frozen month, and the "captured, not frozen" warning now covers it (previously the banner said "not frozen" for a month with some frozen rows).
- **Exclude cost centres.** New "Excluded Cost Centres" table on Insight Allocation Rule (child doctype `Insight Allocation Excluded CC`) and an Exclude / Include button on every row of the capture dialog (`allocation.set_cc_excluded`). An excluded cost centre is not captured, has no head count in the denominator, gets no share, and is hidden from the driver grid. Stored values are kept, so including it again restores it.
- Run `bench migrate` to create the new child doctype.
- 10 new tests; 280 total.

## v2.88.4 — 2026-10-12

### Health check: three latent crashes fixed

Static analysis of every backend file, a frontend-to-backend endpoint cross-check (224 frontend calls, all have a matching whitelisted method), JSON validity of every doctype, config-backup coverage, typecheck and build.

- `reconcile.reconciliation_bridge` raised NameError when no `as_of` was passed (`nowdate` was never imported).
- `report.account_tree` and the P&L drill-down raised NameError when called without a company (`_default_company` was never imported in `report.py`).
- Fiscal-year fallback lookup had a duplicate dict key, so its lower date bound was silently dropped; now a proper two-condition filter.
- 3 regression tests; 270 total.

## v2.88.3 — 2026-10-12

### Changed: HR head-count capture is chosen month by month, and earlier captures are visible

- The capture dialog no longer previews or writes anything until you pick the month(s); only those months are touched. Head count is counted as of each picked month's end.
- New month status on the picker (`allocation.capture_status`): 🔒 captured and frozen, ✓ captured but still open, ✎ entered by hand. Hover shows when it was captured.
- Picking a month that is captured but not frozen shows a warning that capturing again replaces it with today's count; freeze it once reviewed. Frozen months only ever report drift.
- 3 new tests, 267 total.

## v2.88.2 — 2026-10-06

### Fixed: reverse-charge purchases still showing nothing — the real invoices carry no VAT and no Tax Category

Read the three actual Terraco invoices (ACC-PINV-2026-00392/396/397). All three: `tax_category` blank, template **"KSA VAT RC 15% - T"**, one tax row on "VAT 15% Reverse Charge - T" with **rate 0 / amount 0** (its description even reads "WHT 15 %"), so ERPNext recorded `base_total_taxes_and_charges = 0`. v2.88.1 assumed a Tax Category existed; it never did. With no category and zero VAT they fell to box 10 (zero-rated) — which is where the 235,946.93 in the screenshot came from — and there was no VAT figure in the ledger to show anywhere.

- A Purchase Invoice is now reverse-charge when its **Tax Category or its taxes template** says so (`reverse|rcm|RC`). Category still wins when both exist.
- A reverse-charge invoice that recorded **zero VAT** now has 15% of its net self-assessed into box 9 (1,749.71 / 6,582.83 / 13,512.51 for the three). Invoices that already carry VAT are untouched.
- Self-assessed VAT is both deductible (it sits in box 9 and total purchases) and due, so it is added to total VAT due as well — net effect zero, as reverse charge requires. Shown as `net.rc_self_assessed`. The box 9 drill shows the computed figure so it reconciles.
- 7 new tests built from the real invoice values; 264 total, all green.

**Root fix still belongs in ERPNext:** the "KSA VAT RC 15%" template row should be 15% with an Add row and a Deduct row on the reverse-charge account, so the ledger carries the VAT.

## v2.88.1 — 2026-10-05

### Fixed: a Terraco reverse-charge import purchase not reflecting in the VAT return — plus a provision to recover a deleted VAT tag

Two distinct problems reported together, from real screenshots of the Terraco VAT Return and VAT Settings' Classification screen — both real, but NOT the same mechanism, so both needed their own fix.

**1. Box 9 ("Imports subject to VAT (reverse charge)") showing 0.00 for real reverse-charge purchases.** Traced to real Purchase Invoices from Terraco UAE (ACC-PINV-2026-00392/00396/00397, confirmed from the customer's own uploaded GL export) landing in box 7 ("Standard rated domestic purchases") instead. `_classify_purchase` decides the box from the Purchase Invoice's own `tax_category` field alone (`"reverse|rcm|عكس"` → box9) — nothing to do with VAT control account tagging. These invoices' Tax Category was never set (or was cleared), so they fell to the default box instead.

There was no way to correct this short of fixing the ERPNext Tax Category on an already-submitted invoice. Added a third **Reclassify** action to the existing `Insight VAT Adjustment` doctype — the same governed, reason-required, audited mechanism Include/Exclude already use for period timing, now also usable to move a specific voucher into a different box (`box7`↔`box9`, etc.) without touching the invoice itself. Threaded through `_apply_adjustments` as a `_force_box` stamp read by `_sales_breakdown`/`_purchase_breakdown` AND `vat_box_drill`, so the drill-down for a box always matches what the summary line shows. Reclassify is independent of Include/Exclude — a voucher pulled in from another period can also have its box corrected, both at once, which is why the save now dedupes per-(voucher, action) instead of per-voucher.

**2. "Give a provision to reset the settings" — the literal ask, after a VAT tag got deleted.** Root cause confirmed purely from the code: a TAG bypasses `_vat_accounts`'s root_type filter entirely (Output restricted to Liability, Input to Asset), which is exactly why a reverse-charge VAT control account — commonly booked as a Liability on BOTH sides in a KSA chart, since the self-assessed output and the matching input claim net off through the same contra account — vanishes rather than falls back to being found some other way once its tag is removed: heuristic #2 was never finding it, only the tag ever was. The Terraco screenshot's "No accounts resolved" on Input VAT is this exactly.

New `suggest_vat_accounts` endpoint: every leaf account that reads as VAT-related by name or type, of **either** root type (not restricted the way the live heuristic is), each showing its current tag so the one that was tagged before stands out. Wired into the VAT Settings screen as a "🔧 Tag or reset an account" panel, plus a "Find and tag one" link directly on a side's "No accounts resolved" warning — re-tag in one click from the exact screen that reported the problem, instead of hunting the chart of accounts tree by eye in a separate tab.

17 new backend tests (`test_vat_reclassify.py`) — `_is_vat_like` extracted and tested against the real account shape this bites (a Liability-type reverse-charge control account), the box lists, the three-way Include/Exclude/Reclassify split, and `_apply_adjustments` stamping `_force_box` including the case where one voucher carries both an Include and a Reclassify at once. 257 backend tests total, all green. Frontend typechecks clean against the existing baseline and builds.

## v2.88.0 — 2026-08-23

### Added: import Lines + Budget directly from the customer's own month-by-month statement — solves "no Lines exist yet, so nothing matches"

The transaction-history import (v2.87.3) needs Lines to already exist before anything can match against them — exactly the wall the customer's own screenshot showed: 2,209 rows, 0 matched, because none of the 33 categories had been created yet. This import removes that wall directly: bring in the Line×Month Budget/Actual statement the customer already maintains by hand, and it creates every Line that doesn't exist yet, plus writes every Budget figure found — in one pass, before the transaction import ever needs to run.

**`parse_statement_template_sheet`** verified against the customer's *real* uploaded template, not just a synthetic fixture: correctly found all 29 Cash Out + 10 Cash In lines, correctly skipped the interspersed Q1–Q4/Total subtotal columns (recognized by their header text not matching any 3-letter month prefix — "Q1"[:3] is "q1", never a real month, so no special-casing of exact subtotal labels was needed), and correctly guessed fiscal year 2026 from a real date cell above the header.

**Two real bugs caught before shipping, both found by actually checking rather than assuming:**
- A section-name bug — the *first* section header's own label was never captured as the starting section, so every line before the second section reported the wrong one. The existing class-declaration-swallowing mistake from earlier this session also recurred here (`TestMatchLinesToRows` lost its declaration line during editing) — caught by the same class-attribution-by-count discipline established after it first happened.
- A more serious one: the first draft used field names that don't exist on `Insight Cash Flow Budget` (`month`/`amount` instead of the real `period_month`/`budget_amount`) and skipped the fiscal-year-position conversion entirely — which would have silently misfiled every budget cell for any non-January-start company, the exact "right month, wrong year" bug class this app has already been bitten by once. Caught by checking the real doctype schema and matching the already-proven `save_budget_grid` pattern instead of trusting a first draft.

**Downloadable samples for both import paths** (`download_sample_history_template`, `download_sample_statement_template`), following this app's own established template-download pattern (`api/budget_import.py`). Both round-trip-verified by actually feeding the generated bytes back through the real parsers rather than assuming the generator is correct — this caught a third real gap: the statement sample's first draft had no real date cell, so `fiscal_year_guess` silently came back `None` even though the real customer template always has one. Fixed to include one.

**Frontend:** the Import modal now has a mode toggle between "Transaction history" and "Lines + Budget statement," with a "Download sample" link for whichever mode is active, and branched preview/result displays matching each import's own shape.

13 new engine tests, 240 backend tests total, all green. Frontend typechecks clean and builds — `CashFlowForecastTab` now renders as its own 36kB chunk.

**Not built this release, said plainly rather than implied:** formula-line support and the broader "sections, source, formulas — as done for consolidated P&L" request. Investigated `utils/formula.py`'s AST-based safe-eval design and have a clear plan to mirror it standalone for Cash Flow Forecast, but nothing is built yet — a genuinely separate, substantial capability that deserves its own dedicated pass rather than a rushed partial version bundled into this one.

## v2.87.8 — 2026-08-23

### Fixed: the actual root cause of the impossible-looking VAT return — found in real IRSAA ledger data, not guessed at

Traced this directly from the uploaded Q2 2026 GL export rather than theorize further. Found `ACC-JV-2026-01038` (30-06-2026): a Journal Entry debiting Output VAT 157,109.07 SAR against `21204002 - VAT Reconciliation`, and its pair `ACC-JV-2026-01035` (same date): debiting that same clearing account against Input VAT 30,595.85 SAR. Together, a completely standard quarter-end VAT close — moving the period's output and input VAT balances into a clearing account ahead of payment — done as two separate Journal Entries instead of one combined one.

`_non_invoice_vat`'s existing settlement-exclusion only catches a single voucher that touches **both** the Output VAT and Input VAT accounts directly. Neither of these two JEs does — each touches only one VAT side plus the clearing account, invisible to that check. The clearing account itself was already correctly excluded from being counted *as* Output or Input VAT (matched by `_NOT_VAT`'s "تسوية/settlement" keyword, specifically to stop exactly this kind of account's own balance from distorting the return) — but that exclusion had no way to also flag it as a *clearing* account whose ledger entries should void the settlement check on the other side. The 157,109.07 SAR debit went straight into `sales["box1"]["vat"]` as a real, standalone output-VAT reduction — precisely where the impossible negative figures the customer flagged were showing up.

**Fixed by adding a second, narrower pattern.** `_VAT_CLEARING` recognizes accounts that are VAT-adjacent *and* settlement/reconciliation-worded — not the same set `_NOT_VAT` excludes (which also catches unrelated tax types: Zakat, WHT, income tax), a genuinely distinct concept that needed its own name and its own regex. `_vat_accounts()` now returns this set alongside the output/input lists; every place that computes non-invoice VAT — the return itself, its drill-down, and the export-pack GL dump — now excludes a voucher touching a recognized clearing account the same way it already excludes one touching both VAT sides directly.

**Fixed comprehensively, not just the one call site that prompted this.** `_vat_accounts()`'s return signature changed from 2 values to 3 — grepped the whole `api/` folder rather than trust memory, and found two more callers (`api/packs.py`, twice, and `api/vat_settings.py`) that would have broken outright with an unpacking error if left unfixed. All five call sites updated consistently.

**Surfaced where the customer was already looking.** The VAT Settings screen's "VAT control accounts" section — the exact screen from the customer's own screenshot — now shows a third list: accounts recognized as VAT clearing/reconciliation, not a real VAT liability or asset in their own right. Checkable, not asserted, the same discipline already applied to the Output/Input heuristic lists on that same screen.

7 new tests (`test_vat_clearing.py`) against the exact real account name and JE pattern that caused this, extracted via AST since `vat.py`'s relative imports make a full module load impractical outside the real app package. 230 backend tests total, all green.

## v2.87.7 — 2026-08-23

### Verified: both GTPL scenarios reconciled against real filed VAT returns, for two different real companies

Extracted and cross-checked six quarters of real, ZATCA-filed VAT data (Q3 2025 – Q2 2026) for IRSAA and a second, unrelated company (شركة المسح الرقمي لتقنية المعلومات) uploaded together.

**IRSAA's government-deferral scenario — confirmed exact.** The existing `TestQ4PartialRelease.test_reproduces_filed_box_1_2` claims Amount 7,379,742.26 / Adjustment 1,740,443.00 / VAT 845,894.89 as IRSAA's real filed Q4 2025 box 1.2. Independently extracted the same three figures from IRSAA's actual ZATCA-filed Arabic PDF for that quarter — exact match, to the cent, on all three. The pure deferral engine (`utils/gtpl_core.py`, deliberately frappe-free specifically so it can be checked against real filed history without a site) reproduces a real filing precisely, not just plausibly.

**The "no GTPL rule" scenario — previously only tested with a synthetic placeholder, now confirmed against a real second company.** The second company's real, official ZATCA-filed form has no box 1.2 line at all — not empty, structurally absent, confirmed by the form's own printed totals adding up cleanly without it and by the form's own screening question ("do you have government-rate supplies?") going unanswered where IRSAA's identical question is answered yes. Added `TestNoRuleAgainstARealSecondCompany`, asserting the routing logic against this company's actual filed total (3,000,053.87 SAR, entirely in box 1, nothing in box 1.2) rather than only a placeholder customer name.

**A real data-organization issue found and named, not worked around.** The uploaded Q2 2026 folder mixes files from both companies — the "VAT Breakdown" workbook in that folder is IRSAA's own data (same Water Authority customer, same ~7.6M total as IRSAA's Q1 breakdown), while the "VAT Return" and official form in the same folder belong to the second company entirely (3.0M total, different VAT number). Flagged directly rather than silently pairing mismatched files into a reconciliation that would have looked verified without actually being consistent.

56 GTPL tests (1 new), 223 backend tests total, all green.

## v2.87.6 — 2026-08-22

### Added: Account, Voucher, Against, and Cost Center columns in the transaction drill-down

The transaction list only showed Date, Remarks, Amount, and Open. Added the fields the customer's own Excel process shows for every row — Account, Voucher (type + number), Against Account, and Cost Center — matching what's actually useful to see, especially now that a line can bind an entire account group (v2.87.4): a group-bound line's transactions can span several different leaf accounts, and knowing which specific one each transaction hit is exactly the case this was missing.

**Fixed the source, not just added a display column.** `fetch_binding_gl_rows` now fetches `account`, `cost_center`, `project`, `remarks`, and `against` in its one query — previously the drill-down re-queried GL Entry per surviving voucher afterward, `limit_page_length=1`, which for a multi-leg voucher risked returning whichever leg the database happened to list first, not necessarily the one this specific binding actually matched. That re-query is gone; every field now comes from the same row the amount itself was computed from, so there's no chance of a transaction's displayed account disagreeing with the account its amount was actually attributed to.

`list_binding_transactions` (the shared pure function, already used by the "amounts must sum to the total" test) carries the new fields through with `.get(...)` defaults, so a caller that still builds rows the old way keeps working with blank display fields rather than an error — checked directly by a new test. Override-sourced rows (Tier 2 manual classifications, which never go through a binding's own fetch) get the same fields from their own widened query.

Widened the drill-down panel (480px → 920px max) and added horizontal scroll to the transaction table specifically, so the extra columns don't cramp the account/bank breakdown shown above it.

2 new engine tests. 222 backend tests total, all green. Frontend typechecks clean and builds.

## v2.87.5 — 2026-08-22

### Added: open the individual transactions behind any figure, not just which bank fed it

The bank-breakdown drill-down (v2.86.1) showed which bank accounts contributed to a line's Actual figure, but not the individual transactions themselves — the customer's own Excel process shows a real transaction list (date, remarks, amount) for any figure, and the app's drill-down should give at least that, with an advantage Excel can't: an **Open** link straight to the real Payment Entry or Journal Entry in the desk.

**`list_binding_transactions()`** — a fourth consumer of `filter_and_sign_row`, the shared exclusion/sign rule already behind `attribute_binding_monthly` and `bank_breakdown_monthly`. Extracting that rule once, rather than three separate copies, is what guarantees the transaction list shown to a user always sums to *exactly* the total already displayed above it — the same reasoning this app has applied to every other shared calculation this session, applied here before it could drift.

**`list_line_transactions()`** — the API layer, with two details worth naming: manually-tagged Overrides get their own pass, since a voucher claimed by Tier 2 never went through a binding's own GL fetch and would otherwise be invisible in its own drill-down; and remarks/counterparty are enriched via GL Entry's real `against` field (not `against_account` — the exact naming mistake fixed in v2.87.1, not repeated here).

**Frontend**: a "Show transactions" toggle inside the existing bank-breakdown drill-down, each row carrying date, remarks, signed amount, and an Open link built from Frappe's own desk URL convention.

4 new engine tests (`TestListBindingTransactions`), including one confirming the listed transactions' amounts sum to exactly what the summary total already showed — the correctness guarantee the shared `filter_and_sign_row` extraction exists to provide. 220 backend tests total, all green. Frontend typechecks clean and builds.

### Investigated: a large reconciliation residual reported from a live screenshot

Traced rather than guessed at. The displayed Bank Beginning/End of Month row is built only from currently-configured Lines; the reconciliation residual independently checks against the *full* real bank ledger for the same period, regardless of whether a transaction is bound to any Line yet. A large residual while Line Setup is still in progress is the mechanism doing its job — showing how much real cash movement isn't accounted for yet — not a computation defect. Should shrink toward zero as more of the categories get bound. Noted as a reasoned assessment from reading the code, not a live-data-verified diagnosis, since no live site was available to confirm directly.

## v2.87.4 — 2026-08-22

### Added: bind a whole account group, not just one leaf account at a time

Account Bindings could only pick a single leaf account — a line that genuinely belongs to a whole branch of the chart of accounts (e.g. "Payment To Supplier" against an entire Accounts Payable group) needed one binding row per leaf, and a new sub-account added later needed a new binding row added by hand to match.

**`resolve_binding_accounts()`** resolves a bound account live, every run — a leaf resolves to itself (every existing binding's behaviour is unchanged), a group resolves to its current leaf descendants via the Account tree's nested-set (`lft`/`rgt`) bounds, not a stored snapshot. An account added under the group after the binding was saved is picked up automatically next time the report runs, the same "live group" principle the P&L engine already uses elsewhere in this app — reimplemented here standalone, not imported, so the isolation boundary holds.

**A real bug caught by the test written for this, before it ran against real data**: the first version called `frappe.db.get_value()`, inconsistent with `frappe.get_value()` used everywhere else in this file. Caught immediately by the test harness, fixed before anything else built on top of it.

**Transfer detection generalized properly, not patched around.** `classify_voucher_leg_group()` handles the case where a voucher touches more than one leaf of the *same* bound group — those legs are all "mine," not each other's "other leg." `classify_voucher_leg` (the original, already-tested single-account function) is now a thin wrapper around it, proven identical by a direct test comparing both against the same inputs, so the two paths can't silently drift apart the way earlier duplicated logic in this app has before.

**Frontend:** `LinkField` gained an `allowGroupSelection` prop, off by default — every other caller (VAT settings, etc.) is unchanged. On specifically for Cash Flow Forecast's Account picker, where a group node now shows a "Use group" button alongside its normal drill-in behaviour.

62 engine tests (9 new — including one proving a group binding actually queries every one of its live leaves, not the group name itself, which would silently match nothing since a group account never carries a balance). 211 backend tests total, all green, all correctly attributed by class this time — checked by count, the standing discipline after it slipped four times earlier this session. Frontend typechecks clean and builds.

## v2.87.3 — 2026-08-22

### Added: the config backup tool now covers every Insight doctype, and can't silently miss one again

Audited the "Backup" tool against the app's real doctype folder — it turned out to be a hand-maintained config export/import, not a full backup, with the doctype list independently duplicated in **three places** (a hardcoded dict inside `export_configuration`, a separate `_IMPORT_ORDER` list, and the frontend's `AREAS` array). The audit found **7 pre-existing doctypes already missing** before any of this session's own Cash Flow Forecast doctypes were even counted: the entire Allocation Rule config, `Insight Menu Settings` (a site's saved nav layout — arguably the single most disruptive one to lose), GTPL rules, Account Tags, Report Schedules, Translation Overrides, and Studio Reports.

**Fixed the cause, not the symptom.** New `utils/config_backup_registry.py` is now the one place a doctype gets registered — `CONFIG_REGISTRY` (portable setup, exported/restored) or `EXCLUDED_FROM_CONFIG_BACKUP` (site-specific transactional history, with a required real reason, not a placeholder). `export_configuration`, `import_configuration`, `config_section_counts`, and the frontend's checkbox list (now fetched from a new `config_areas()` endpoint instead of its own hardcoded array) all derive from this single registry.

**The actual enforcement mechanism**, not just a cleanup: `test_config_backup_registry.py`'s `TestFullCoverageAgainstRealDoctypeFolder` scans the live `doctype/` folder and fails if anything is neither registered nor explicitly excluded — the next doctype someone adds and forgets to triage gets a failing test, not three more releases of silence. A live diagnostic (`check_config_backup_coverage()`) runs the identical check against an installed site's actual `DocType` table, for custom doctypes a specific deployment might add outside this app's own source.

Two exclusions are marked lower-confidence rather than asserted as fact (`Insight Payment Order`, `Insight VAT Adjustment`) — inferred from their names, not verified against how they're actually used, since I don't have deep context on either. Flagged for the app owner to confirm, not presented as certain.

`import_configuration`'s Single-doctype handling was also generalized while this was being fixed — the old version only ever restored `Insight AI Settings` by name; `Insight Menu Settings` and `Insight Cash Flow Settings` (also Singles) would have silently never come back on a restore. Now loops every `is_single` entry in the registry.

12 new tests. 189 total at this point in the session, all green.

### Added: import already-classified history into Cash Flow Forecast, instead of re-classifying it by hand

For a customer whose existing process has already manually classified thousands of bank transactions (via the same remarks-reading judgment the Classification Queue now automates going forward) — bring that history in directly as Overrides, rather than re-doing the same work one row at a time.

Two-step, deliberately: **preview never writes anything.** It parses the uploaded workbook and matches each row's category label against real, existing Lines, reporting matched/already-classified/unmatched counts — with every unmatched category named and counted, not silently dropped, so the user knows exactly which Lines to create before anything commits. **Commit re-parses and re-matches from scratch** rather than trusting a stale preview held in the browser, so what gets written always reflects the current Line list even if one was renamed in the few seconds between preview and commit.

The header row is found by content (scanning for columns containing both "Voucher No" and "New Class"), not assumed to sit at a fixed row — verified against the real customer workbook this feature was built from, which has it at row 4 with trailing spaces on several headers ("Transaction Type ", not "Transaction Type"). 13 engine tests using a synthetic workbook (so tests don't depend on an uploaded file being present), plus direct verification against the real file: parsed all 2,209 real rows correctly, matched a 3-category sample at 597 matched / 1,612 unmatched with an itemized per-category breakdown.

Follows this app's own established upload pattern (`api/report.py`'s `import_map_sheet`: file sent base64-encoded through the standard REST envelope, decoded and parsed server-side with `openpyxl`) rather than inventing a new one — same shape, no shared code, since Cash Flow Forecast's isolation boundary still holds.

202 tests total, all green. Frontend typechecks clean and builds — `CashFlowForecastTab` grew to 30kB with the import modal bundled in.

## v2.87.2 — 2026-08-22

### Fixed: `mine_rules` crashed on first use — 500, "unsupported operand type(s) for /: 'str' and 'int'" — and a second, silent bug found by sweeping for the same pattern

A different bug class from the last two: not a wrong field name, but a wrong assumption that Python type hints (`min_purity: float = 95.0`) get enforced when a whitelisted method is called over HTTP. They don't — this site does not auto-cast form/query parameters to a function's annotations, so `min_purity` arrived as a string and `min_purity / 100` crashed. Fixed by explicitly casting with `cint`/`flt` at the top of the function, the same pattern every other numeric parameter in this feature already used — `mine_rules` and (see below) `list_lines` were the two spots that hadn't.

**Swept both API files for the same pattern rather than patch only the one that crashed.** Found a second instance in `list_lines(include_inactive: bool = False)` — and this one is worse than a crash, because it never raised an error. The frontend always sends an explicit `0`/`1`, which arrives as the string `"0"`. `if "0":` is `True` in Python — a non-empty string — so every call to this endpoint showed inactive lines regardless of what the caller actually asked for, silently, since the code path that runs is indistinguishable from correct behavior until someone notices a line they deactivated is still showing. Fixed with the same `cint()` cast.

Checked every other numeric parameter across both files (`get_budget_grid`, `save_budget_grid`, `run`, `list_unclassified_transactions`) — all already cast their `fiscal_year`/`limit` parameters explicitly at the point of use, from earlier work in this feature; only the two added in v2.87.0 had skipped it. Also defensively cast `confirm_classification`'s `confidence` parameter, lower-risk (Frappe's own DocField type coercion on save is more reliable than whitelisted-method parameter type hints, so this one likely wasn't actually broken) but cheap to close off regardless.

177 tests unchanged — both bugs lived in the same untested DB-facing orchestration layer named as the open gap in the last three point releases. Four production bugs in that layer across five point releases now (v2.86.2, v2.86.3, v2.87.1, v2.87.2) — the standing recommendation stated plainly rather than repeated as a footnote: this layer needs validation against a real bench before the next feature builds on top of it, not another individual patch after the next report.

## v2.87.1 — 2026-08-22

### Fixed: `list_unclassified_transactions` crashed on the very first Queue load — 500, "Unknown column 'against_account' in 'SELECT'"

GL Entry's real column is `against` (Data, comma-separated other-side accounts/parties) — labeled "Against Account" in the Frappe UI, which is exactly how `against_account` got requested as a fieldname instead of the real one. Third time this specific bug shape has hit this feature in production: v2.86.2 assumed a `company` column on Fiscal Year, v2.86.3 assumed `year_start_date` on Company, this one assumed `against_account` on GL Entry — three different fields, three different doctypes, same root cause every time: a field referenced without checking it against the real schema first.

This one was avoidable more cheaply than the first two. `report.py`, `ageing.py`, and `packs.py` — already in this codebase — all reference GL Entry's real `against` field correctly. Grepping the existing codebase for how a field is already used, before writing new code that references it, would have caught this before it ever ran against a live site. That's now the standing rule for any new GL Entry (or other core doctype) field reference in this app: check an existing correct usage first, don't infer a fieldname from its UI label and assume.

Fixed by requesting the real `against` column and renaming it to `against_account` immediately after the fetch — every downstream consumer (the classification engine's transaction dict, the Queue's API output, the frontend's `QueueRow` type) needed no changes, since none of them ever cared where the value came from, only its key name once received.

Confirmed no other file in the app has this same mistake — grepped for `against_account` across the whole codebase; only the one call site had it. 177 tests still green, unchanged, because this bug lived entirely in the same untested DB-facing orchestration layer flagged as an open gap in the two previous point releases. That gap is the actual thing to fix next, not another individual field name.

## v2.87.0 — 2026-08-22

### Added: Cash Flow Classification — Phase B/C/D of the build spec, the tiered decision cascade

Implements `Cash_Flow_Classification_Final_Verdict_and_Build_Spec.docx`'s architecture: Account Binding first (already built, untouched), then a learned rule, then a human via the Classification Queue — whichever tier resolves it, the reconciliation residual still checks the total independently, same as always. Same isolation boundary as the rest of Cash Flow Forecast.

**New doctype `Insight Cash Flow Classification Rule`** — full governance lifecycle (Candidate → Under Review → Approved → Active → Suspended/Retired), enforced by the controller as an explicit transition table, not left to the UI to get right. A rule cannot reach Active without having been Approved by a named person first — checked in `validate()`, not assumed.

**`Insight Cash Flow Override` extended** with provenance fields (`decision_kind`, `suggested_by_rule`, `suggested_line`, `confidence_at_decision`) rather than inventing a parallel data model — a confirmed classification, whatever tier produced it, was already the single source of truth this doctype represented; it just didn't used to say where the suggestion came from.

**The engine** (`utils/cash_flow_classification.py`, standalone, 31 tests):
- `infer_transaction_type` — the verified 98.0% structural debit/credit rule for Column E. Deliberately does not attempt the 45 exceptions (reversals, contra entries) — the build spec is explicit those need a human characterizing them first, not a guessed pattern.
- `resolve_classification` — High/Medium/Low/Conflict tiering. Conflict always overrides confidence: two rules disagreeing about the answer go to a human together, regardless of which one scores higher — a 99% match does not get to steamroll a 51% one it disagrees with. Caught a real gap while wiring the frontend to this: the resolved suggestion didn't carry which rule actually won, only its target line — without that, a Queue confirmation could never credit or correct the rule that produced it. Fixed before it shipped, both the function and its tests.
- `mine_candidate_rules` — the exact backtested configuration (2-4 word phrases, 95% purity) that produced 96.8-100% precision on the real, voucher-grouped, leakage-safe backtest two turns ago. Mines Candidates only, Remarks-only by default — Against Account is never auto-selected, matching both the build spec's caution and this module's own backtest finding that combining it sometimes hurt precision rather than helping.
- `update_rule_stats` — rolling precision from confirmed/corrected decisions only; a suggestion nobody has acted on yet moves precision in neither direction.

**The Classification Queue (Phase C)** — `list_unclassified_transactions` finds every real cash-leg transaction not already covered by an Account Binding or a prior Override, for the period, excluding internal transfers the same way every line's Actual does. Each row carries its tier-labeled suggestion; the frontend's new Classify tab shows Confirm / Change (pick a different line) / Reject, plus batch-confirm restricted to same-period high-confidence rows with a visible count before committing.

**Rule Review (Phase D)** — a Rules panel listing candidates with their evidence (support, precision, real sample transactions from the mining pass) and the only legal next actions for that status, matching the doctype's own transition table.

177 backend tests total, all green — 146 existing, 31 new. Frontend typechecks clean against baseline and builds; `CashFlowForecastTab` grew from 13kB to 26kB with the new Classify view bundled in.

**Not built, honestly:** the E-column exception layer (45 real reversal/contra cases, unmodeled by design — see above), and end-to-end orchestration tests for the new API layer (`list_unclassified_transactions`, `confirm_classification`, `mine_rules`) — same category of gap as the rest of this feature's DB-facing code, needing a live bench to close properly rather than another fake-frappe harness.

## v2.86.7 — 2026-08-22

### Added: real test coverage for `fetch_binding_gl_rows`'s filter construction

Closed the specific gap flagged at the end of v2.86.6 rather than let it sit as a known risk. Extended `_load_engine()`'s fake-frappe harness with a configurable `get_all_impl`, the same pattern already used for `get_value_impl` — lets a test capture the actual filters dict a DB-facing wrapper builds, instead of trusting it by inspection. That standard already missed two production bugs on this exact module (v2.86.2, v2.86.3); no reason to trust it a third time on the cost-centre multi-select filter added this same session.

`TestFetchBindingGlRowsFilters` (7 tests): confirms an empty/missing `cost_centers` list produces no `cost_center` filter key at all — not a `cost_center: ['in', []]`, which would silently match zero rows instead of applying no restriction; confirms multiple cost centres map into one `['in', [...]]` filter in a single query, not one call per cost centre, which is the actual feature v2.86.6 was for; confirms company/project filters only appear when given; confirms the party filter requires both `party_type` and `party` together, never a half-specified match on one alone. Still genuinely untested: the real database round trip — these tests prove the filters dict is built correctly, not that `frappe.get_all` does the right thing with it. That gap is named, not implied closed.

### Fixed: the same class-declaration-swallowed-by-an-edit mistake, a fourth time

`TestBalanceCarry`'s declaration line was dropped again while inserting the new test class above it — identical shape to v2.86.1, v2.86.2, and v2.86.3. All tests still ran and passed regardless of which class they were nested under, same as every previous occurrence; caught this time, as it should have been from the first time, by counting declared `class Test` lines against classes that actually appeared running their own tests in `-v` output, not by re-reading the diff and assuming it looked right. 53 engine tests, 146 total, all green, all 13 classes correctly attributed this time — verified by count, not by eye.

## v2.86.6 — 2026-08-22

### Added: Cost Center is now a multi-select — mapped once, not once per department

A binding's Cost Center was a single Link — a line that legitimately spans several departments (e.g. a company-wide "Kafaa Project Allowance" split by cost centre) needed one duplicate binding row per department, same account and direction mode repeated each time. Replaced with a proper Frappe `Table MultiSelect` (`Insight Cash Flow Line Binding` → `cost_centers`, backed by a new bridge doctype `Insight Cash Flow Binding Cost Center`) — one binding row now reads from every listed cost centre in a single `cost_center IN (...)` query.

Fetching a Table MultiSelect field correctly requires `frappe.get_doc()`, not a flat `frappe.get_all()` — a raw list query can't see a child table's own child rows. `run()`'s binding fetch switched accordingly; the pure engine functions (`attribute_binding_monthly` and friends) were untouched, since cost-centre filtering happens entirely at the SQL layer, not in aggregation.

Extended `api/vat_settings.py`'s generic `link_options`/`_LINKABLE` lookup to cover `Cost Center` (same tree shape as `Account`, reused rather than duplicated — this is shared UI plumbing, not P&L/report-engine logic) so the Cost Center picker gets the same tree+search experience as the Account picker added in v2.86.4. Widened `LinkField`'s type union additively; no existing consumer's behavior changed.

### Fixed: the Cost Centre/Project dimension was wrongly restricted to Cash In lines only

Flagged two turns ago, not actually fixed until now: the Line Setup mapping showed Cash Out lines (Kafaa Project Allowance, Municipalities Project Per Diem) are just as department-specific as Cash In lines are — the restriction to Cash In was arbitrary, not a real constraint. Removed from the doctype's `depends_on`, the Python validation, and the frontend's conditional rendering. A Cash Out line can now set a Dimension field and get the same "binding must carry a value" validation Cash In lines always had.

139 tests, all green — no engine-level test changes needed since cost-centre filtering lives entirely in the DB-facing layer this module's pure-function suite deliberately doesn't reach. Frontend typechecks clean and builds.

## v2.86.5 — 2026-08-21

### Fixed: `save_line` failed with "Document has been modified after you have opened it" on a save's very first attempt

`save_line` fetched a fresh doc, then called `doc.update(data)` with the entire frontend payload — including `modified`, `owner`, `creation`, `docstatus`, every metadata field `list_lines()`'s `doc.as_dict()` had put into the frontend's `editing` state in the first place. `.update()` overwrote the freshly-fetched doc's real `modified` with whatever stale value was sitting in that browser state, and Frappe's own optimistic-lock check then correctly rejected the save as a conflict — even on a save that was the very first attempt in that session, because the "conflict" was entirely an artifact of copying a field that was never meant to be writable. Fixed with an explicit whitelist of the fields this screen actually lets someone edit; `doc.set()` per field, never a blind `.update(data)`.

Also hardened the two things that made this worse in practice rather than just annoying: the Save button had no in-flight guard, so a double-click or a slow network plus an impatient second click could fire two saves against the same stale state — added a `savingLine` guard and disabled state. And the error surfaced as an untranslated background toast, leaving the form stuck on the same stale data with no obvious next step — now shown inline with a **Reload** action that re-fetches the line fresh.

### Added: an actual place to enter Budget

The Statement view's Budget column was read-only — `save_budget_grid`/`get_budget_grid` existed and worked since v2.86.0, but nothing in the frontend ever called them. There was no way to enter a budget figure anywhere in the app. New **Budget** tab: every active line, every month, editable, same blank-vs-zero contract as the allocation grid this was modeled on (a cell left blank was never entered and stays that way; a saved 0 is a real zero). Noted plainly in the UI, not just the changelog: clearing a previously-saved cell back to blank does not delete the underlying record — `save_budget_grid` only inserts or updates, never deletes — enter 0 explicitly if that's the intent.

## v2.86.4 — 2026-08-21

### Added: proper account picker on the Account Bindings table — no more raw text input

The Line Setup binding table's Account field was a plain `<input>` — no validation, no visibility into the chart of accounts, easy to mistype a name and get a silent zero with nothing telling you why. Replaced with `LinkField`, the tree+search picker already used elsewhere in the app (VAT settings, mapping rules) — reused as-is, no changes needed to it or its backend (`vat_settings.link_options`, a generic doctype-driven lookup, not P&L/report-engine code, so this doesn't cross the isolation boundary). Blocks selecting a group node, same as everywhere else it's used — a group account can't hold a balance, so letting one be picked here would silently resolve to nothing, exactly the failure mode this feature's reconciliation residual exists to catch, closed instead at the point of entry.

Company, Cost Center, and Party fields are still plain text for now — `LinkField`'s backend spec only covers Account, Customer, and Customer Group today. Worth doing next if it'd help; scoped out of this pass since it wasn't what was asked.

## v2.86.3 — 2026-08-21

### Fixed: nav button showed the raw internal key ("cash_flow_forecast") instead of its label

`mergeMenu()` merges a site's previously-saved menu layout with the current build's catalog of tabs. A tab the saved layout has never seen — true for Cash Flow Forecast on any site that customised its menu before v2.86.0 shipped, which is most real sites — falls through to an auto-append path that used the section's raw KEY (`cash_flow_forecast`) as its display label instead of the actual one (`Cash Flow Forecast`). `CATALOG_LABELS` already existed for exactly this problem at the tab level; nothing equivalent existed for sections. Added `SECTION_LABELS` and used it in the fallback.

### Fixed: `run()` still crashed on the same real site — 500, now "Unknown column 'year_start_date' in 'SELECT'"

v2.86.2 fixed the wrong query (Fiscal Year.company) but copied only the query shape from `fiscal_year.py`, not its resilience — the real `get_company_fy_start_month` wraps the read in `try/except Exception: pass` and falls back to January; `resolve_company_fy_start_month` didn't, so when this site's schema *also* doesn't have `Company.year_start_date` (a second, different missing column), it crashed the same way.

Fixed by wrapping the query in the same try/except. Worth stating plainly rather than quietly working around: `fiscal_year.py`'s identical fallback means every OTHER report in this app has likely been silently treating every company on this site as January-start this whole time, with no visible error — this function now matches that behaviour rather than being the one place that crashes instead of defaulting. That silent fallback elsewhere is a real thing worth this site's owner knowing about directly; it's not something to guess a fix for from inside an isolated feature that isn't supposed to share code with the rest of the app in the first place.

Added `TestResolveCompanyFyStartMonth` (4 tests) — extended `_load_engine()` to accept a configurable `get_value_impl` so a test can simulate the exact `OperationalError` this hit in production, not just a normal return value. Also re-caught the same class-declaration-swallowed-by-an-edit mistake as v2.86.1 and v2.86.2 (`TestClassifyVoucherLeg` again) — cross-checked this time by counting declared classes against classes that actually ran tests under their own name, not just grep for the string "ok". 46 engine tests, 139 total, all green, all correctly attributed.

## v2.86.2 — 2026-08-21

### Fixed: `run()` crashed on every real site — 500, "Unknown column 'company' in 'WHERE'"

Reported from production, first real run against a live bench: `_fy_start_month()` queried `frappe.db.get_value("Fiscal Year", {"company": company}, ...)` — the Fiscal Year doctype has no `company` column to filter on. Every call to `run()` failed before it could return anything, in both v2.86.0 and v2.86.1.

The unit suite (42 tests as of v2.86.1) never caught this because the broken code was 100% on the DB-facing side of the function, and this module's whole testing discipline — deliberately, everywhere else — is pure functions tested directly, DB wrappers trusted thin. This one DB wrapper wasn't thin; it was wrong, and nothing exercised it.

Fixed by copying the query shape from `utils/fiscal_year.py`'s `get_company_fy_start_month` (not importing it — isolation holds) rather than inventing one: the real source of truth is `Company.year_start_date`, not Fiscal Year. Split into `parse_fy_start_month()` (pure — extracts a month from a date/string/None, defaults to January on anything unparseable) and `resolve_company_fy_start_month()` (the actual DB read), the same pure/impure split as every other function in this module. The pure half now has 7 tests of its own. The DB-reading half still doesn't, and still can't without a live site — but the part of this bug that COULD be caught by a unit test now is.

Also fixed two copy-paste artifacts introduced while adding tests in v2.86.1: `class TestClassifyVoucherLeg` and `class TestBalanceCarry`'s declaration lines were dropped during editing, silently merging their test methods into the preceding class. All 42 tests still ran and passed either way — Python doesn't care which class a method sits in — but `pytest -k TestClassifyVoucherLeg` would have found nothing, and a future reader grep-ing for "which class tests the transfer fee scenario" would have been misled. Caught by grep-ing every `class Test` declaration against ones actually run, rather than assuming green output meant correctly organized.

135 tests total, all green, all correctly attributed to their own class.

## v2.86.1 — 2026-08-21

### Fixed: internal transfers with a bank fee were double-counted as real cash movements

Found while answering a direct question about how the feature handles internal transfers between banks. A KSA inter-bank transfer routinely carries a third leg — the SARIE fee, posted to a Bank Charges expense account, alongside the source-bank credit and destination-bank debit. The original transfer-exclusion rule required *every* other leg on the voucher to be a cash account; the fee leg broke that condition, so the transfer went unrecognised and the same money was counted twice — once leaving the source bank, once arriving at the destination — as if it were two unrelated real cash movements, while the fee itself would still correctly count as real spend if bound to a Bank Charges line.

Refactored the exclusion logic into a standalone, testable `classify_voucher_leg()`: a leg is now excluded as a transfer the moment *any* other leg is also a cash account, not only when every other leg is. Found a second, related gap while writing the tests for this: a line bound directly to a bank account (rather than to an Expense/Payable/Receivable account, the usual case) wasn't being recognised as ever touching cash at all, because the original check only ever looked at *other* legs — fixed so a leg on a cash account is always recognised as a real cash movement regardless of what else the voucher touches.

### Added, per direct customer feedback

- **Company as a dropdown**, sourced from the Company master — auto-selects when there's exactly one company, otherwise a real dropdown. Replaces the free-text field this shipped with in v2.86.0.
- **Bank account multi-select**, default "all," narrows to one or more specific banks — backed by a new `resolve_cash_accounts(..., restrict_to=...)` parameter, validated against the real Bank/Cash account list so a stale or mistyped name can't silently expand scope.
- **Internal transfers surfaced, not silently vanished** — a new panel lists every detected transfer for the period, with the KSA fee broken out as its own figure rather than folded into either the source or destination amount. Same "never absorbed silently" principle as the reconciliation residual, applied to the other place this feature quietly excludes something.
- **Click a number, see which bank accounts fed it** — every Actual cell is now a drill-down into its per-bank-account breakdown, for split payments and for auditing which specific bank a figure came from.

`tests/test_cash_flow_forecast_engine.py` gained `TestClassifyVoucherLeg` (6 tests, including the exact 3-leg KSA scenario), `TestBuildTransferLog` (3 tests, including the fee-detection case), and `TestBankBreakdownMonthly` (3 tests, including a split-payment case). 35 engine tests, 128 total, all green. Frontend typechecks clean against the existing baseline and builds cleanly.

## v2.86.0 — 2026-08-21

### Added: Cash Flow Forecast — direct-method, fully separate from the existing Cash Flow

New top-level nav section, own button, deliberately not a tab under Reports beside the existing indirect Cash Flow statement. Per the customer's explicit instruction: own doctypes, own API module (`api/cash_flow_forecast.py`), own engine (`utils/cash_flow_forecast.py`), own frontend folder (`features/cashflowforecast/`) — no import from `api/report.py`, `utils/execution.py`, `utils/allocation.py`, or `utils/fiscal_year.py` anywhere in this feature. See `Cash_Flow_Build_Plan.md` and `Cash_Flow_Phase2_Spec.md` for the full design history.

**New doctypes**: `Insight Cash Flow Line` (the line definition — label, direction, section, Cash In dimension field), `Insight Cash Flow Line Binding` (child table — account of any root type, direction mode, cost centre/project, party), `Insight Cash Flow Override` (Tier 2 manual voucher tagging, for the transactions a binding genuinely cannot separate — required to carry a note explaining why), `Insight Cash Flow Budget` (manual entry, same blank-vs-zero contract as the allocation Budget grid), `Insight Cash Flow Settings` (opening balance source and residual tolerance).

**The attribution model, three tiers**: (1) direct binding — account, optionally narrowed by direction mode (Net / Debit Only / Credit Only, the mechanism that lets two lines read the *same* liability account as a loan settlement and a loan draw without netting them together), cost centre/project (how department-based Cash In lines read a shared receivables account), or party (for named-individual lines sharing one account); (2) manual override, for the residue no binding rule can separate; (3) whatever neither tier claims is a visible reconciliation residual, never silently absorbed.

**Deliberate isolation cost, stated rather than hidden**: the calendar-month ↔ FY-position conversion is reimplemented standalone in `utils/cash_flow_forecast.py` rather than importing `fiscal_year.py`'s — a second implementation of the same idea, and an accepted risk of full separation. Mitigated the only way that's ever worked in this codebase: the exact January-start / April-start fixture pair that caught the original allocation-budget bug, run independently against this module's own conversion.

**Two real bugs caught while building, before either shipped**:
- The reconciliation residual was originally wired to compare the derived rollforward against itself — tautologically zero by construction, silently defeating the one check this feature exists to provide. Caught on a second read of the code, not by a test (there wasn't one yet for the orchestration layer). Fixed to check against an independently-fetched ledger balance at each month's boundary.
- Budget grid save/load and the FY-run's date range both assumed every month of a fiscal year sits in one calendar year — true for a January-start company, false for any other. Same bug shape as the original month-shift, one level up: right month, wrong year. A budget entered against "March" for an April-start company's FY2026 would have silently saved under 2026 instead of 2027. Caught before shipping by `TestFyPositionToCalendarYear`, which walks a full April-start year against hand-verified (year, month) pairs.

`tests/test_cash_flow_forecast_engine.py` — 23 tests covering the calendar/FY-position/calendar-year conversions (both fixture companies), the direction-mode split (debit-only vs credit-only vs net, and specifically that a credit row cannot leak into a debit-only line), the cash-leg rule (accrual exclusion, bank-to-bank transfer exclusion, override-claimed voucher exclusion), balance-carry, and the reconciliation residual (zero when reconciled, signed correctly for both a missing line and a double-counted one). 116 tests total, all green.

**Not yet covered**: the API orchestration layer (`api/cash_flow_forecast.py`'s `run()`) has no end-to-end test — the pure engine functions carry the test burden here the same way they do elsewhere in this app, but `run()`'s Frappe wiring needs a live site to exercise properly, the same gap noted for the v2.77.0 permission sweep. Needs validating against a real bench before this reaches customer data.

## v2.85.0 — 2026-08-19

### Fixed: hidden rows printed on the consolidated P&L

A company-wide P&L exported to PDF still listed **Net Operating Income (Before Allocation)**, **GMO Allocation** and **Sales & Marketing Allocation** — rows the screen correctly hides when no cost centre is selected.

Two independent faults, both fixed:

**The export never checked `hidden`.** The on-screen grid has skipped hidden rows since v2.62.1; the export loop in `utils/export.ts` iterated every row regardless, so Excel, PDF, Print and CSV all printed them. The printed copy is the one that leaves the building.

**The budget loader had no notion of visibility.** `_load_budget` applied no `show_when` rule, so a row hidden on the actual side still carried a budget. That is why the rows printed as Actual 0 against a real Budget figure — GMO Allocation showed 492,876 budget against nothing actual, which reads as "budgeted and not spent" rather than "not applicable at this level". The % Achieved column was computed from it.

Allocation budgets now obey the same `is_row_hidden` rule the actuals obey, resolved against the same cost-centre selection.

## v2.84.0 — 2026-08-18

### Added: an HR role that sees People and nothing else

`Insight HR` (and ERPNext’s own `HR Manager` / `HR User`) now resolve to a new `hr` role tier. A user whose only Insight access is one of these sees the **People** workspace and no other tab — no P&L, no ledger, no VAT.

**The tier is evaluated last among the named roles**, so anyone who also holds a finance role keeps that wider access rather than being narrowed to People by holding both. An HR Manager who is also an Accounts Manager is still an admin.

**Hiding tabs is the affordance, not the protection.** `_check_hr_only()` is enforced inside `_require_read()`, the choke point every financial read in `report.py` already passes through — so a People-only user calling those endpoints directly is refused, not merely un-navigated to them. This matters because HR role bundles often carry GL Entry read, which would otherwise have let them straight into the ledger. The People endpoints live in `cfo.py` and do not pass through that guard, so they keep working.

### Not included: the accruals actual/provision column

The second request — an extra column showing accrual **actuals** beside the computed provision, with a configurable account per accrual — is **not in this release**.

It needs new fields on `Insight AI Settings` (one account per accrual type: vacation, tickets, insurance, EOSB), a GL balance read per account, and a provision-vs-actual comparison in the People workspace. That is a real build, and the accruals figures feed the CFO brief and the P&L provisions. Shipping it half-verified at the end of a long session is the pattern that produced the v2.79.0 month-shift, so it is deferred deliberately rather than rushed.

## v2.83.0 — 2026-08-18

### Added: choose how ledger balances show their sign

Ledger balances printed only as `39,767.49Dr` / `1,250.00Cr`. That is unambiguous but reads as bookkeeping notation, and finance teams and auditors outside ERPNext generally expect a minus or brackets.

A **Balance shown as** control on the ledger toolbar offers five conventions:

| Style | Credit balance renders as |
|---|---|
| Dr / Cr | `1,250.00Cr` |
| Minus sign | `-1,250.00` |
| Minus sign, in red | `-1,250.00` in red |
| Brackets | `(1,250.00)` |
| Brackets, in red | `(1,250.00)` in red |

Applies to the **Accounts, Supplier and Customer** ledgers alike, and to opening balance, every transaction line, sub-totals and the report total — one helper feeds all eight places, so no view can disagree with another.

**Debit stays positive in every style.** Only the credit side changes appearance. Flipping debits as well would make an Excel export sum to something different from the same export taken yesterday.

Carries into every output. The red styles set a cell colour the shared writers already understand, so HTML, Print and PDF colour it, and Excel picks it up through the existing negative-number format. CSV keeps the plain text, since a CSV cell has no colour.

The choice is remembered per browser rather than stored on the report: it is a reading preference, not a property of the data, and a preparer who reads brackets wants brackets on every ledger every day.

## v2.82.0 — 2026-08-17

### Added: hide a row from the arithmetic, not only from the display

The **Show** control had two settings. `Only when a cost centre is selected` suppressed the display while the row’s value kept feeding every formula referencing it. There was no way to say "when this row is hidden, do not count it either".

A third option now does: **Only when a cost centre is selected — and excluded from formulas**. When hidden, the row contributes 0 to every formula that names it, and totals change accordingly.

Both behaviours are legitimate and the distinction matters:

- `cost_center` — right for a before/after-allocation line. The reader should not see a duplicated figure consolidated, but net income must still compute from it.
- `cost_center_exclude` — right for a line that only means anything for one cost centre. There, a hidden row silently inflating a total is the worst case, because the evidence for the total is invisible.

The help text under the control now states which of the two is in force, rather than describing only the first.

**Zeroed, not deleted.** An excluded row’s key stays in the formula context with a value of 0. Removing the key would make any formula naming it raise and take the whole report down; a zero contributes nothing and leaves every other row computable.

**Nothing changes for existing reports.** `always`, `cost_center` and an absent value all behave exactly as before, and an unrecognised value falls back to the per-kind default rather than excluding a row from the totals — a typo must not quietly change a figure. `tests/test_visibility.py` asserts all four cases; 21 tests there, 93 across the suite.

## v2.80.1 — 2026-08-17

### Fixed: allocation row budget printed one month late (v2.79.0 regression)

`_allocation_budget_monthly()` keyed its output by the raw **calendar** month (1–12) from `Insight Allocation Entry.period_month`. Every other row in a report keys by **FY-month position** (0–11, where 0 is the first month of the fiscal year).

For a January-start company the two look alike — "month 1" and "position 1" read the same — but position 1 *is* February. January's budget printed under February, February's under March, and calendar December (12) fell outside the 0–11 range and **vanished entirely**. That last detail is what located the fault: a shift moves a figure, only an out-of-range key loses one.

The actuals path was never affected. `_allocation_monthly()` has converted correctly since v2.62.1, which is why only the Budget column was wrong and the allocation report's own Budget YTD and Variance stayed right throughout.

Fixed by converting through `fy_month_for_calendar_month()`, the inverse the actuals path already uses. `company` and `fy_start_month_override` are threaded through `_load_budget()` to its one call site; no other caller reads them.

### Tests: the real function, not a copy of it

`tests/test_allocation_budget_month.py` extracts and executes the **actual** `_allocation_budget_monthly` body by AST, with a stub `frappe` supplying the entries. Reverting the fix fails 10 of its 12 tests.

This replaces an earlier test file that re-implemented the accumulation loop and asserted against the re-implementation. That file passed while the shipped code was broken — a mirror of a loop cannot fail when the original is wrong. It has been deleted rather than kept alongside, since a test that reports green regardless is worse than no test.

Coverage: January-start (the case that shipped, easiest to misread by eye) and April-start (position and calendar month three apart, crossing a year boundary, so an off-by-a-constant conversion cannot pass); December not dropped, on both calendars; the reported February→March symptom reproduced verbatim; multiple cost centres summing within one position; empty and explicit-zero budgets.

### Also: frontend version aligned

`reportManager/package.json` read 2.80.0 against an app version of 2.80.1. Since v2.80.0 compares the two and warns when they differ, a correct deploy would have raised a false stale-bundle banner.

## v2.80.0 — 2026-08-17

### Added: the app now tells you when the screen is out of date

The frontend bundle version and the installed Python version are read from different places and can disagree. Frappe's "Installed Apps" reports the Python version; the Insight header reports the JS bundle. A deploy that ships app code but serves a cached or stale asset bundle leaves an old UI on a new backend — and nothing compared the two.

That is not theoretical. The v2.79.1 budget-column fix lives in `RunTab.tsx`, so it was inert on a site whose backend read v2.79.1 while the header still read v2.79.0. A fixed bug looked unfixed for a full round of testing, and the only way to notice was to compare two screenshots by eye.

`navmenu.app_version` returns the installed Python version. The frontend compares it against `__APP_VERSION__`, baked in at build time, and when they differ shows a red banner across the top naming both versions and what to do.

**Loud, and not dismissible.** A stale bundle silently reinstates bugs that are already fixed, so it must not be possible to read a figure without seeing the warning. The version chip in the header also turns red — the tooltip alone was not enough, since the person who needs the message is the one looking at a wrong number.

The endpoint is deliberately unguarded: it carries no data, and a version banner has to render for whoever is looking at the broken screen, whatever their permissions.

## v2.79.1 — 2026-08-17 — deploy immediately

### Fixed: budget columns were shifted by one month

The P&L printed January's budget in the February column, February's in March, and dropped December's entirely. January read 0.000.

**Cause: budget rows were matched to display rows by ARRAY INDEX, not by key.** `run.budget?.rows[idx]` assumes the budget array is the same length and order as the display rows. The allocation rows added in v2.79.0 are built on a separate branch of the budget builder, so every row after them shifted by one. Prior-year columns were matched the same way and had the same fault.

Both now match on `row.key`, which is what every other consumer of `budget.rows` already did.

**This was invisible until one cell was edited.** Every month held 27,382, so a one-month shift looked identical to correct output. It surfaced only when a single February cell was changed to 27,000 and the figure appeared under March.

`tests/test_allocation_budget.py` budgets twelve DISTINCT values and asserts each lands in its own month, reproduces the edited-February case, and documents that index matching would have been wrong. A fixture with identical months cannot catch a shift — which is precisely why this reached live data.

### Check after deploying

Any report read while v2.79.0 was installed may have been read with shifted budget columns. Re-run and confirm January carries a figure and December shows its own.

## v2.79.0 — 2026-08-17

### Fixed: allocation rows showed 0.000 in the P&L budget column

v2.78.0 added a budget grid to the allocation rule, and the allocation report shows it correctly. The **P&L** did not: GMO Allocation and Sales & Marketing Allocation printed a budget of 0.000 against real actuals, so % Achieved was meaningless on exactly the two lines the budget had just been entered for.

The two budgets are stored in different places, and that is deliberate. A Budget Book holds one cell per P&L row per month — it cannot express "27,382 to Financial & Admin and nothing to the other five," which is the grain an allocation is actually budgeted at. So the allocation budget lives on the rule, per cost centre per month, and the P&L now reads it from there for allocation rows instead of looking for a Budget Cell that was never going to exist.

**Filtered to the same cost centre as the run.** With one cost centre selected the row shows that centre's budget; consolidated, every centre's budget sums — matching the actual, which consolidated shows the whole pool spread across all of them.

A month with no budget stays blank rather than showing zero, preserving the same distinction the Budget Book makes between "budgeted nil" and "not budgeted". A missing rule or a pre-upgrade table yields no budget rather than raising: one broken rule must not take down a P&L.

## v2.78.0 — 2026-08-17

### Added: budget for cost-centre allocations

An allocation report showed only what the engine derived. There was no budget to compare it against, so the allocation lines were the one part of the P&L with no Actual-vs-Budget.

**Budget is entered by hand and never derived.** Confirmed against two live sheets: GMO budgets a flat 27,382 to every cost centre while its actuals — split by head count — come out at 22,900 / 14,313 / 5,725. Sales & Marketing budgets an identical figure across three cost centres each month while Audit carries a flat 10,000. No driver produces those numbers, because a budget is a decision that was signed off, not a calculation. Re-deriving it from the actual driver would produce a figure nobody agreed to, and it would move every time the driver moved — which is exactly what a budget must not do.

- `budget_amount` on `Insight Allocation Entry`, stored for **every** basis. Unlike `driver_value` and `amount`, which are mutually exclusive, budget is an independent input: a head-count cost centre carries one too.
- A third grid in Data entry covering every cost centre in the rule, kept separate from the two input tables because it is a different kind of number — those drive a calculation, this one is only ever compared against its result. Separate tables are what stop a budget being typed into a driver cell.
- **Budget YTD** and **Variance** rows on the allocation report, per cost centre. Variance is positive when the allocation exceeds budget, since an allocation is a cost; roll-ups are computed server-side so screen and exports agree on rounding and sign.
- Both rows render only when a budget has actually been entered. Two rows of zeros on a rule with no budget would read as "budget is nil", which is a different statement from "no budget was set".

A row carrying only a budget is no longer treated as empty and deleted on save.

## v2.77.0 — 2026-08-17 — security audit, clean sweep

All 225 whitelisted endpoints enumerated by AST and classified. Final state: **213 guarded, 12 intentionally open, 0 unguarded.**

### Three write-side gaps, fixed

**`_set_clearance` wrote to a caller-named doctype.** The serious one. `confirm_match` takes `voucher_type` straight from the request and passes it to `frappe.db.set_value`, which performs no permission or doctype check at all — so any authenticated user could stamp a `clearance_date` onto any doctype having that column. Now allow-listed to Payment Entry, Journal Entry, Sales Invoice and Purchase Invoice, with a write check on the resolved doctype. An allow-list rather than a permission check alone: there is no legitimate fifth value.

**`confirm_match` and `unmatch`** submit and mutate Bank Transactions; both now require write on Bank Transaction.

**`stage_draft_payment_entry`** inserts its Payment Entry with `ignore_permissions=False`, so Frappe checks that — but it also mutates the Insight Bank Slip through `db_set`, which checks nothing. Both doctypes are now checked before any write.

### 106 read endpoints guarded

Every remaining financial read now calls `_require_read()`, which tests `GL Entry` read permission — inheriting ERPNext's own role configuration rather than inventing a second permission model. `@frappe.whitelist()` requires a login, not a role, so these were reachable over `/api/method/...` by any authenticated user, portal accounts included.

### Twelve endpoints left open, deliberately

`get_csrf`, `get_menu`, `get_brand`, `arabic_labels`, `company_branding`, `list_letter_heads`, `resolve_letterhead`, `list_models`, `list_ollama_models`, `list_quick_links`, `insight_get_access_profile`, `insight_has_group_access`.

These are the CSRF handshake, shell chrome and print/AI configuration — none returns a financial figure, and guarding them would prevent the app from rendering at all for a user who is about to be told they have no access. `insight_get_access_profile` is the clearest case: it reports what the user is allowed to see, so gating it behind that same permission would hide the answer to its own question.

### On the earlier report

An earlier sweep reported 25, then 18 "missing permission checks." Most were pattern-matching artefacts: `frappe.cache().set_value` matching a `set_value` search, every `ignore_permissions=False` matching an `ignore_permissions` search, `frappe.only_for("System Manager")` missed by a guard-name list, and `frappe.delete_doc()` without a bypass — which Frappe already checks. The three above were the real ones.

All suites green: 76 tests.

## v2.76.2 — 2026-08-17

### Fixed: two allocation rows for different pools showed identical bare 0.000s once any cost centre was picked, and the row loop could crash

The "Show" control asked for on this version's allocation rows already exists on **every** row kind in Studio — source, formula, and section rows all carry it (the block guarded by `row.kind !== 'allocation'` in the row editor), allocation rows carry their own copy. Nothing to add there.

The real defect was in how "a single cost centre is selected" gets applied to an allocation row specifically. Two allocation rows drawing from different Allocation Rules (e.g. GMO pool vs. Sales & Marketing pool) both default to *Only when a cost centre is selected*. Select any single cost centre and — regardless of whether that rule's pool has anything to do with the selected centre — both rows became visible, and a rule with nothing to allocate to that centre prints a bare `0.000` indistinguishable from a rule that genuinely has a zero that month. Two unrelated rows, same number, no way to tell which zero meant what.

`_allocation_monthly` now returns `(monthly, applies)`, where `applies` is False only when a single cost centre is selected and that centre is neither a driver nor the credit-back target of that rule's pool. `is_row_hidden` takes this as `cc_applies` (default `True`, so every pre-2.76.2 call site behaves exactly as before) and uses it to *narrow* the already-hidden-unless-selected default for allocation rows only — it can turn a visible allocation row invisible when its pool doesn't touch the selected centre, never the reverse, and it never touches a row explicitly set to *Always* or a non-allocation row.

This landed alongside an incomplete version of itself that would have crashed every single report run: `cc_applies` was only assigned inside the `allocation` and fallback `else` branches of the row loop, so a `source` or `formula` row raised `UnboundLocalError` before ever reaching `is_row_hidden` — and `is_row_hidden`'s own signature hadn't been updated to accept the extra argument at all, so even the allocation branch would have raised `TypeError`. Caught before release: `cc_applies = True` is now set once at the top of every row iteration, and `is_row_hidden` takes `cc_applies` as an explicit fourth parameter.

`tests/test_visibility.py` gained a `TestCcApplies` class: an irrelevant pool hides even with a cost centre picked, a relevant one still shows, the old 3-argument call sites keep their exact old behaviour, `show_when='always'` is never touched by `cc_applies`, consolidated runs are unaffected, and non-allocation rows are unaffected even if a caller mistakenly passed `cc_applies=False` for one. 76 tests total, all green.

## v2.76.1 — 2026-08-17

### Fixed: an unmapped or deleted-account row rendered as a silent zero

The root cause 2.76.0 already diagnosed in its own note below — "source rows bound to no accounts sum to zero, which renders every row at 0.000 in ~10ms" — was never actually fixed. A row with nothing bound was indistinguishable on screen from a row with genuine zero activity. On a consolidated run, several such rows together looked exactly like the reporting engine itself was broken.

Three ways a row ends up unbound, all now surfaced instead of silent:

- **Never mapped.** No Account Flag Mapping row exists for the flag at all. `flag_binding_meta` previously returned `{}` outright when the *report* had zero mapping rows, and simply omitted a flag with zero mapping rows even when other flags in the same report had some — either way, the row vanished from the response instead of reporting as unbound.
- **Mapping deleted.** The row was mapped, then every Account Flag Mapping row under it was removed (reassigned elsewhere, or deleted by mistake).
- **Account deleted.** A directly-bound account was removed from the chart of accounts. The mapping row still exists and still feeds the SQL `IN (...)`, it just can never match a GL entry again — the row quietly loses whatever that account used to contribute, with nothing on screen to say so.

`flag_binding_meta` now takes the report's row definitions and reports on every source row's flag, not only ones with a surviving mapping record, and adds `has_binding` and `missing_accounts`/`missing_count` so the three cases above are distinguishable. The Run screen shows a warning badge — not the faded, hover-only style used for the informational live-group badge — on any source row that resolves to zero accounts, and a smaller badge on a row that still resolves but is carrying dead account references.

Deliberately **not** changed: the SQL still includes dead account names in the `IN (...)` clause rather than silently dropping them. Dropping them changes which accounts a saved report reads without an edit to the report; surfacing the gap and leaving the fix to whoever owns the mapping is the safer half of this change to ship together with the visibility fix. `tests/test_flag_binding_meta.py` covers the three unbound paths and asserts the shape returned for "never mapped" and "report has zero mapping rows" is identical, so the frontend never needs to special-case which one happened.

## v2.76.0 — 2026-08-06

### Added: "Show only when a cost centre is selected", on any row

Re-added deliberately, with the tests that were missing the first time.

The case it exists for: with credit-back on, an allocation moves cost between cost centres and leaves the company total unchanged. Run consolidated, the allocation rows hide themselves and the report prints "Net Operating Income (Before Allocation)" and "Net income" as the same figure, with the allocation that explains the gap invisible between them. Arithmetically right, and it reads as a mistake.

Set the before-allocation row to *Only when a cost centre is selected*: one clean figure consolidated, the full walk when a cost centre is chosen.

**The default differs by kind, and that is the whole safety property.** Allocation rows default to `cost_center`, every other kind to `always`. An untouched report renders exactly as it did before upgrade. This shipped once with a shared default and blanked rows in reports nobody had edited — `tests/test_visibility.py` now asserts the untouched case for every row kind, consolidated and filtered.

The decision moved into `is_row_hidden()`, taking plain values so it runs without a site. Writing that test immediately found a second fault: a non-string `show_when` in a stored definition raised `TypeError` and would have taken down the entire report run rather than one row. Now falls back to the per-kind default.

Hidden rows still feed formulas; only the display is suppressed.

### Note on 2.73.0–2.75.1

The blank consolidated report seen on one site was **not** caused by this feature. A file-by-file audit against the working 2.72.0 build showed the P&L execution path byte-identical apart from comments. The cause was missing Account Flag Mapping records — source rows bound to no accounts sum to zero, which renders every row at 0.000 in ~10ms. 2.75.1 removed this feature on that mistaken diagnosis.

## v2.75.1 — 2026-08-06 — REGRESSION FIX, deploy immediately

### Fixed: rows vanished from consolidated runs

The visibility check that hides allocation rows on a consolidated run had been hoisted OUT of the allocation branch, so it evaluated for every row kind. Any row carrying `show_when='cost_center'` disappeared from a consolidated report.

Restored to the v2.65.3 structure: the check sits inside `kind == "allocation"` and nowhere else. Schema validation likewise only accepts `show_when` on allocation rows. Verified line-for-line against the original.

The Studio control that offered "Show" on non-allocation rows is removed — it wrote the value that triggered the fault.

**Affected builds: 2.74.0, 2.74.1 and 2.75.0.** 2.74.1 and 2.75.0 were byte-identical in this code; the 2.75.0 bump changed only the version string. Anyone on those three should move to 2.75.1.

**After deploying, check any report where a row was set to "Only when a cost centre is selected" on a non-allocation row.** The setting is now ignored rather than honoured, so those rows reappear consolidated. If a report was edited to rely on it, that edit needs revisiting — the underlying need (suppressing a duplicated before/after-allocation line) is real and will be addressed deliberately, with tests, rather than as an untested change.

## v2.75.0 — 2026-08-06

### Added: any row can be hidden when running consolidated

`show_when` was accepted on allocation rows only. It now applies to every row kind, editable from the row panel in Studio.

The case that needs it: with Credit Back on, an allocation moves cost between cost centres and leaves the company total unchanged. Run consolidated, the allocation rows hide themselves and a report prints "Net Operating Income (Before Allocation)" and "Net income" as the same figure, with the allocation that explains the difference invisible between them. That is arithmetically right and reads as a mistake.

Setting the before-allocation row to *Only when a cost centre is selected* gives one clean figure consolidated, and the full walk — before allocation, each pool, net income — when a single cost centre is chosen.

**Defaults differ by kind, deliberately.** Allocation rows keep defaulting to `cost_center`, every other kind to `always`. A shared default would blank out rows in every existing report on upgrade.

Hidden rows still feed formulas; only the display is suppressed. Suppression happens once in `execution.py`, so screen, Excel, CSV, PDF, Print and PNG all agree.

## v2.74.1 — 2026-08-06

### Fixed: "not configured yet" looked like "broken"

Three places where an unconfigured allocation feature reported itself as a failure.

**Row errors now name the row you can see.** `Allocation row 'alc_0yavc' must name an allocation rule` quoted an internal id the user never chose and cannot find in the editor. Errors now read `Allocation row 4 — "GMO recharge"` with the key kept in brackets for support. Applied to every row-level validation, not just allocation.

The allocation message also says what to do: pick a rule, or delete the row — and if the list is empty, that no rule exists yet and one must be created first.

**The Studio row editor warns when the rule list is empty.** An empty dropdown with no explanation reads as broken, and the save then failed with a 417 at the far end of the flow. The warning appears where it can be acted on, at the moment the row is added.

**The allocation empty state links to the new-rule form.** Rules are deliberately never seeded — a pool and its driver are specific to one company's cost structure, and a guessed default would put invented numbers into management accounts — but telling someone to "create one in the desk" without a way there is a dead end.

## v2.74.0 — 2026-08-06

### Added: exclude documents from the ledger

A **Documents** panel on every ledger tab. Exclude by document type (all credit notes) or by individual voucher number, and the opening balance, running balance, sub-totals and report total all recompute — the totals are the figures on screen, not the unfiltered ones.

**Opening balances are filtered too, deliberately.** An exclusion that only hit the window would leave closing = a real opening plus a filtered movement, a figure that describes nothing. Both ends filtered gives a coherent "as if these documents did not exist" ledger that foots against itself.

It does **not** foot against the account balance in ERPNext any more, and it cannot — that is inherent to removing documents, not a defect. The screen warns, and the exclusion list prints in the period line of every export. A statement that silently omits credit notes is the artefact that gets handed to an auditor and read as complete.

The document-type list is read from the window **before** exclusions are applied. Reading it off the filtered rows would have made every exclusion irreversible: the type you just hid would vanish from the control that hid it.

### Added: open the source document from the report

The voucher number is a link on screen, in HTML/Print/PDF, and as an Excel `HYPERLINK` formula. Exported links are absolute, so a workbook stays clickable off the machine that produced it — a relative `/app` path resolves against the reader's browser, not the site. CSV keeps plain text, since a CSV cell cannot carry a link.

### Added: columns from the source document, and a combined column

Pick any field from any document type in the window — including custom fields, which is where site-specific narration usually lives — and it becomes a ledger column. Sales Invoice `note` is the case that prompted this. Fields are discovered from live DocType meta, so nothing needs registering.

Fetching batches one query per document type, never per row, reusing the `_gl_descriptions` pattern this generalises. A quarter's ledger across a few doctypes would be unusable otherwise. A field that no longer exists degrades to a blank column rather than throwing.

**Combine into one column** joins any set of columns with a separator you choose, skipping blanks so an empty field leaves no dangling separator. Both kinds are ordinary column definitions, so all five export formats pick them up with no export-side change — special-casing them per writer is how the formats drift apart.

### Fixed: the Supplier tab offered a Customer filter

Both party filters rendered in every mode. On the Supplier tab the Customer filter could only ever return nothing — the tab has already fixed the subject to suppliers, and its accounts are payable control accounts no customer posts to. Each party ledger now shows only its own filter.

## v2.73.0 — 2026-08-06

### Changed: deferral no longer forces a separate return box

`target_box` was required and defaulted to `1.2`, which assumed every filer discloses government supplies on their own line. A second production filer does not: Digital Scan defers SWA supplies exactly as the law requires, then declares the released ones inside ordinary standard-rated sales.

Their filed Q1 2026 sales of 1,896,581.35 is 1,587,508.00 of ordinary revenue plus 309,073.35 of released 2025 SWA invoices, taxed as one line, with 429,166.66 base / 64,375.00 VAT still carried forward. Both legs reconcile to the riyal.

**Leaving the box blank now means "defer, but merge on release."** The rule's Return presentation field makes this an explicit choice rather than a blank field nobody would think to clear. The deferral is the tax treatment; the box is only presentation.

`sales_box` gained a `split` argument threaded through both the box totals and the drill. Without it, a merged filer's released supplies would route to `box1_2` while no 1.2 line was rendered — dropping them from the return entirely and understating the tax. That is the specific failure the new tests cover. 55 tests.

### Configuration note: two filers, two shapes

Scope by customer group suits a filer with many government customers. A filer with one is better served by a per-customer override, which carries the reason a group never could — and the reason is what an auditor asks for.

## v2.72.0 — 2026-08-06

### Added: link and tree pickers

Account, Customer, Customer Group and Sales Invoice fields on the VAT screens were free-text inputs — a typo produced a setting that silently resolved to nothing. They are now pickers.

Tree doctypes are navigable **and** searchable. A chart of accounts is best drilled when you know roughly where a thing lives and best searched when you know its name; forcing either one alone makes the other case tedious. Group nodes appear as branches you open, never as selections: an account that carries no balance cannot be a VAT control account, and picking one only produces a setting that resolves to nothing.

`link_options` is an **allow-list**, not a generic doctype browser — a whitelisted endpoint that reads any doctype by name is a data-exposure hole regardless of what the UI happens to ask it for. Only those four are reachable, each with its own field list and a read-permission check.

Swapped in for: the per-customer override, both ledger cross-check accounts, and the payment order's invoice. The payment order form also links the oldest deferred supply directly, since that is usually the one being ordered.

### Added: remove a false positive where you see it

Every account in the VAT control accounts list now carries a **Not VAT** action.

The heuristic matches on name, so a bank account called `Bank Saudi Hollandi - 010094309069 (IRSAA VAT)` and a supplier control called `C / A - IRSAA VAT Consultancy Co.` both resolved as VAT accounts. v2.70.1's type guard catches the structurally impossible ones, but not `Investment in VAT` or `Prepaid - Office Rent (Jeddah-VAT)`, where no safe rule distinguishes them from a real control account.

The action writes the existing `not_vat` classification tag, so it excludes **that one account** and does **not** switch the side to strict mode — a company can prune false positives one at a time rather than having to tag its whole chart in a single sitting. Tagging the genuine control accounts as Output/Input VAT remains the better end state, since it stops the guessing entirely.

## v2.71.0 — 2026-08-06

### Added: payment orders (أمر الدفع) as a recorded tax point

Under the Government Tenders and Procurement Law the payment order is itself a tax point: the supply enters the return of the quarter containing the order date, whether or not the money has arrived. Until now the only way to express this was a date field on Sales Invoice named on the rule, which nothing created and nothing validated.

**`Insight Payment Order`** records one properly — invoice, order date, the government's own order reference, and an optional amount. A record rather than a field because a contract milestone can carry several orders against one invoice, and because the reference is what ZATCA asks for when it queries why a supply was declared in a given quarter.

Recorded from **VAT Settings → Payment orders**, with the deferred population offered as suggestions so the question a preparer actually has — which supplies are still outside the return — is answered where the order is entered.

**An order with no amount covers the invoice in full**, which is the ordinary case and one nobody should have to key a figure for. Amounts are for part orders only, and a part-ordered invoice is flagged for a decision rather than released: releasing the whole supply on a part order would declare tax the government has not yet ordered paid. Part orders that together cover the invoice do release it, dated from the earliest.

Validation refuses an order against an unsubmitted invoice, against another company's invoice, dated before the invoice itself, or that would take the orders against one invoice past its own total — an over-order is usually a duplicate, and a duplicate silently turns a part order into a full one.

**`order_only` no longer falls back to payment receipt.** That hedge existed because no field was configured; now that there is a place to record orders, falling back would declare a supply in the wrong quarter. An unreleased invoice at least shows in the register as carried forward, whereas a silent basis switch shows nowhere.

Recording an order under a `receipt_only` rule changes nothing, so `save_payment_order` reports that back and the screen says so rather than accepting it quietly — otherwise someone comes away believing they have moved a supply into a quarter.

Sites already carrying a date field on the invoice keep working; the records take precedence, the field is the fallback. 51 tests.

## v2.70.1 — 2026-08-06

### Fixed: bank accounts were being counted as input VAT

**This can change filed figures. Re-check any open period before submitting.**

`_vat_accounts` matched any account whose name contained "vat", filtered only by root type. On a live IRSAA chart that pulled in:

- `11102009 Bank Saudi Hollandi - 010094309069 (IRSAA VAT)` — a bank account, Asset, counted as **input VAT**
- `11102013 Bank Saudi Fransi - 51389901309(IT VAT)` — likewise
- `23302003 C/A - IRSAA VAT Consultancy Co.` — a supplier control account, Liability, counted as **output VAT**
- `Excise 100%` / `Excise 50%` — a different tax entirely

Those accounts feed `_non_invoice_vat`, so every payment through those banks was landing in box 7. Root type could never have caught it: a bank is an Asset like input VAT, and a supplier control is a Liability like output VAT.

`_NEVER_VAT_TYPES` now excludes account types a VAT control account structurally cannot be — Bank, Cash, Receivable, Payable, Stock, Fixed Asset and similar — before any name matching, and `_NOT_VAT` excludes excise.

This is a guard, not a solution. Tagging the correct accounts in Classification switches the side to strict mode and stops the guessing entirely, which is what the VAT Settings screen now says in place on any side still running on heuristics.

### Fixed: primary buttons were invisible outside their own workspace

`.studio-run` builds its background from `--s-violet`, which is defined only on `.studio`. Used anywhere else the gradient is invalid, so the browser drops the **whole** `background` declaration — leaving white text on white rather than merely an off-palette button. `.fh-setup-btn` has the same problem differently: it is white-on-translucent, drawn for `.fh`'s dark banner.

Both were borrowed by the new VAT Settings and Classification tabs, and `.studio-run` is also used by ClassificationStudio's Save button, which renders in a modal over `.fh` and now as a tab under neither — so that has been affected too, not just the new screens.

Fallbacks were added so `.studio-run` and `.studio-ghost` stay legible anywhere. The new workspaces use `.vs-btn`, which inverts `--text` against `--surface`: those two contrast by definition in every theme, which is the one pairing guaranteed to stay readable whatever palette is active.

## v2.70.0 — 2026-08-06

### Added: VAT Settings, under Compliance

One screen for everything governing how a return is produced — VAT control accounts, government deferral rules, and the per-voucher adjustments behind a filed figure.

**It owns no configuration of its own.** VAT accounts are still resolved from Classification tags, deferral from `Insight GTPL Rule`, per-voucher overrides from `Insight VAT Adjustment`. Introducing a second place to set the same thing would guarantee the two eventually disagree, with no way afterwards to tell which produced a filed number.

What was actually missing was visibility:

- **VAT control accounts** now show *which* accounts resolved and, more importantly, **whether the engine is obeying tags or guessing**. Tagging any account on a side switches it to strict mode; untagged, the resolution is a name-and-type heuristic. Nothing previously said which was in force, so a company running entirely on guesswork looked identical to one that had been configured.
- **GTPL rules** are editable here rather than only in the Desk, with the rule currently *in force* marked — the same resolution the engine performs, shown instead of left to be inferred from a list sorted by date. Editing a rule that has already governed a filed quarter carries a warning, because that silently restates it; adding a later-dated rule is offered as the alternative. Rules deactivate rather than delete, since a deleted rule takes the record of what governed a filed quarter with it.
- **Period adjustments** are listed with their reasons in full, hand-keyed and engine-written alike. The reason is what an auditor reads.

### Correction

The plan this work started from said Classification "won't serve VAT account selection" and proposed a separate VAT-accounts setting. That was wrong: `_vat_accounts` has resolved `output_vat` / `input_vat` tags with a strict mode since v2.26.0. Building the proposed setting would have duplicated a working mechanism. The screen surfaces it instead.

`Workspace` gained `'vat_settings'`. Frontend rebuilt. 42 tests.

## v2.69.1 — 2026-08-06

### Verified against all four filed 2025 returns

The engine now reproduces IRSAA's box 1.2 for every quarter of 2025:

| Quarter | Amount | Adjustment | VAT |
|---|---|---|---|
| Q1 | 5,533,442.53 | 0 | 830,016.38 |
| Q2 | 5,390,429.00 | 1,177,115.00 | 631,997.10 |
| Q3 | — box absent from the return — | | |
| Q4 | 7,379,742.26 | 1,740,443.00 | 845,894.89 |

**Q3 is the case that rules out a fixed lag.** It raised 11,108,063.26 of government supplies (VAT 1,666,209.49) and declared none of them; the filed return answers the GTPL question لا and carries no box 1.2 at all. A one-quarter offset would have forced Q2's population into Q3 and Q3's into Q4 in equal measure, and neither happened. Q4 then released 7,379,742.26 while deferring a further 3,155,252.11 — the pool does not drain in order.

Both are now regression tests, along with the closing deferred balance at 31-12-2025: three vouchers, base 8,624,016.13, VAT 1,293,602.42, matching the workbook. 42 tests.

The Q4 test also caught a distinction worth stating: invoices raised inside the period and unpaid are `deferred`, while those carried from earlier are `still_deferred`. The register shows them separately; the closing balance is the sum of both.

## v2.69.0 — 2026-08-06

### Added: Classification is a workspace, not a button (step 4 of 4)

Account Classification now has its own tab under **Performance**, beside Financial Health. It was reachable only through a 🏷 button inside Financial Health, which understated it: the tag it sets is read by Financial Health, the Cash Flow statement and the Zakat base alike, so living inside one of its three consumers made it look like a setting belonging to that screen.

**The button stays.** Someone who has just seen a wrong COGS figure wants to fix it without leaving the page, and removing that path to tidy the navigation would cost more than the tab gains.

One component serves both, via an `embedded` prop that drops the modal chrome. Forking it would have left two copies of the tagging rules to keep in step — and the tag is what three separate reports read.

The tab reaches existing sites without a migration: `mergeMenu` already appends any catalog tab absent from a saved menu into its default section. Admins who have rearranged their nav keep their arrangement and gain the tab.

### Added: ledger cross-check on the deferral register

`output_vat_account` and `deferred_vat_account` were declared on the GTPL rule in v2.66.0 and read by nothing — a field whose description implies behaviour it does not have is worse than no field. They now drive a cross-check block: the period movement on each named account, printed against the register's carried-forward VAT.

This is the pull an accountant otherwise does by hand to satisfy themselves the VAT account agrees with what the return declares. It reports and does not reconcile away: a gap is information, and nothing here can know which of the two figures is the wrong one. Naming no accounts means the block is absent rather than showing zeros that look like a passing check.

### Notes

`Workspace` gained `'classification'`; the typecheck gate caught the omission before the build produced anything. Frontend rebuilt — `public/insight/assets` and `www/insight.html` are regenerated. 35 tests.

## v2.68.0 — 2026-08-06

### Added: Box 1.2 on the VAT return itself (step 3 of 4)

Standard-rated sales to government entities now split onto their own line, between boxes 1 and 2, matching the ZATCA form's **المبيعات للجهات الحكومية الخاضعة بالنسبة الاساسية (١٥٪)**.

The line appears **only when a GTPL rule is in force**. Without one the return keeps its previous shape exactly, so nothing changes for a company with no government supplies. Its box *number* comes from the rule rather than a constant: the number that was correct when a quarter was filed is the number it should still show when that quarter is re-run.

**Only box 1 reroutes.** The ZATCA line is standard-rated government sales, so a zero-rated or exported supply to a ministry stays in its own box.

**Which invoices, and which box, are separate questions.** The period adjustments decide which invoices fall in the return; the rule decides where they land. Keeping those apart means the deferral engine and the box split can each be changed without disturbing the other.

`vat_return` gained a `gtpl` block naming the rule, box, basis and customer count in force, so the UI can show what governed the split.

### Fixed: the PDF export would have printed a return that did not foot

`VatReturn.tsx` built its PDF from a hardcoded `[1, 2, 3, 4, 5]` while box 6 summed whatever lines the API returned. With Box 1.2 live the printed return would have omitted a line that the total still counted — an error invisible on screen, since the on-screen table was already data-driven, and one nobody would find until ZATCA did. The PDF now iterates the returned lines and takes each label from the API.

`box` is typed `number | string` end to end, and the drill resolves the government box by the rule's number rather than by string-prefixing it, since the internal key is fixed while the printed number is not.

### Changed: box routing is one function, not two

`sales_box` lives in the decision core and is called by both the box totals and the drill behind them. They were briefly two independent expressions; if those ever diverge the drill stops reconciling with the figure it exists to explain, and both screens still render correctly. 35 tests.

### Housekeeping

`utils/gtpl_core.py` and `api/gtpl.py` were re-indented to spaces to match the rest of `api/` and `utils/`; doctype controllers stay on tabs like their neighbours. Frontend rebuilt — `public/insight/assets` and `www/insight.html` are regenerated, so no separate build step is needed on deploy.

### Not yet included

Step 4: promoting Classification out of its button.

## v2.67.0 — 2026-08-06

### Added: GTPL deferral register + apply step (step 2 of 4)

**`gtpl_register`** is a new Export Pack sheet type. It sections the government population rather than listing it flat, because the three groups answer different questions and sum differently:

| Section | Feeds |
|---|---|
| Declared in this return | the box **Amount** |
| Adjustments — credit notes issued this period | the box **Adjustment** |
| Carried forward — not yet due | neither, but must reconcile |
| Needs a decision before filing | part-paid and ungrouped supplies |

It closes with the reconciliation the accountant's coloured footer was doing by hand — Amount, Adjustment, base, VAT — reusing the existing green/red register fills rather than inventing a palette.

**VAT is shown twice on purpose.** `vat` is summed off the invoices; `implied_vat` is the base at 15%. They diverge when invoices carry rounding or a non-standard rate has crept into a government supply, and the register prints the difference instead of quietly picking one. That difference is the thing a preparer needs before signing.

**`gtpl_preview`** returns the plan read-only. **`apply_gtpl_adjustments`** writes it out as `Insight VAT Adjustment` rows, so the whole existing pipeline — box totals, drill-down, pack reconciliation — consumes it with no further wiring. Applying is a deliberate act, not a side effect of opening a report: a hand-written adjustment is never overwritten, and part-paid or unknown-scope supplies are never written at all.

### Payments come from Journal Entries too

`_allocations` reads Payment Entry References **and** Journal Entry Accounts. A receipt booked as a JE against the receivable is as much a payment as one booked as a Payment Entry, and triggers the tax point identically. Counting only Payment Entries would have left JE-settled government invoices deferred indefinitely — IRSAA's own Q1 settlement ran through `ACC-JV-2025-00945-1`, so this is not a hypothetical route.

Government invoices are fetched with **no lower date bound**. A deferral has no statutory expiry; an invoice raised three years ago and settled this quarter belongs in this quarter's return, so a lookback window would drop exactly the supplies the feature exists to catch. The population stays small because it is restricted to government customers.

### Changed: the decision core moved to `utils/gtpl_core.py`

v2.66.0 claimed the core carried no frappe import and then imported frappe in the same file — the test suite caught it on the first run after the wrappers landed. Core and database layer are now separate modules, which is what made the claim true rather than aspirational. `api/gtpl.py` re-exports the core names, so nothing else changes.

`box_figures` moved into the core with the rest. It produces a figure that gets filed, so a spreadsheet renderer was the wrong place for it; it is now covered by tests against IRSAA's filed Q2 return. 30 tests, no frappe import required.

### Not yet included

Steps 3–4: Box 1.2 as a line on the VAT return itself, and promoting Classification out of its button.

## v2.66.0 — 2026-08-06

### Added: GTPL government VAT deferral — rules engine (step 1 of 4)

Output VAT on supplies to government entities under the Government Tenders and Procurement Law falls due when the supply is **paid**, not when it is invoiced. Until now Insight handled this through `Insight VAT Adjustment` — one hand-keyed Include/Exclude per invoice per quarter. This release adds the rule engine that derives those adjustments.

**`Insight GTPL Rule`** is dated, not a Single. The rule governing a period is the newest active rule effective on or before that period's end, so re-running a return filed two years ago resolves the rule that was in force then. Superseding by adding a later-dated rule — rather than editing in place — is what keeps a filed quarter reproducible after ZATCA changes its guidance. `target_box` is a field for the same reason; the return has been renumbered before.

Scope is a customer-group list plus per-customer overrides. Overrides win in **both** directions, and the negative direction is the one that matters: a sovereign fund can sit in an otherwise-governmental group while being invoiced commercially, and treating it as governmental defers VAT that was genuinely due.

**Release is derived from payment allocations, never from `outstanding_amount`.** Outstanding tells you what is unpaid today, not what was unpaid at the end of a quarter being re-filed.

**A credit note releases the invoice it cancels.** A cancelled supply will never be paid, so a payment-based trigger would defer it forever — undeclared indefinitely while its credit note reduced tax never declared. Under the three-column layout the resolution is disclosed gross: invoice into Amount, credit note into Adjustment, netting to nil VAT.

**Part-paid supplies are flagged, never auto-adjusted.** A tax return must not silently guess.

### Scope resolution: ungrouped customers, nested groups

A customer with a blank Customer Group now resolves to `scope_unknown`, not `not_government`. The figures are unchanged — an ungrouped customer is still left alone — but unknown scope and out of scope are different facts. A government customer that was never grouped would otherwise have its VAT declared a quarter early and appear nowhere in the output. `plan_period` returns `ungrouped_customers` so the preparer can resolve them, by group or by override.

Group membership walks the ancestry rather than testing the leaf. IRSAA's `Government` group is flat today; ERPNext customer groups are a nested set, and a flat test would silently stop deferring the day someone adds `Ministries` beneath it.

### Verified against filed returns

`tests/test_gtpl.py` reproduces IRSAA's filed Q1 and Q2 2025 Box 1.2 from invoices and payments alone — Amount 5,390,429.00, Adjustment 1,177,115.00, VAT 631,997.10 — and asserts that an invoice released in Q2 is not pulled into Q3. That last test exists because a manual trace of these two quarters initially looked like a double declaration; it was not, but nothing in the system could have shown that. 23 tests, no frappe import required.

### Fixed: `vat.py` raised NameError instead of its own error messages

`vat.py` called `_()` eight times without `from frappe import _`. Every occurrence is on an error path — `save_vat_adjustment` with no reason, permission denials, `clear_vat_adjustment` — so users hit `NameError: name '_' is not defined` in place of the intended message. Invisible to happy-path testing.

### Not yet included

Steps 2–4: the `gtpl_register` export sheet, Box 1.2 on the VAT return itself, and promoting Classification out of its button. The engine proposes `Insight VAT Adjustment` rows; nothing consumes them automatically yet.

## v2.65.3 — 2026-08-05

### Fixed: P&L by period returned 500 — KeyError: 'from'

`_pnl_period_slices` returns **column** definitions, which carry `key`, `label`, `months` and `kind`. The `from` and `to` dates existed only on the internal month list used to build them. The caller then iterated the columns expecting those dates, so Granularity failed on every run.

Two changes: month columns now carry their own `from`/`to`, and the caller builds its month set explicitly rather than filtering the requested columns — so the months the engine runs no longer depend on which columns were asked for.

`granularity="total"` is now an alias for a single Total column. It previously fell through to the monthly default and would have returned twelve columns to a caller asking for one.

### Why it shipped

The column builder was tested in isolation and the layout verified, but `run_pnl_statement_periods` itself was never executed — the mismatch was between two functions, which is exactly what testing one of them cannot find. It is now exercised end to end against a stubbed engine, checking that:

- quarters and halves derive from monthly figures and tie to the total (6 × 40 = 240 in every combination);
- the engine runs once per calendar month regardless of how many columns are requested — six runs whether the report asks for 3 columns or 10;
- a part-month range calls the engine with clamped dates (`2026-02-15 → 2026-02-28`, then whole months, then `2026-04-01 → 2026-04-20`).

## v2.65.2 — 2026-08-05

Audit of Reports and the General Ledger. One significant finding.

### Every report read endpoint was callable by any logged-in user

`@frappe.whitelist()` requires a login, not a role. None of the read endpoints checked one, so **any authenticated user — including Website and portal users, customers and suppliers with a portal login — could call them directly** and receive the data:

```
/api/method/neotec_insight.neotec_insight.api.report.general_ledger
    ?company=…&from_date=…&to_date=…
```

That returns the complete general ledger. The same applied to the P&L Statement, Balance Sheet, Trial Balance, the report runner, dimension pivots, the liquidity and P&L hierarchy views, and the AI financial snapshot — sixteen endpoints in all.

A `_require_read()` guard now tests `read` permission on **GL Entry**. That is the right test rather than a new permission model: ERPNext already restricts GL Entry to the accounts roles, so the guard inherits whatever each site has configured.

`export_configuration` — which bundles every report definition, account mapping, budget and dashboard into a portable file — now requires System Manager, matching `import_configuration`, which already did.

### The GL query itself is clean

Every value in the General Ledger query is bound. Only fixed column names are interpolated, and the party filter builds numbered placeholders with the values bound separately. No user input reaches raw SQL.

Also verified across the app: all seventeen f-string SQL sites are literal ternaries, whitelist-validated field names, placeholder counts, or internal constants. `pfield`/`sfield` in the dimension pivot are checked against a whitelist and rejected before interpolation.

### Corrections to my own audit

- I briefly flagged `import_configuration` as unguarded. It is not — `frappe.only_for("System Manager")` is its first line. The earlier scan was right to pass it.
- The guard insertion initially landed on `allocation.save_grid`, `allocation.list_report_rows` and `reconcile.set_print_header`. Requiring ledger access to save head counts or set a print header would have blocked users who legitimately do neither, and all three already carry their own guard. Removed.

## v2.65.1 — 2026-08-05

A full audit ahead of production use. Findings in order of severity.

### Security — 17 whitelisted endpoints bypassed permission checks

Frappe enforces permissions inside `doc.save()`, but these endpoints used `ignore_permissions=True`, `frappe.db.set_value` or raw `UPDATE`/`DELETE` SQL, all of which skip that check. Whitelisted and unguarded, they were callable directly over `/api/method/...` by **any authenticated user**, including a read-only one:

- Report definitions — `save_report` (report and studio), `import_report_structure_from_excel`, `report_integrity`
- Account mappings — `save_account_mapping`, `delete_account_mapping`, `set_account_flag`, `bulk_set_account_flags`
- Budgets — `create_budget_book`, `update_budget_book`, `delete_budget_book`, `save_budget_cells`, `derive_budget_cells`, `rollup_to_total`
- Dashboards — `save_dashboard`, `delete_dashboard`
- Bank — `read_slip`, `find_matches`

A `_require_write(doctype)` guard now restores the check each bypass removed. Verified: no whitelisted endpoint bypasses permissions without a guard.

### Regression I introduced in 2.65.0

Removing the duplicate `saveAccountMapping` fixed the Map tab but broke the Coverage panel in RunTab, which used the positional form. Both now use the object form. It reached the build because I regenerated the type-check baseline *after* making the change, so my own new error was recorded as known — the baseline must be regenerated only from a clean tree.

### The type check now works, and is small enough to read

- The baseline compared line numbers, so inserting a line made every error below it look new. Fixed, then broken again by `uniq -c` prefixing counts and destroying the sort order `comm` needs. Both corrected.
- Known errors reduced **48 → 10**, by fixing rather than recording: 11 duplicate translation keys removed (2 of which had conflicting Arabic — the later silently won), the React 19 `JSX` namespace, and several types that did not declare fields the backend genuinely returns (`filters.company`, `filters.company_currency`, trial balance `currency`, `currency.rate_missing`, `PeriodGroup.key`, drill `supplier`/`customer`).
- `RowEditor` destructured `onRenameKey` without declaring it — harmless at runtime, but it is exactly how a caller and callee drift apart unnoticed.

The remaining 10 are all the multi-select dimension filter widening (`Record<string, string>` vs `string | string[]`) and one React ref variance. None affect runtime.

### Checked and clean

All Python compiles. No whitelisted endpoint left bypassing permissions. Duplicate object keys across the frontend re-examined — the remainder are separate interfaces legitimately reusing field names, not overriding definitions.

## v2.65.0 — 2026-08-04

### Granularity on the Profit & Loss Statement

The native P&L Statement produced one column for the whole date range. It now takes the same **Granularity** selector the Consolidated P&L has — Monthly, Quarterly, Half-yearly, YTD and the combinations — and splits the same accounts into period columns. *Single column (whole period)* remains the default, so nothing changes unless it is asked for.

- **Columns interleave the way a statement is read**: `Jan Feb Mar Q1 Apr May Jun Q2 H1 Total`, not every month followed by every quarter.
- **One query per month, everything else by addition.** P&L figures are flows, so a quarter is the sum of its months. Running the engine per *column* would have meant up to twenty-eight runs for Monthly + Quarterly + Half-yearly across a year; this is twelve at worst regardless of the combination.
- **Part months are kept part.** A report from 15 February to 20 April gives a part-month first and last column rather than silently widening to whole months.
- Accounts are the union across months, in the first month's tree order, so an account that only transacts in December still appears in its proper place.
- A **Total** column always closes the report. Columns that do not add to the period figure invite the reader to add them up by hand.
- Excel, CSV, PDF, Print and Image carry the same columns, switching to landscape past four of them.

### Fixed: `saveAccountMapping` was declared twice

`api.ts` defined it once taking an object and again taking positional arguments. In an object literal the later wins, so the positional version was the live one — and the Map tab, which calls it with an object, was sending the whole object as `report` and `undefined` for account and flag. Adding a flag from that tab could not have worked, and `is_group_binding` and `dimension_filters` were being dropped.

The duplicate is removed and the object form kept. Found by the type check added in 2.64.2, which is what it is for.

### The baseline no longer moves when lines do

The first version of `typecheck-baseline.txt` recorded `file(line)`, so inserting a line above an existing error made every error below it look new — noise that would have got the check ignored again. It now records file and error code without line numbers.

While fixing that, the P&L argument types were widened from `string` to `string | string[]` to match what the multi-select dimension filters actually pass. Known type errors are down from 48 to 23, by correcting them rather than recording them.

## v2.64.3 — 2026-08-03

### Head count counts Active employees only

Capture excluded people on `relieving_date` alone, so an employee marked **Inactive** with no relieving date — Sarah Al-Sodairy, HR-EMP-00003 — was still being counted in every month of the year. New **Count Statuses** setting on the rule, defaulting to `Active`.

The dated case is deliberately unchanged: **an employee with a relieving date still counts in every month up to the date they left**, whatever their status says today. Filtering purely on current status would have made a past month move the day someone leaves, which is the retroactive-drift problem this feature exists to avoid.

Where there is no relieving date and the status is not counted, there is nothing to say when the person stopped. Counting them inflates every month; dropping them quietly hides a data gap. They are excluded **and listed** — with a link to each record — so a relieving date can be added, after which they count correctly up to it.

The pre-flight panel no longer reports "the denominator is complete" when records have been excluded this way.

### The People tab was already correct

Checked, since the same fault would matter more there: every Employee query in `cfo.py` already filters `status = "Active"`. Only the allocation capture was wrong.

### Note on the 24% you are seeing

The pre-flight is reporting 38–39 employees with no cost centre against ~160 counted. That is not a bug in the count — it is `payroll_cost_center` being unset on those records, mostly in NII and Sales. Until they are assigned or a department mapping is filled in, every other cost centre carries about a quarter more than its true share.

## v2.64.2 — 2026-08-03

### Fixed: clicking a driver figure crashed the Allocation report

`ReferenceError: setEvidence is not defined`. The click handler that opens the evidence viewer was written into `AllocReport`, but the state it sets lives in `AllocationApp` — a different component. The handler is now passed in as a prop.

Also fixed: `allocation` was never added to the `Workspace` union when the tab was introduced, and a cell object literal specified `driver` and `amount` twice.

### The check that should have caught this was broken

This shipped because the verification step was

```
npx tsc --noEmit | grep -iE "alloc|capture" || echo CLEAN
```

and typescript was not installed at that moment. `tsc` produced no output, `grep` matched nothing, and the `||` branch printed **CLEAN**. A check whose failure mode is indistinguishable from success is worse than no check, because it buys false confidence. TypeScript had in fact reported the error all along.

Replaced with `scripts/typecheck.sh`, which:

- **fails if `tsc` is missing** rather than reporting success;
- compares against a **committed baseline** of the 48 type errors this codebase already carried, so a new one stands out instead of being lost among the old ones — hand-listing exceptions was what let this through, since the filter was narrower than the problem;
- **runs as part of `npm run build`**, so it cannot be skipped by accident.

Running it against the current tree surfaced the `Workspace` omission above, which had been latent since 2.58.

## v2.64.1 — 2026-08-03

### Only assigned leads count, dated by assignment

A lead nobody has been given is a record, not a workload — it should not draw a share of the cost of chasing leads. And the month that matters is when it was handed to someone, not when it was typed in.

- **Count assigned leads only**, on by default. Assignment means a **ToDo** record against the lead. `lead_owner` is not a substitute: it defaults to whoever created the lead, so on this site nearly every lead has one whether or not anyone was ever given it.
- **`assignment` is the default date**, resolved from ToDo. Note this is `ToDo.creation`, when the assignment was made — not `ToDo.date`, which is the due date on it and would place leads in the wrong month entirely.
- **The earliest assignment wins.** Re-assigning a lead in June must not drag it out of the April it entered the pipeline in — the same principle that stops a September transfer rewriting July's head count.
- Cancelled ToDos are ignored.
- Leads skipped for having no assignment are counted and reported, so a low month reads as "nobody was given these" rather than as missing data.
- The evidence viewer and its export switch to lead columns — assigned to, assigned on, status — when the rule is lead-based.

### Verified

Against a fixture where one lead is created in March, assigned in April and reassigned in June: it counts in April only, never in March or June. A lead with no assignment is skipped and reported. A lead assigned but with no business line is surfaced as having no cost centre rather than dropped. Counting everything by creation date, the old behaviour, gives a visibly different answer for the same data.

## v2.64.0 — 2026-08-03

### Lead count captured from CRM

`Lead.business_line` is a **Link to Cost Center** on this site, so no mapping and no inference are needed — the lead already names the cost centre it belongs to, and `business_division` is fetched from it, which is why those values already read as allocation columns.

- **Which date counts is configured, not assumed.** A lead received in March and qualified in May belongs to different months under different rules, and that moves real money between cost centres. The rule chooses from `custom_creat_date` (default), `creation`, `date`, `qualified_on` or `won_or_lost_date`, falling back to `creation` where the chosen field is empty on older records.
- Status exclusions and a disabled-lead switch, both off by default so nothing is silently omitted.
- **Business Lead Unit** support: when that child table is filled, a lead can optionally be counted once per unit rather than once on its business line. Off by default, because it changes the denominator.
- The date window is filtered in Python rather than SQL, since filtering on a nullable custom field would drop exactly the records whose date is unset instead of falling back.

### Months already entered by hand are protected

The real risk with turning capture on is not that it fails, it is that it succeeds and disagrees. January to June hold values typed in against the workbook and already reported; a count that differs would rewrite figures that have been used.

The capture preview now detects **manual months that are not yet frozen** and offers to lock them before anything runs. Frozen months are compared rather than proposed: a difference is reported as drift and nothing is written. That turns "the numbers might change under me" into "here is where the CRM disagrees with what was counted", which is useful rather than dangerous.

Verified: with six manual months frozen and two of them disagreeing, the capture reports both differences and writes nothing.

## v2.63.1 — 2026-08-03

### Employees without a cost centre are now a worklist, not a footnote

2.63.0 named them inside the capture preview, truncated to six, with no way to act on the list. That is not enough to work from, and this is the quietest failure in the whole feature: an unassigned employee raises no error, produces no mismatch, and the column total still ties to the pool exactly. They just leave the denominator, and every remaining cost centre takes a larger share.

- **Checked on load**, not only when a capture is opened. A banner appears on both views the moment the rule uses head count, so the problem is visible before the report is trusted.
- **Full list** with name, department, designation, joining date and which months each is missing from. Each name links straight to the Employee record.
- **Export** for whoever is fixing them.
- **Impact quantified.** With 3 of 40 people unassigned, every cost centre is carrying about 8% more than its true share — so the panel says that, rather than leaving "3 unassigned" to be judged.
- **Per-month table** showing counted, missing and overstatement, since the problem often affects only part of the year.
- The panel also says which resolution the rule uses, and points out when a rule is set to use a department mapping whose table is empty.

## v2.63.0 — 2026-08-03

### Head count captured from Employee records, with the evidence kept

**Point in time, not "active today".** The People tab counts `status = "Active"`, which answers only about the present — re-run it in December and every past month gets December's answer. Capture works from `date_of_joining` and `relieving_date`, so an employee counts in a month if they had joined by then and had not yet left. That is what makes 12 become 11 in March.

**Transfers replayed backwards.** `payroll_cost_center` holds one current value with no history, so a transfer in September would, on a naive recount, appear to have applied all year — silently rewriting July. Employee Transfer records carry a transfer date, so they are replayed to recover the cost centre as it stood. A month rebuilt this way is labelled *reconstructed*, distinct from one captured at the time.

**Cost centre resolution** reads `Employee.payroll_cost_center`, falling back to a Department → Cost Centre mapping table on the rule.

### Evidence that reconciles

Each captured cell stores the employees behind it — id, name, department, designation, joining and leaving dates — snapshotted at capture time. Click any driver figure in the report to see the list.

Snapshotted rather than re-queried on purpose: a list rebuilt at viewing time would omit a since-deleted employee and stop adding up to the number it exists to support, which is precisely when someone is checking it. The viewer states plainly whether the list reconciles to the stored value, and says so loudly when it does not.

Manual entries have no list, and say so — who typed the value and when, rather than an empty table implying missing data.

### Nothing is written without review

Capture shows a preview first: per month and cost centre, what is stored, what was counted, the difference, and what it intends to do. Frozen months are compared rather than proposed. Manual overrides are listed as deliberately kept.

**Unassigned employees are named, not dropped.** Someone with no cost centre does not error — they simply leave the denominator, and every other cost centre quietly takes a larger share. The preview names them.

**Freezing** closes a month: later captures report drift against it instead of rewriting it. A transfer in September is a September event, not a correction to July.

### Verified

Against a fixture with a joiner, a leaver, an unassigned employee and a department fallback: the leaver is counted through March and gone from April, the joiner is absent in March and present in April, the unassigned employee is surfaced by name, the department mapping resolves, and the evidence list length equals the stored count for every cost centre in every month.

### Migration

`bench --site <site> migrate`. Set **Driver Source** to `employee_headcount` on the rule, check **Cost Centre From**, and fill the department mapping if `payroll_cost_center` is not populated on your Employee records.

## v2.62.2 — 2026-08-03

### The P&L allocation row was a month late, with a blank January

The same fiscal-versus-calendar month confusion fixed in 2.62.0 for the pool, now fixed on the other side. The report engine addresses rows by **0-based fiscal-year index**; allocation entries are stored against real dates and are keyed by **calendar month**. The row fed fiscal indices straight into the allocation lookup, so index 0 asked for "month 0" — which never exists, hence the empty January — and every later index landed one month behind.

Both bases are now translated explicitly, carrying the calendar *year* along with the month. For a January-start company the two differ by one; for an April-start company they differ by three and cross a year boundary, so a fiscal year straddling two calendar years is computed from both and merged back onto the index the report asked for.

### Consolidated runs show the pool, not zero

With credit-back on, the charges and the credit net to zero — correct for the company total, but a row reading zero says "no allocation happened". Run without a cost centre, the row now shows the pool being spread. With a cost centre it shows that centre's share, as before.

## v2.62.1 — 2026-08-03

### Allocation rows can be saved

`ALLOWED_ROW_KINDS` in the definition schema validator still read `{section, source, formula}`. The engine understood `allocation`, the Rows editor could create it, and then `validate()` rejected the whole report on save. I added the kind in three places and missed the fourth.

The validator now accepts it and checks it properly: an allocation row must name a rule, and its sign and visibility must be valid values.

### Allocation rows show only for a selected cost centre

New **Show** setting on the row, defaulting to *Only when a cost centre is selected*.

Run consolidated, an allocation row would display the whole pool beside expenses that already contain it — which reads as a real charge and double-counts to anyone scanning the column. The row is now hidden unless the report is run for a single cost centre.

The value still lands in the formula context either way, so a formula referencing the row keeps working consolidated; only the display is suppressed. *Always* is available for anyone who wants the old behaviour.

## v2.62.0 — 2026-08-03

Two bugs, both visible on the first real run.

### The pool was reading one month late

January's allocation was spread from February's expense, and so on down the year. `_fetch_monthly_for_accounts` returns figures keyed **0-based, in fiscal-year order** — 0 is the first month of the company's fiscal year, not January. The allocation asked for months 1..12 and read them as calendar months, so every figure landed one slot early.

Fixed on both sides: the report is now run for fiscal months 0..11, and each index is translated to a calendar month through `calendar_month_for_fy_month`, which respects the company's fiscal year start. For a January-start company that is index + 1; for an April-start one it is not, and the old code would have been wrong by three months rather than one.

The June figure of 40,365 was the same fault — that was July's partial month pulled back into June.

### A month with no pool no longer allocates

A direct amount entered for the whole year charged every month regardless of whether anything had been spent: 45,000 to Main in each of July–December against a pool of zero, a matching negative credit, and a 270,000 "unallocated remainder" that was pure artefact rather than a real gap.

You cannot spread a pool that does not exist. Months with no pool now allocate nothing and are marked *no pool* in the report, so an empty future month reads as empty rather than as an error.

### Verified

With the real P&L figures: January's pool is 192,064, every month ties to its pool, July–December are clean, and the year-to-date residual is 0.04 — rounding, not drift.

## v2.61.0 — 2026-08-03

### Allocation rows can be added from the Rows editor

The engine has understood `kind: allocation` since 2.58, but the Rows editor only ever offered section, source and formula — so the row could not be created without hand-editing `definition_json`. That gap is closed.

- **+ Allocation** button alongside the existing three.
- The editor picks an Allocation Rule from a dropdown and shows what it resolves to — source report, row and cost centre, and the driver it spreads on — so a misconfigured rule is visible at the point of use rather than at run time.
- Sign selector, matching source rows.
- `RowKind` and `DefinitionRow` extended; the row behaves like a source row everywhere else, so formulas reference it by key with no special syntax.

## v2.60.2 — 2026-08-03

### The report that feeds the pool is the report that carries the allocation

Reading the pool runs the source report. That report is also where the allocation rows live, so evaluating it evaluates them, and each one reads the pool again — unbounded recursion until the worker dies. Adding a `kind: allocation` row to the same report the pool is read from would have hung the site.

A guard now tracks pool reads in flight. While one is running, allocation rows evaluate to zero.

That is not only the crash fix, it is the correct accounting: the pool is the cost centre's expense **before** any allocation. Allocating a figure that already contains allocations is circular by definition, so the pool must be read pre-allocation — which is exactly what the guard produces.

Simulated both ways: without the guard the call stack blows at depth 51 and keeps going; with it, depth 1.

## v2.60.1 — 2026-08-02

### You can take a row off a table again

Adding a cost centre to the wrong table left no way back. The hint said to clear every value in the row, which does not work and was never going to: **a zero head count is a real value** — it has to stay in the table and contribute a zero share — so there is no set of cell values that means "gone". A row of blanks was equally stuck, since there was nothing to clear.

- **×** removes a cost centre from the rule. **⇄** moves it to the other table.
- Removal is confirmed only when the row actually holds values; an empty row goes without a prompt.
- Nothing is deleted until Save. Reload undoes it, and the unsaved-changes marker says how many rows are pending removal.
- The API takes an explicit `remove` list rather than inferring deletion from empty cells, so the intent survives the round trip instead of being guessed at.

### The pool hint no longer lies

A rule with no pool source configured reported `Pool read from the GL via flag "—"`, which reads as though a flag were set. It now names the report, row and cost centre for a report-row rule, and says plainly when the source has not been configured yet.

## v2.60.0 — 2026-08-02

Allocation, finished to the agreed design.

### Pool comes from the report, not from accounts

The pool is now **a row of an existing report, run with one cost centre filter** — `Total Expenses` with Cost Center = GMO is exactly the number on screen. Reading the report rather than re-deriving it from accounts means the allocation cannot drift from the statement it is spread out of: remap an account and both move together. Flag and manual sources remain for cases that need them.

### The denominator is the table's own total

`driver_total` is the sum of exactly the cost centres listed in the driver table — never a company-wide head count. Every share is therefore a share of something that adds to 100%, and the allocation ties to the pool by construction.

### Editable formula

Stored per rule, defaulting to `(pool - amount_total) * (driver / driver_total)` — the workbook's `=+(D14/D$19)*(D$6-D$12)` with names instead of cell references. Variables: `pool`, `amount_total`, `distributable`, `driver`, `driver_total`, `month`, `year`; functions `IF ROUND ABS MIN MAX`. Evaluated through the same sandboxed AST evaluator the report row formulas already use — no `eval`, no attribute access, no imports. A formula that fails yields zero for that month and names the month in the report rather than failing silently.

Amount-basis rows never run through the formula: an amount is a fact, not a derivation.

### Credit back (Q2, option B)

The source cost centre is credited with everything it gave away, so it nets to zero and the consolidated total is unchanged. Without it the same riyal counts twice at company level — once where it was spent, once where it landed — and every individual cost centre report still looks correct, which is what makes the error dangerous. Optional, on by default, with a separate credit cost centre if the credit should land elsewhere.

The report distinguishes `charged` (what the receiving cost centres carry, which ties to the pool) from `allocated` (the company-level net, which is zero when credit back is on).

### Two separate tables

Head count and Amount are now distinct tables with their own headings, and a cost centre belongs to one or the other. Moving a row between them is an explicit action that clears it — a head count of 8 is not an amount of 8.

### Verified against both sheets

GMO: all six cost centres reproduce the reference figures for all six months. Sales & Marketing: every allocated cell reproduces the sheet, `charged` ties to the pool each month, and the company net is zero with credit back on.

Where the numbers differ from the workbook, the cause is the pool, not the model — feeding May's workbook pool of 70,586 reproduces the sheet exactly, while the P&L's 70,555.647 gives 39,183 for Book Keeping against the sheet's 39,203.

### Migration

`bench --site <site> migrate`. Existing rules default to `report_row` and will need their source report, row and cost centre set.

## v2.59.0 — 2026-08-02

### The entry grid no longer invites you to paste a result into an input

The previous grid showed two blocks for every cost centre — a head count block and a "Fixed amount" block — which read as though both wanted filling in. They did not: for a head-count cost centre the amount is *calculated*, and typing one in double-counts it. The label was the problem, so it is gone.

**One row per cost centre, with a basis:**

- **Head count** (or whatever the rule's driver is) — enter the count. The amount is calculated, never typed:
  `(this cost centre ÷ company total) × (pool − amounts entered directly)`, which is the workbook's `=+(D14/D$19)*(D$6-D$12)`.
- **Amount** — for a cost centre with no head count, such as Main. The figure is entered directly and comes out of the pool before the remainder is spread.

A cost centre is on one basis or the other. There is no longer a column a calculated figure can be pasted into: the entry doctype stores only the field matching the row's basis, and the API discards the other, so this cannot be reintroduced from the desk either. Switching a row's basis clears it — a head count of 8 is not an amount of 8, and carrying figures across is how a number ends up in the wrong column unnoticed.

The report labels amount-basis columns and warns only about a cost centre whose basis *changes* mid-year, which is the case that is genuinely a mistake.

### Verified

Recomputed against the source workbook with the new model: all six cost centres match the reference figures for all six months, and every month still ties to its pool — Kafaa 47,697 · Audit 23,848 · Book Keeping 31,798 · HR Services 11,924 · GRC 31,798 · Main 45,000 for January, and correspondingly through June.

### Migration

`bench --site <site> migrate`. The `fixed_amount` field is replaced by `basis` + `amount`; any allocation entries created under 2.58.x should be re-entered, as the basis was previously inferred rather than stored.

## v2.58.1 — 2026-08-02

### Fixed-only cost centres are now labelled as such

Main on the GMO rule and Audit on the Sales rule take their fixed amount and no share of the remainder. That already fell out of the arithmetic — a blank driver gives a zero share — but nothing said so on screen, and nothing stopped a stray head count being typed against Main later. It would then start drawing a share, the totals would still reconcile, and nothing would look wrong.

- Each cost centre is classified across the year as **fixed**, **driver** or **mixed**, and the report tags its column head.
- A **mixed** centre — one carrying both a fixed amount and a driver value — raises a banner naming it, because that is the case where a mistake stays invisible.

Note the classification is per rule, not global: Audit is fixed-only under Sales & Marketing and driver-based under GMO, exactly as in the source workbook.

## v2.58.0 — 2026-08-02

### Cost pool allocation

Replaces the GMO / Sales & Marketing allocation workbook. The model is kept identical to that spreadsheet so the numbers tie from day one:

```
distributable   = pool - sum(fixed)
alloc(cc)       = fixed(cc) + distributable × driver(cc) / total_driver
```

- **Pool** — the cost being spread. Read from the GL through an account flag (resolved against that flag's own report, so the allocation and the expense lines it spreads can never read different accounts), or entered by hand per month.
- **Fixed** — carved out *before* the pro-rata and charged direct. The workbook's 45,000 to Main and 10,000 to Audit: amounts known to belong somewhere specific, which must not be smeared across everyone.
- **Driver** — head count, leads count, or anything else countable. Only the remainder moves on it.

New doctypes `Insight Allocation Rule` and `Insight Allocation Entry`, a compute module, and an `allocation` API.

### New Allocation tab

Under Reports. Two views:

- **Report** — cost centres laid out **horizontally**, every cost centre side by side, months down, with the driver values repeated underneath so the split can be checked against its basis. The cost-centre column is sticky, since the table is wide by design. Exports as Excel, CSV, PDF, Print and PNG like every other report.
- **Data entry** — the interim tool for head counts and leads counts: a cost-centre × month grid with a second block for fixed amounts, and a pool row when the rule is manual. Bulk-saves one rule-year at a time, which is how the numbers actually arrive.

A blank cell and a zero are treated as different facts — blank contributes nothing to the driver total, zero contributes a zero share. Clearing every value in a row removes that cost centre from the rule.

### Feeding the P&L

New row kind **`allocation`** in the report engine. The row names an Allocation Rule and lands in the formula context exactly like a flag-sourced row, so a formula row references it by key with no special syntax — the P&L's *GMO Allocation* and *Sales & Marketing Allocation* lines become ordinary terms. Row kinds live in `definition_json` and are not validated against a list, so this is purely additive: existing reports are untouched.

The value follows the report's cost centre filter — that centre's share when one is selected, the whole pool when none is. A missing or misconfigured rule yields zeros rather than failing the statement.

### Reconciliation is explicit

The identity that matters is that allocations add back to the pool. `compute` returns the residual rather than assuming it, and the report shows an **Unallocated remainder** banner when a month has a pool but no driver value — that money has nowhere to go, and it is a data gap, not a zero.

### Verified

Computed against the source workbook's own figures for all six months: every month ties to its pool, and spot-checked cells match the spreadsheet exactly — Jan Kafaa 47,696.59, Mar Audit 18,522.73, May HR Services 15,330.20, Jun GRC 38,209.97.

### Migration

`bench --site <site> migrate` to install the two doctypes.

## v2.57.0 — 2026-08-02

### Supplier Ledger and Customer Ledger

General Ledger now carries three sub-tabs: **Accounts · Supplier · Customer**.

They are the same query with the subject fixed to a party. Written as separate screens they would agree in month one and disagree in month nine — someone fixes a running-balance edge case in one and not the other, and two screens report different balances for the same supplier. So the tabs are configuration, not code: one engine, one running-balance path, one set of exports.

| | Accounts | Supplier | Customer |
|---|---|---|---|
| Grouping | account | party (fixed) | party (fixed) |
| Accounts | you pick | payable control accounts, preselected | receivable control accounts, preselected |
| Default columns | as before | + Account | + Account |
| Export title | General Ledger | Statement of Account | Statement of Account |

- **Control accounts preselect.** Choosing a supplier and pressing Run beats hunting for *Creditors* in a tree of 400 accounts. The picker stays available for sites with several payable accounts — retention payable, related-party payable — that need narrowing. New `report.party_control_accounts` resolves them by `account_type`.
- **Account is a default column on the party tabs**, because the party heading no longer implies it.
- **Party ledgers export as a Statement of Account** — a document you send *to* the party — with the party named in the subtitle and the Brand Kit letterhead already in place. Filenames are `supplier_ledger` / `customer_ledger`.
- Switching tabs remounts, so a supplier ledger never inherits the account ledger's column picks or half-typed filters.

### The account ledger is left alone

v2.56.0 flipped the General Ledger to party grouping automatically whenever a supplier or customer filter was present — a silent change to the behaviour of an existing screen. Reverted: grouping is explicit. The **Group by** selector (Account / Party) stays on the Accounts tab for anyone who wants it, defaulting to Account exactly as before, and the Supplier and Customer tabs ask for party grouping by name.

## v2.56.0 — 2026-07-30

### General Ledger: the party heads the report when you filter by one

Filtering by Supplier = ABREEZ GIFT TRADING and then reading a block headed **Creditors** tells you nothing you didn't just type. The party filter says the party is the subject of the report, so the party now heads the block.

- **Group by** selector on the General Ledger: *Auto* (party when a supplier or customer filter is active, account otherwise), *Account*, or *Party*. Auto is the default; the two explicit values override it either way.
- The block heading shows the party name with a Supplier/Customer badge, Arabic-resolved like any other name.
- Opening balances, running balances and sub-totals are **recomputed per party** — carrying a per-account running balance into party order would have produced numbers that tie to nothing. Opening comes from a party-scoped query over the same filter set.
- Entries with no party group under an explicit *Without party* block rather than disappearing. (With a party filter active this bucket is empty by construction; it only appears when grouping by party is forced without one.)
- Exports follow the screen: a party block is headed by the party in Excel, CSV, PDF, Print and PNG too.

### Two new pickable columns

Because the account is no longer implied by the block heading when grouping by party, it has to travel with the row.

- **Account** — the row's own account, as `number - name`. Always available, on or off like any other field.
- **Description** — the narration a human typed on the source voucher, which is *not* what Particular shows. Particular carries GL Entry's machine-written remark (`Amount SAR 172.5 to ABREEZ GIFT TRADING COMPANY Transaction…`); Description carries the accountant's own text. The right fieldname differs per doctype — `user_remark` on Journal Entry, `remarks` on Payment Entry and the invoices, `remark` on Expense Claim — so each type is looked up against its own meta and fetched in one batched query per type, never per row. HTML in narration fields is stripped to plain text.

The Description lookup is **opt-in**: it costs one query per voucher type, so it only runs when the column is switched on. A source doctype that doesn't exist or can't be read degrades to a blank cell rather than failing the report.

### Verified

Regroup exercised against the exact data in the reported screenshot: 3 supplier rows plus a bank leg, running balances reproduce `172.50Dr · 22.50Dr · 0.00Dr`, row count preserved, sub-totals tie.

## v2.55.3 — 2026-07-30

### Logo sizing — width and height, in millimetres

The letterhead offered one dropdown, *height*, with four presets. A tall-and-narrow mark behaved; a wide wordmark like `WhiteHelmet · AI FOR CONSTRUCTION` did not — the image had `height` but no `max-width`, so it overflowed its flex column and painted straight over the report title.

- New **Width (mm)** and **Height (mm)** fields in Print setup, plus S/M/L/XL chips for the old behaviour.
- Leave one blank and the image keeps its own proportions; set both and it is *fitted* inside that box (`object-fit: contain`), never stretched.
- `max-width: 100%` on the band image, so no logo can ever paint over a neighbouring column again regardless of the numbers entered.
- The same box sizes the logo in Excel, so one setting governs Print, PDF and the workbook.

### Excel now carries the letterhead logo

Print and PDF rendered the logo from a URL. A workbook cannot — it has to carry the image itself as a drawing part, so Excel was text-only while the other two had a full letterhead.

- The logo is fetched, embedded at `xl/media/`, and anchored above the title rows through a proper `oneCellAnchor` drawing, with a spacer row sized to the logo so it sits above the heading rather than on top of it.
- Intrinsic dimensions are read from the PNG/JPEG/GIF header, so an unspecified width is derived from the image's real aspect ratio instead of guessed.
- SVG is skipped deliberately — Excel's drawing model does not render it, and a broken-image placeholder is worse than a clean text header. A failed fetch is non-fatal: the workbook still downloads, just without the mark.

### Fixed: printed figures had lost their thousand separators

A regression I introduced in 2.55.0. The shared document model carried one value per cell, and Excel needs that raw (`5385470.85`) so the figures stay computable — but Print, PDF, CSV and PNG were stringifying the same raw number, so the paper showed `5385470.85` where the screen showed `5,385,470.85`.

`DocCell` now carries `v` (raw, for Excel) and `text` (formatted, for everything else). Wired through Profit & Loss, Balance Sheet, Trial Balance and the General Ledger, each using its own decimals setting.

### Verified

Workbook round-tripped through `openpyxl`: image embedded, box resolved to 42.0 × 14.0 mm from a 3:1 source at 14 mm height, spacer row 46 pt, heading rows present, Arabic company name intact, numbers stored as numbers, gridlines on, freeze `A7`, print titles `$1:$6`. All ten package parts parse.

## v2.55.2 — 2026-07-30

Header fixes, both of them regressions I introduced in 2.55.0.

- **The app brand block wrapped.** `.ni-brand` had neither `flex-shrink: 0` nor `white-space: nowrap`; it never needed them because nothing else competed for that space. Adding the company block put it under width pressure and the version pill dropped onto its own line under *Insight*. Both guards added.
- **Long company names were amputated.** A single-line clamp cut `شركة المسح الرقمى لتقنية المعلومات` down to a fragment. The name now gets two lines before ellipsis, the block widened to 300px, and the full name is on the hover tooltip and at the top of the company popover.
- **`dir="auto"` on the name.** Without it an Arabic legal name laid out LTR and clipped from the wrong end, so the visible half was the tail rather than the head.
- The company popover is left-anchored again — centred on a narrow button it clipped off the left edge of the header.

## v2.55.1 — 2026-07-30

### One section for "how are we doing"

CFO Briefing, Dashboard and Analysis were three top-level buttons holding four tabs between them — a third of the nav bar spent on one idea. They are now a single section with four sub-tabs:

- CFO Briefing · Dashboard · Financial Health · Group

That leaves a taxonomy with no overlap: **Reports** is what the books say, **Studio** is build-your-own, **Compliance** is statutory, **Operations** is day-to-day.

Note on the shape: the nav is two-level, so a sub-tab has to be an actual screen. *Analysis* wasn't one — it was a section holding Financial Health and Group — so its two tabs moved up rather than nesting a third level.

**Existing saved layouts are folded automatically**, but only when all three sections are still exactly as they shipped. If a tab has been moved, hidden or a section renamed, that was a decision and the layout is left alone. Hidden flags carry across, and the merged section lands where the earliest of the three sat so the nav doesn't reshuffle. Verified against the current layout: no tab lost, idempotent, customised layouts untouched.

The section name is editable in ☰ Menu setup and saved site-wide — no rebuild needed to rename it. (Tab names come from the app catalog and are not editable.)

### Company name below the logo

The header brand block now stacks: logo on top, company name beneath, matching the order the printed letterhead uses. Name truncates with an ellipsis rather than pushing the nav, and drops out below 1180px leaving the logo.

## v2.55.0 — 2026-07-30

### Company name and logo in the shell header

The header showed `Neotec · Insight v2.54.0` and nothing else, so a screenshot of a report — or an operator with three companies on the site — had no visible answer to *whose books is this*. The gap to the right of the app mark now carries the active company's logo and name.

- New `CompanyBrand` header block. Click it to switch company, or to upload a logo.
- **Provision for a company with no logo on file.** Logo resolution runs Brand Kit logo → `Company.company_logo` → the site's default Letter Head image → a monogram built from the company name. An upload is written back to the **Company master** when the user has write permission on Company, so it is the company's logo and not one browser's; without that permission it is saved into the Brand Kit and used for reports only. The panel says which of the two happened rather than silently doing the lesser thing.
- New `activeCompany` store: every report tab publishes its Company selection, so the header, the Brand Kit and every export key off the same company instead of each guessing.
- New endpoints `report.company_brand` and `report.set_company_logo` (the latter permission-checked against Company, and it will only accept an uploaded `/files/…` path).

### Print setup on every report menu, not just the ledger

The print setup existed once, behind the ⚙ on the General Ledger toolbar, and every other report silently inherited whatever the ledger happened to be set to. Worse, that ⚙ rendered as **a blank button** — it was `<i className="ti ti-settings">` and the Tabler icon font is not loaded on this site, which is the empty control circled in the screenshot.

- The panel is now a shared `BrandKitModal`, opened from the same **⚙ Setup** button on every report toolbar, and it is labelled in text rather than an icon that may not load.
- It is **saved site-wide**, not in `localStorage`. New `brand_json` field on *Insight Menu Settings*, with `navmenu.get_brand` / `save_brand` (key-whitelisted, capped, write-permission gated). `localStorage` stays as the synchronous read cache the print builders need; the site is the source of truth. The panel tells you which one it managed: *Saved for everyone* vs *Saved on this device only*.
- The per-report heading field was **removed from the shared panel on purpose** — a heading typed once must not leak onto every other report's letterhead. Each report supplies its own title.

### Borders now actually print

Three separate defects, all real:

- **Excel had never emitted a single border.** `buildXlsxBlob` declared `<borders count="1">` containing one *empty* border and pointed every cell style at it. Every workbook this app has produced — P&L, Balance Sheet, Trial Balance, pivots, dashboard, account map — was borderless by construction. There is now a real border table, cells are boxed, and `printOptions gridLines="1"` is set so Excel rules the page even where a style carries none.
- **The General Ledger workbook** had bottom rules only, no left/right, so it read as unruled once printed. Cells are boxed now.
- **Print and PDF dropped their rules and fills** because `printBalanceReport` — the print path for P&L, Balance Sheet and Trial Balance — set no `print-color-adjust`. Chromium and wkhtmltopdf both discard backgrounds in print media without it. Added, plus the Brand Kit letterhead frame those three statements never had.
- **Hairlines rounded to nothing.** `borderTokens` emitted `.5px` rules: fine on a retina screen, zero after the print pipeline rounds them. All rules are whole pixels now.
- New **Grid lines** control in the print setup — *Full grid* (default), *Horizontal rules only*, *No rules* — applying to Print, PDF and Excel alike, with a separate weight setting.

### Every output on every report

The Financial Reports screen in the screenshot is the native **Profit & Loss Statement** view, not the report runner — and it, the Balance Sheet and the Trial Balance each hand-rolled a toolbar with only *Run · Excel · Print*. That is why there was no PDF.

- New `ReportDoc` model: a report describes itself once — columns, rows, title, period — and shared writers render it to **Excel, CSV, PDF, Print and Image (PNG)**. Print and PDF are literally the same string, so they cannot diverge.
- New `ExportBar` component carrying all five plus ⚙ Setup. Wired into General Ledger, Profit & Loss, Balance Sheet and Trial Balance; the report runner and the Combo pivot gained the ⚙.
- The General Ledger's four bespoke export functions (`exportExcel`, `buildPrintDoc`, `exportPrint`, `exportPdf`) are gone, replaced by one `buildGlDoc()`. Per-account page breaks survive as real Excel row breaks.
- Excel output carries frozen panes, print titles, page header/footer and page setup; CSV ships a UTF-8 BOM so Arabic opens correctly in Excel.

### Fixed along the way

- The print builders for P&L, Balance Sheet and Trial Balance wrote `<th>{t('Account')}</th>` **inside a template literal**, so every printed statement carried the literal text `{t('Account')}` as a column heading — and the Trial Balance also printed `{t('Total')}` as its totals label. Both gone.
- Trial Balance party breakdowns now export exactly as shown: an expanded receivables account carries its parties into the file, a collapsed one does not.

### Verified

Generated workbook round-tripped through `openpyxl`: borders read back as `thin` on all four sides of every data cell and absent on the letterhead rows, numbers land as numbers, Arabic survives, gridline printing on, freeze pane at `A6`, print titles `$1:$5`, landscape. All six OOXML parts parse, and element order matches the `CT_Worksheet` schema sequence.

### Migration

`bench --site <site> migrate` to add `brand_json` to *Insight Menu Settings*. Existing per-browser Brand Kits keep working — they are read from `localStorage` as before and pushed to the site the first time the setup panel is saved.

## v2.54.0 — 2026-07-30

- **PDF button on the General Ledger**, next to Print. Renders server-side through Frappe's wkhtmltopdf and downloads the file directly — no print dialog, no dependence on the operator choosing *Save as PDF*, and no exposure to whatever that machine's *Headers and footers* setting happens to be. Filename carries report, company and period.
- The print document is now built once by `buildPrintDoc()` and consumed by both Print and PDF, so the two cannot drift. Letterhead, theme tokens, column selection and bidi isolation are identical in both.
- New endpoint `neotec_insight.api.pdf.render_pdf`. The client posts the HTML it already assembled rather than the server rebuilding it — the letterhead, themes and bidi handling live in the SPA and duplicating them in Python would guarantee divergence. Because that makes the payload user-supplied markup, the endpoint strips scripts, iframes, objects, embeds, external links, inline event handlers and `javascript:` URLs, caps the payload at 12 MB, and runs wkhtmltopdf with `--disable-local-file-access` and JavaScript disabled so the renderer cannot be turned into a filesystem read. Login is required (standard whitelist).
- Page geometry is passed through from the Brand Kit (orientation, paper) with zero wkhtmltopdf margins, since the document supplies its own padding.

### Note
Page numbers come from the `@page` margin box, which wkhtmltopdf does not implement. A server-rendered PDF therefore has no `Page X / Y` even with *Browser header & footer* set to Show. Print → Save as PDF still numbers pages. If numbering matters on the PDF button, wkhtmltopdf's own `--footer-center` can supply it — say so and I'll wire it.

## v2.53.0 — 2026-07-30

- **The General Ledger workbook now has a real header, not two text rows.** Previously the company name and period were flattened into a single cell and nothing repeated or froze — scroll down and the sheet lost all context; print it and pages 2+ arrived bare.
  - Each identity line gets its own row — company name, Arabic name, VAT / CR, period — matching the print letterhead instead of one concatenated string.
  - The letterhead block and the column-header row **freeze on screen**, so they stay put while scrolling the ledger.
  - The same rows are set as Excel **Print Titles**, so they repeat on every printed page of the workbook.
  - **Excel's own page header and footer** are populated: company left, report title centre, period right, footer text left and `Page N of M` right — the workbook's equivalent of the print letterhead, rendered by Excel on every page.
  - Page setup ships with the sheet: landscape (following the Brand Kit orientation), fit-to-width, A4.
- Verified by round-trip: the workbook is generated, reopened and its freeze pane, print titles, header/footer and page setup read back.

### Known gap
The logo is still not embedded. This writer hand-rolls the xlsx package to get cell styling that the bundled `xlsx` community build can't write, and an image needs a drawing part, a media part and its own relationships. The Excel page header carries the company name as text in its place.

## v2.52.0 — 2026-07-30

- **The browser's own print header and footer are suppressed by default, on every report.** Chrome and Edge draw a date, the document title and the URL into the page margin; no stylesheet can target them, and until now it depended on each operator unchecking *Headers and footers* in their own print dialog. The Brand Kit now zeroes the `@page` margin and re-creates the white space as printed body padding, so the browser has nowhere to draw them. Applies to the General Ledger, reports and pivot alike.
- **Trade-off, made explicit in the panel:** a page counter can only live in an `@page` margin box, so suppressing removes `Page X / Y` too. Brand Kit ⚙ → *Browser header & footer* switches back to **Show** if page numbers matter more, and the Page numbers selector greys out while suppression is on.
- **Fixed: the date range printed backwards** in the browser header and the Save-as-PDF filename — `30-07-2026 → 01-01-2026`. An Arabic company name gave the whole title an RTL base direction, reversing the two dates around the arrow. The period is now isolated, so it reads correctly whatever script the company name uses.

## v2.51.0 — 2026-07-30

- **The Years tab no longer disappears under Date range.** It was disabled whenever Period mode was *Date range* — correctly, since Years compares fiscal-year totals and an arbitrary range has nothing to compare — but greyed at `opacity: 0.4` over `--text-faint` it rendered as roughly `#d8d6d3` on white and read as a missing feature rather than a blocked one. Clicking it now switches Period mode back to Fiscal year and opens the view: one click instead of two, and the dependency explains itself through the action rather than through a `title` tooltip that disabled buttons don't reliably surface. Changing Period mode *to* Date range while in Years still falls back to Period, unchanged.
- Disabled view tabs are legible again — `opacity: 0.65` on `--text-muted` — so a blocked tab anywhere in the strip reads as inactive instead of absent.

## v2.50.3 — 2026-07-30

- **Fixed: `ReferenceError: tk is not defined` on Print.** v2.50.1 introduced `printVarsCss(tk)` in the shared frame without ever declaring `tk`, so every print path — General Ledger, reports, pivot — threw the moment it was invoked and took the view down with it. Bundlers do not error on an undefined global reference, so the build passed clean and the fault only surfaced at run time. Affects v2.50.1 and v2.50.2; upgrade past both.
- Both print-colour modes now smoke-tested end to end (frame built, tokens emitted, band markup produced) rather than only type-checked.

## v2.50.2 — 2026-07-30

- **Fixed: generating from a palette looked like it did nothing.** It was applying — but only the *lead* colour was used, and every surface was synthesised from its lightness. A six-grey extraction collapsed to `#F7F7F7 / #EDEDED / #DEDEDE`, within a hair of the stock warm neutrals, so the only visible change was the accent. Palettes of three or more colours are now used in full: entries are placed by lightness — darkest to text, mid tones to borders, light tones to surfaces — so the same six greys now produce `#DBDBDB` and `#BABABA` surfaces that are plainly the pasted palette. Two-colour lists keep the old lead-derived behaviour.
- `--text` is now part of a generated theme. It never was, so a dark palette re-skinned every surface and left the body text at its default.
- **The panel confirms the result.** A generated theme highlighted no preset card, so nothing acknowledged the click. It now shows the resolved swatches — surface, background, two greys, accent, text — with an applied marker, and the textarea reloads the active palette when the picker is reopened.

## v2.50.1 — 2026-07-30

- **Print colours can now follow the app theme.** Brand Kit ⚙ → *Print colours*: **Brand Kit** (default, unchanged — the configured accent and border preset) or **Match app theme**, which reads the tokens currently painted on screen and prints with them. Whatever theme is active — preset, logo-generated or pasted palette — the printed output matches the display.
- **The print documents stopped carrying their own hexes.** Band accent, hairlines, column-header fill, group / subtotal / grand-total rows and body text now resolve through `--th-*` CSS variables emitted once per document, across all three paths (GL, reports, pivot). Previously a theme change stopped at the edge of the screen because every print path had its colours hardcoded.
- Paper stays white in both modes. Tinting the whole sheet burns toner and reads as a background fill rather than as a theme, so the ground colour is not taken from the theme even in Match mode.
- Print-colour-adjust added to the pivot document, which was dropping its header fills when printed.

## v2.50.0 — 2026-07-30

- **New: build a theme from a pasted palette.** Colour theme → *From a palette* takes any hex list from any extraction tool — with or without coverage percentages, tab, comma or space separated (`#FFFFFF	86.91`, `#fff,86.91%`, or a bare `#3F3F3F`). Entries are ranked by saturation × coverage, so the brand colour leads and near-white ground tones don't. Swatches preview as you paste; the result persists like any other theme.
- **Monochrome added to the theme pack** — white ground, four greys, near-black accent (#3F3F3F), generated from a greyscale extraction.
- **Fixed: greyscale sources came out pink.** `paletteFromColors` clamped saturation up to a floor of 0.35 regardless of the input, so any palette or logo without chroma was forced to 35% saturation on hue 0 — red. Sources under 0.08 saturation now derive a genuinely neutral set instead of having a colour invented for them. This also affects logo-generated themes for monochrome logos.

### Not yet themed: print output
The theme engine drives the app's own CSS tokens. The print documents still carry their own hexes (band accent, group and total row fills), configured separately in the Brand Kit ⚙. Feeding the active theme into the print letterhead is the next step — worth doing now that the frame is shared across the GL, reports and pivot.

## v2.49.0 — 2026-07-30

- **Per-element letterhead alignment, Excel-style.** The old single *Center header block* toggle moved everything at once. Each element — Logo, Title, Header text, Company details, Period, Footer text, Generated timestamp — now gets its own Left / Center / Right / Hidden setting, so a logo can sit left while the title centres and the company details go right. Page numbers get their own position (they live in the `@page` margin box, not the table). Brands saved before this release are migrated from `centered` + `logoPos`, so nothing shifts on upgrade.
- **New: free-text Header text block**, placed like any other element.
- **The report and pivot prints moved to the in-flow band** (GL made the move in v2.48.3). This was still live in the Consolidated P&L: the letterhead and logo were being painted over the *Depreciation and Amortization* rows on page 1. Both paths now carry the band in the table's `<thead>` and the strip in `<tfoot>`, which repeat per page without overlapping anything. `position:fixed` is gone from every print path.
- `bandRow()` / `stripRow()` helpers so each print path splices the letterhead the same way instead of inventing its own markup.
- The pivot print's column-header row moved into a real `<thead>` — it was a loose `<tr>` and did not repeat across pages.

### Note on where print layout is defined
There is one Brand Kit per company, stored under `ni-brand:<company>`, and every print path reads it — GL, reports, pivot. The settings panel is still reachable only from the General Ledger ⚙; the reports use those settings but cannot yet edit them. Surfacing the panel from the report screen is the next step.

## v2.48.3 — 2026-07-30

- **Letterhead no longer overlaps the ledger rows.** The band was pinned into the page margin with `position:fixed` and a negative offset; when the browser clamps that offset back into the page box it paints the letterhead over the first rows of every page, and in the pre-print popup — which has no margin box at all — it overlaps continuously. The General Ledger now carries the band inside the table's own `<thead>` and the footer strip in `<tfoot>`, which browsers repeat on every printed page while keeping both in normal flow. In-flow content cannot be painted over rows, so the failure mode is gone rather than re-tuned. Page margins drop to a plain 10/12 mm and `Page X / Y` still comes from the `@page` margin box.
- `buildFrame` gained a `mode` option — `'flow'` (new, used by the GL) returns bare band markup for a thead/tfoot cell; `'fixed'` remains the default so the report and pivot print paths are untouched.
- Column-header styling scoped with `thead tr:not(.pr-lh)` so the strong rule and grey fill land on the column row, not the letterhead.

## v2.48.2 — 2026-07-30

- **Print heading fixed — the company name is now the company's NAME.** The letterhead was printing the ERPNext Company *docname* (the link value) because the display helper was handed the docname as its own fallback, so `company_name` was never read. Fixed in the print band, the styled-Excel title block and the on-screen ledger header. Filters keep using the docname — nothing about selection changed.
- **Letterhead identity block** (Brand ⚙, saved per company): *Company name (as printed)*, *Company name — Arabic* second line, *VAT number* and *CR number*. Blank name falls back to the Company record's `company_name`; blank VAT/CR print nothing. Flows into every branded output.
- **UTF-8 declared on the GL print document.** It was the one print path in the app without `<meta charset>`, leaving the Arabic in account names, Particular and Details at the mercy of the browser's encoding guess.
- **Bidi isolation across the printed ledger.** Every free-text field (account label, Particular, Details, Party, footer, header lines) is emitted inside `<bdi>`, so an Arabic run can no longer reorder the voucher number, digits and dashes around it — the `العملاء التجاريون Receivables Trade - 11201001` class of mangling. Numeric columns are pinned `direction:ltr` + right-aligned instead of logical `end`, so Debit/Credit/Balance never flip. Document declared `dir="ltr"` with `lang` from the active language, matching the app's LTR-grid policy.
- **The General Ledger now prints through the shared Brand Kit frame.** It had carried its own copy of the header CSS with a hardcoded band color and 15px heading, which meant the v2.48.1 Accent color, Heading size and Borders dials did nothing on the ledger. One letterhead builder for every module — no more drift.
- **Header band height is computed from the lines it actually renders** (logo, title, subtitle, name, Arabic name, identity, period) rather than a fixed 16/21 mm guess that ignored the company and period lines. Default layout goes 16 → 17 mm; the band can no longer clip or crowd the first table rows as the block grows.
- **Combo pivot print had no company in its letterhead** — now passed, and its brand is loaded for the run's own company.
- **Document titles carry report + company + period**, so Chrome's own print header and the Save-as-PDF filename read `General Ledger — <Company> — 2026-01-01 → 2026-07-30` instead of a bare `General Ledger`.
- HTML escaping in the GL print path extended to `>` and `"`; blocked pop-ups now report instead of failing silently; Brand ⚙ panel fully translated (45 Arabic strings — it was English-only in AR mode).

## v2.48.1 — 2026-07-29

- **Presentation dials on top of the defaults**: Heading size (S/Default/L/XL), Body size (Compact/Default/Large), Borders preset (Minimal hairline / Classic / Strong), and an Accent color picker — all in the Brand ⚙, saved per company, flowing into the print frame (band border, heading color/size), the GL table rules and total framing, AND the styled Excel (accent header band + title color/size + border weights/colors). Defaults untouched: change nothing and output is byte-identical to v2.48.0.

## v2.48.0 — 2026-07-29

- **Brand Kit — one presentation frame across the solution.** The per-company setup (logo + position + size, centered layout, footer line, page numbers, timestamp, paper/orientation) configured in the GL ⚙ is now the app-wide brand (shared utils/branddoc.ts). Consumers this release: Financial Reports Print/PDF, General Ledger, and the Combo pivot print — identical letterhead bands repeating on every page, auto-adapting to paper size and orientation. All injections guarded: any brand failure falls back to the previous unbranded document byte-for-byte. Roadmap noted: styled-xlsx frames app-wide, then the one-click branded Board Pack.

## v2.47.0 — 2026-07-29

- **GL Excel styled like the screen**: dedicated SpreadsheetML writer (SheetJS community cannot style) — dark column-header band, account bands, opening/sub-total shading, framed report total, thin row rules, real numeric cells, column widths, and the title/company/period block MERGED AND CENTERED. Footer text included.
- **Company logo in print**: logo URL + position (Left/Center/Right) + size (S/M/L) in Print setup, plus "Center header block" — header band height auto-grows for the logo and everything still adapts to paper size/orientation. Saved per company.

## v2.46.0 — 2026-07-29

- **GL print header & footer setup** (⚙ beside Print): header title + subtitle, company name, period, footer text, page numbers (Page X / Y via @page margin-boxes), generated timestamp — with paper size (A4/A3/Letter/Legal) and orientation. Bands repeat on EVERY printed page and auto-adjust to the chosen size/orientation; column headers repeat per page too (table-header-group). Saved per company. Excel title rows mirror the same setup; PDF = Print → Save as PDF.

## v2.45.1 — 2026-07-29

- General Ledger: hide-selected reinstated (display-only, "▸ Show selected" with Clear all reachable while collapsed) — safe now that pagination fixed the transport.
- **Ledger contents**: searchable directory of all selected accounts showing each account's page number; click jumps to that page and scrolls to the account's block (• marks the current page). Appears when the selection spans multiple pages.

## v2.45.0 — 2026-07-29

- **General Ledger pagination** (the user's design): 5/10/25 accounts per page with Prev/Next and "Page X/Y · accounts A–B of N". Each page is a small plain-GET request — Arabic names stay far under the 4094-byte line — renders instantly, and a failing page never blocks others. Selections within one page behave exactly as the classic single-request ledger; chips remain visible. Page size persisted per user; Excel/Print act on the displayed page.

## v2.44.7 — 2026-07-29

- General Ledger ROLLED BACK to its v2.43.2 state at the user's request: chips displayed as before, original GET transport, no batching — restoring guaranteed ledger generation. The header-hide and mass-selection work is parked for a calm revisit. App-wide real error messages retained (independent of GL).

## v2.44.6 — 2026-07-29

- General Ledger: POST with form-encoded BODY (the corrected doFetch encoding) + 25-account batching. The surfaced server message named the real constraint — "Request Line is too large (4583 > 4094)": URL-encoded Arabic account names overflow the 4094-byte request line even at 25 per batch, so GET can never carry mass selections on this server. Body transport has no such limit.

## v2.44.5 — 2026-07-29

- General Ledger transport reverted to GET — the transport that always worked; batching (25/request) keeps URLs short, making the v2.44.2 POST switch (and its 400) unnecessary. Regression closed.
- API errors now show the SERVER'S real message everywhere — _server_messages, the exception's last line, or the raw body — instead of a bare status code. (Body is read once as text; the old double-read returned empty detail.)

## v2.44.4 — 2026-07-29

- POST transport aligned with Frappe native encoding: form-urlencoded body, nulls dropped, objects JSON-stringified — identical semantics to the proven GET path. Fixes the 400 on batched General Ledger runs; applies to all POST endpoints uniformly (payload values unchanged, so outputs unchanged).

## v2.44.3 — 2026-07-29

- General Ledger mass selections: fetches in batches of 25 accounts and stitches blocks + report totals client-side, with batch progress on the Run button. 298 accounts in one request exceeded the gateway timeout; batches keep each request small. Per-account computation unchanged — single-batch runs are byte-identical to before.

## v2.44.2 — 2026-07-29

- General Ledger with mass selections: the run request now goes as POST — 299 bilingual account names exceeded URL length limits as GET, producing "Failed to fetch" before the request reached Frappe. Query/computation unchanged.

## v2.44.1 — 2026-07-29

- General Ledger: the entire selected-accounts section is now hidden by default behind "▸ Show selected" next to the Accounts (N) count — with Clear all still reachable while collapsed. 299 selections cost one line. Display-only; queries and outputs untouched.

## v2.44.0 — 2026-07-28

- **Coverage check**: new button beside Integrity — compares every Income/Expense leaf in the chart of accounts against the accounts mapped into this report (group bindings expanded). Unmapped accounts appear in a table with type and FY value (PCV-excluded), with an "Assign to row" dropdown that creates the Account Flag Mapping on the spot — the exact mismatch vs the native P&L, eliminated account by account.
- **General Ledger header**: selected-account chips collapse beyond 8 into "+N more ▾" (with Show less and Clear all) — 100 selections no longer wreck the layout.

## v2.43.2 — 2026-07-28

- Closer: the Years diagnostic banner is retired (error boundary and fatal overlay remain permanent). Closed-year handling final: Period Closing Voucher excluded on P&L accounts across all GL paths, retained on balance-sheet accounts — reconciling with ERPNext native statements.

## v2.43.1 — 2026-07-28

- PCV exclusion extended to ALL GL sum paths: the main per-month sums (the one priors and yearly totals actually use — v2.43.0 patched only the first query block), the Combo dimension pivot, the P&L drill hierarchy, and the account-drill prior-year sums. Full-year prior columns (Yearly FY2025/FY2024) now show true annual totals on closed years.

## v2.43.0 — 2026-07-28

- ROOT CAUSE of the Years zeros, proven by the diagnostic chain: FY2025 is CLOSED — the Period Closing Voucher reverses all P&L accounts on 31-Dec, so full-year sums telescoped to ~0 (Jan–Jun 9M was real; Jul–Dec included the reversal). The execution engine now excludes Period Closing Voucher rows on Income/Expense accounts (ERPNext-standard), keeping them on balance-sheet accounts so retained earnings stay correct. Fixes Years, full-year priors, FY comparisons and %GRW everywhere.

## v2.42.3 — 2026-07-28

- Diag refinement: prints a populated SOURCE row key, its browser-side sum, its first raw monthly entries, and a JS-side absolute total — splitting "formulas unevaluated for priors" from "value shape mismatch" in one screenshot.

## v2.42.2 — 2026-07-28

- Backend priors self-diagnosis: each prior year returns the exact resolved date window it queried plus its rows_abs_sum; empty priors log to Error Log with full context. Frontend diag line shows the dates — a wrong window (the suspected fiscal-year resolution bug) becomes visible in one screenshot.

## v2.42.1 — 2026-07-28

- Years request aligned byte-for-byte with the proven Period request (granularity month_quarter, default cache, no dimension snapshot). Diagnostic line retained — it must now read 12m-sum=9,059,518.

## v2.42.0 — 2026-07-28

- Years: stitch+matrix logic PROVEN correct by offline simulation (2025→9,059,518 from a realistic payload). Added a self-diagnosis line above the matrix showing what the live payload actually carried (priors count, rows, 12-month sample sum) so any remaining zero indicts the exact layer on screen. Years request now bypasses the execution cache (use_cache=0).

## v2.41.4 — 2026-07-28

- Years fix: the fetch sent granularity ytd (legacy of the per-year design), whose reshaping zeroed the priors monthly buckets — confirmed by the Period-tab bisect (full-year FY2025/FY2024 correct there). Years now requests plain month granularity and sums months itself.

## v2.41.3 — 2026-07-28

### Years tab — priors stitched into the right nest
- v2.41.2 replaced top-level rows, but YearsMatrix consumes
  result.current.rows — so every year column rendered the current year's
  data. The stitch now replaces the nest the matrix actually reads; each
  prior year shows its own actuals (matching the Period grid's FY columns).

## v2.41.2 — 2026-07-28

### Years tab fixed + KPI polish
- **Years view zeros solved** (a bug on the books since v1.9.55): it fired a
  separate run per fiscal year, which returns zeros on sites without Fiscal
  Year records for past years. It now rides the PRIORS engine — one run with
  prior_years=N, prior-year dates derived arithmetically — the exact
  mechanism the Period grid's FY2025/FY2024 columns prove works. Old
  diagnostic logging retired with the bug it was hunting.
- Duplicate Operating Expenses / Net Profit KPI cards in the P&L Drill
  removed (picker-era leftovers).
- KPI "vs FY" growth shows "—" when the prior-year base is near zero,
  instead of a 17-digit percentage.

## v2.41.1 — 2026-07-28

### Budget grid Excel export
- New "⬇ Excel" beside Template/Import: exports the ACTIVE book's grid
  exactly as shown — every row with its key, all twelve months, the Annual
  column, sections as bands, and formula rows COMPUTED (r_cogs + r_employee
  etc.) — so the entered budget round-trips: export, adjust in Excel, import
  back through the same dimension-aware importer.

## v2.41.0 — 2026-07-28

### Consolidation (part 2)
- **Combo pivot Excel + PDF/Print**: the pivot view exports a real workbook
  (title, FY, dimension columns, widths) and a colour-exact styled print —
  section bands, formula-row highlights, Print-size option honoured. The
  v1.6.1 placeholder is finally paid off.
- **P&L Drill KPI picker**: ⚙ next to the KPI cards — tick which of
  Revenue / Cost of Sales / Gross Profit / Operating Expenses / Net Profit
  appear and reorder with ↑/↓; persisted per user. (Custom row-key KPIs need
  per-key totals from the drill endpoint — scoped for the next feature
  release, the picker UI is ready for them.)

## v2.40.0 — 2026-07-28

### Consolidation (part 1)
- Budget Template/Import gains a dimension selector (Cost Center /
  Department / Project) — backend supported all along, UI now exposes it.
- Background-promise errors show as a dismissible bottom notice (auto-clears
  in 30s) instead of a full-screen box; render crashes keep the full box.
- Removed the stale "Excel / PDF export for pivot view coming in v1.6.1"
  placeholder from the Combo toolbar.
- Part 2 (next session): Combo pivot Excel/PDF export, P&L Drill KPI picker,
  type-debt cleanup, Arabic translation refresh.

## v2.39.5 — 2026-07-28

### Business Division / Employee Cost Center dropdowns fixed
- Dimension values only fetched on mouse-down while the placeholder claimed
  "Loading…" — a lazy loader behind a misleading label. Values now
  eager-load as soon as the Accounting Dimensions are discovered; the
  dropdowns arrive populated with their value counts, and the placeholder is
  honest from the first render.

## v2.39.4 — 2026-07-28

### Print crash fixed
- The v2.38.6 print-size code read `m.headerRows`, but the styled matrix
  returns `headerTop`/`headerSub` — Print threw before opening the window
  (the overlay's async `.length` rejection). Column count now reads the real
  property; Print renders with the size option applied.

## v2.39.3 — 2026-07-28

### Stale-HTML ghost neutralised
- The error reports from "v2.39.2" carried the OLD bundle hash
  (index-62XEUSka.js): Frappe's website cache was serving a stale
  insight.html pointing at the previous build — the second cache layer to
  masquerade as an unfixed bug (Redis payloads were the first).
- www/insight.py added with no_cache = 1: the SPA shell is never cached, so
  every deploy is live on the next refresh. Contains the v2.39.2 import fix
  unchanged.

## v2.39.2 — 2026-07-28

### Expander crash fixed — the red box named it
- The error boundary reported the exact fault: `injectExpandedQuarters is
  not defined` — the helper's IMPORT was missing in RunTab (and the print
  path failed identically), while vite bundles without type-checking and
  tsc was exiting early on a tsconfig deprecation. Import added; tsconfig
  repaired so the type gate actually runs; the grid and Print both render.

## v2.39.1 — 2026-07-28

### Crash containment + diagnosis release
- Defensive guards on period months in the grid cells and the quarter
  expander (missing/foreign shapes can no longer throw).
- A React error boundary now wraps the results grid, and a global
  fatal-error overlay catches anything outside it: a crash renders a red box
  with the exact message and stack instead of a silent white page —
  screenshot of the box = complete bug report.
- Backend period_order for "Quarterly only" verified clean (q0–q3 with
  months arrays) via direct unit execution.

## v2.39.1 — 2026-07-28

### Grid crash guards + on-screen diagnosis
- Hard guards on period months everywhere in the grid cell loop and the
  quarter-expansion helper (a period without a months array can no longer
  throw).
- New error boundary around the results grid: a render error now shows a
  red diagnostic box with the actual message and stack instead of a blank
  white page — a screenshot of the box IS the bug report.

## v2.39.0 — 2026-07-28

### Expandable quarters (+/−) — the user's design, and the better one
- "Quarterly only" (and any granularity without a month tier) now shows a
  +/− button on each quarter header: + expands that quarter's three months
  inline before the quarter total, − collapses. Purely client-side over data
  the grid already holds — no backend period_order, no cache keys, no
  selection echo, so the entire failure class behind the quarter-frame saga
  is structurally impossible here. Expansion state persists per user and is
  honoured identically by Print / Excel / PDF / CSV.
- The "Quarter frame" granularity is retired from the menu (superseded);
  backend support remains for compatibility. Apr–Jun quarter view is now:
  Quarterly only → press + on Q2.

## v2.38.6 — 2026-07-27

### Print size option
- New "Print size" selector in the options row: **Auto (fit columns)** —
  default — scales the print font to the number of VISIBLE columns (quarter
  frame + hidden columns prints large and readable; a full 12-month grid
  compresses to fit), or fixed Compact / Medium / Large. Persisted per user;
  cell padding scales with the font so the page fills properly instead of
  leaving the bottom half blank.

## v2.38.5 — 2026-07-27

### Stale-cache ghost exorcised
- Root cause of "still broken after deploying the fix": the run payload is
  cached in Redis, which SURVIVES deploys — and the first broken
  quarter-frame run (v2.38.1-era, normalised to monthly) was cached under
  the quarter_frame key and replayed on every test since, across four
  deploys.
- Two permanent fixes: (1) every execution cache key is now salted with the
  app version, so ANY deploy invalidates ALL cached payloads; (2) the
  run_report cache key now includes sel_from/sel_to, since the selection
  changes the period_order.
- No functional changes beyond caching; v2.38.4's quarter-frame builder
  (unit-verified: Q1 · Apr · May · Jun · Q2 · Q3ᶠ · Q4ᶠ) now actually
  reaches the browser.

## v2.38.4 — 2026-07-27

### Quarter-frame — fixed at the true source
- The grid renders the BACKEND's period_order, not the client builder — so
  the frame had to be built server-side. build_period_groups now has a
  dedicated quarter_frame branch producing the authoritative order
  (verified: Q1 · Apr · May · Jun · Q2 · Q3(future) · Q4(future) for an
  Apr–Jun selection), with the selection window passed through run_report.
- Column hides (Columns ▾) now filter the backend period_order client-side,
  so unticking Q1 finally removes it from the grid; exports already honour
  the same hide list via the client builder.

## v2.38.3 — 2026-07-27

### Quarter-frame — the second real bug
- The BACKEND period builder normalised the unknown granularity
  'quarter_frame' to plain 'month' and echoed that back, so the frontend
  never entered the frame branch — the grid showed Jan…Dec monthly columns
  regardless of selection. 'quarter_frame' (and 'quarter_ytd') are now in the
  backend allow-list and echo verbatim.
- KPI cards / YTD totals under quarter_frame now aggregate the USER's
  selected window (sel_from…sel_to), not the full-year fetch — this also
  kills the astronomical "% of budget" figures caused by the window
  mismatch.

## v2.38.2 — 2026-07-27

### Drill engine fix — the mismatch's real killer
- `import re` was missing at module level in report.py: the v2.38.0
  definition-driven bucket builder crashed on its first regex, the safety
  net swallowed the error, and the drill silently fell back to the old
  account-type heuristics — which is why totals still disagreed after
  deploying. Import added; buckets now genuinely come from the report
  definition.
- Fallbacks are no longer silent: failures write to the Error Log, and the
  drill header shows a provenance badge — "✓ definition (N accounts
  mapped)" or "⚠ heuristic" — so the engine in use is always visible.

## v2.38.1 — 2026-07-27

### Quarter-frame fix
- The user's month selection (e.g. Apr–Jun) is now echoed by the run
  endpoint (sel_from/sel_to) and used by the period builder — previously the
  full-year fetch window masqueraded as the selection, so ALL twelve months
  expanded and no quarter was flagged future. Apr–Jun now renders
  Q1 · Apr · May · Jun · Q2 · Q3 · Q4 with Q3/Q4 honouring the
  Future-quarters Budget/Blank option, on screen and in every export.

## v2.38.0 — 2026-07-26

### Engine unification — P&L Drill obeys the report definition
- The Combo P&L Drill's Revenue / Cost of Sales buckets now come from the
  SELECTED REPORT'S DEFINITION: the gross-profit formula's operands are
  expanded to their source rows and those rows' account mappings (group
  bindings expanded to descendants) become the buckets. Employee Cost bound
  under Total cost of revenue now lands in Cost of Sales in the Drill too —
  Standard and Drill can no longer disagree. Heuristics remain only for
  unmapped accounts.

### Quarter-frame layout (Run tab granularity)
- New granularity "Quarter frame": ALL FOUR quarter totals always shown, the
  selected months expanded in place — Jan–Mar → Jan Feb Mar Q1; Apr–Jun →
  Q1 Apr May Jun Q2; Jul–Sep → Q1 Q2 Jul Aug Sep Q3; Oct–Dec → Q1 Q2 Q3 Oct
  Nov Dec Q4. Data fetches the full year so past quarters carry real actuals.
- **Future quarters** header option: Actual column of not-yet-selected
  quarters shows the BUDGET figure (muted) or stays BLANK — persisted, and
  exports render exactly what the screen shows.
- **Columns ▾** hide control: untick any quarter and it disappears from
  screen, Print, Excel, PDF and CSV together (single-point filter in the
  shared period builder).

### Deferred to v2.38.1
- The Drill KPI picker (choose/reorder/extend KPI cards from row keys).

## v2.37.4 — 2026-07-26

- Version bump release (no functional changes over v2.37.3). Contains the
  complete budget-import fix set: derived book slug/label and lowercase
  draft status.

## v2.37.3 — 2026-07-26

### Budget import fix (2)
- Status value corrected to the doctype's lowercase options: imported books
  are created as "draft" (was "DRAFT" → 417).

## v2.37.2 — 2026-07-22

### Budget import fix
- "417 Slug is required": imported books now derive their slug (docname) and
  label automatically — "FY2026 · Cost Center: <value>" — with uniqueness
  handling. This is also why the template has no book-name column BY DESIGN:
  fiscal year + dimension value ARE a book's identity; naming is the
  engine's job, not the spreadsheet's.

## v2.37.1 — 2026-07-22

### One-click region preset (site-level, zero manual edits)
- Menu Setup gains **Region preset**: 🇸🇦 KSA (shows VAT Return, Zakat, Export
  Packs; hides GST; western digits) and 🇮🇳 India (shows GST; hides VAT/Zakat/
  Packs; lakh/crore digits). One click + Save applies the tab visibility AND
  the site-wide number format for every user of the site.
- The site number format is stored in the menu settings and applied on load
  for all users — unless a user explicitly picked their own format in the
  theme panel, which always wins for that user.

## v2.37.0 — 2026-07-22

### Budget bulk import (KSA + India, same engine)
- **⬇ Template** in the Budget tab: styled xlsx with every cost center × every
  source row × M1–M12 (M1 = the company's fiscal-year first month — Jan for
  KSA, Apr for India). **⬆ Import** parses the filled file in the browser and
  writes it in one pass: one DRAFT book per cost center (created or updated)
  plus all cells, with a validation summary — unknown row keys skipped,
  dimension values checked against ERP, warnings listed. Departments,
  projects and custom dimensions import through the same endpoint
  (dimension_type parameter).

## v2.36.1 — 2026-07-22

### One-click T-format from the existing P&L
- New "⚡ Create T-format copy of this report" button in the Rows designer
  (visible while the report is Vertical). Clones the definition, switches it
  to T-Account and AUTO-CLASSIFIES every row's T-side from the vertical
  structure: Revenue sections → Trading credit ("Other …" income → P&L
  credit), Cost-of-sales sections → Trading debit, remaining expense
  sections → P&L debit, the Gross Profit formula → GP balancer, Net
  Profit/Income → NP balancer; total formulas excluded (the T view computes
  side totals). Bilingual keywords (إيراد/تكلفة/مجمل/صافي) recognised.
- The copy is fully editable — heuristics are the starting point; fine-tune
  any row's T-side, labels, headings and positions in the designer as usual.

## v2.36.0 — 2026-07-21

### India Pack
- **GST tab** (Compliance → GST (India)): GSTR-3B-style summary — Output tax
  vs Input Tax Credit per head (CGST, SGST/UTGST, IGST, Cess), net payable,
  outward/inward taxable values from invoices, GSTIN from the Company tax_id,
  voucher drill per head, CSV with the standard header. Detection follows the
  ERPNext India account-naming convention from the GL.
- **Export Packs**: two new sheet components — **GST Sales Register (B2B)**
  and **GST Purchase Register (ITC)** — invoice-level with party GSTIN and
  per-invoice CGST/SGST/IGST/Cess split read from the invoice taxes tables.
  Build an India audit pack in the designer like any other.
- **Lakh/crore digit grouping**: theme panel now offers 1,234,567 vs
  12,34,567 (en-IN grouping) — applies app-wide including exports, persisted
  per user.
- KSA-only tabs (VAT Return, Zakat) can be hidden per site via Menu Setup.

### T-format Profit & Loss — already yours
- The traditional Indian two-column Trading and P&L exists since v1.9.48:
  Rows tab → Presentation format → **T-Account**; classify each row's T-side
  (Trading Dr/Cr, Gross Profit balancer, P&L Dr/Cr, Net Profit balancer) with
  inline "Less:" deductions (Sales less Returns). Labels, headings and
  positions are the standard rows designer. No code change needed.

## v2.35.2 — 2026-07-21

### Budget book ↔ filters, two-way sync
- The budget book is the MASTER of comparison scope: explicitly picking a
  cost-center / project / department book mirrors its value into the run
  filters (actuals, drills and KPI cards all scope to the budget's
  dimension); picking Total Company clears the mirrored dimensions.
- Combined with v2.35.1's filter→book auto-select, the sync is two-way:
  touch either side and the other follows, so a budget can never be compared
  against actuals of a different scope by accident.

## v2.35.1 — 2026-07-21

### Budget comparison — priority bug fixed + auto-select
- **The "budget not refreshing" bug**: when the Total Company book was active
  and the report had a primary budget axis, the engine summed the axis books
  FIRST and ignored the Total book's own cells — so creating a single
  cost-center book silently replaced the whole-company budget. Priority is
  now correct: the Total book's OWN cells always win; the automatic roll-up
  of cost-center books applies only when the Total book is empty.
- **Auto-select**: picking exactly one Cost Center in the run filters
  switches Compare-to to that centre's budget book automatically (when one
  exists for the FY); clearing the filter returns to the Total Company book.
- A "Budget source" caption under the Compare-to picker states exactly which
  book (or roll-up of N books) produced the budget column — no more guessing.

## v2.35.0 — 2026-07-16

### Budget books on any Accounting Dimension
- The New-book modal now offers **Custom (Accounting Dimension)**: pick the
  dimension (Branch, Business Division, Employee Cost Center, or any other
  Accounting Dimension configured in ERPNext), then its value — values load
  live from ERP. The comparison engine already honoured
  custom_dimension_fieldname; creation now sets it, so Actual-vs-Budget on a
  Business Division book filters actuals to that division automatically.

## v2.34.3 — 2026-07-16

### Bill-wise — always runnable
- With no parties selected, the Bill-wise report now runs for the TOP 20
  parties by absolute outstanding balance (button reads "Bill-wise report
  (Top 20)"), instead of sitting disabled. Tree or search selection narrows
  it as before; the hint explains the default.

## v2.34.2 — 2026-07-16

### Bill-wise — compact selection, report enablement made obvious
- Search results no longer spill across the page as a wall of chips: they
  open in a bounded, scrollable dropdown under the search box (click to add /
  ✓ to remove, Done to close). The selected parties collapse into a
  "Selected (N) ▾" popover with per-party remove and Clear all — the report
  starts right below the controls again.
- The Bill-wise report button shows the effective party count and, when it
  is disabled, a hint explains why: pick up to 20 parties via the tree or
  search — "All parties" is too many for a bill-wise statement.

## v2.34.1 — 2026-07-16

### "Account comparisons" checkbox
- The prior-year & growth values on account drill rows are now a display
  OPTION — a fifth checkbox next to % Growth / % of Revenue / % Achieved /
  Variance. Ticked by default; unticking returns drill rows to Actual + % of
  Revenue only, on screen and in every export. The choice persists per user.

## v2.34.0 — 2026-07-16

### Party tree (Summary + Bill-wise)
- New Customers/Suppliers TREE picker — grouped by Customer/Supplier Group,
  collapsible, searchable, group-level tick with indeterminate state, All /
  None shortcuts. Summary defaults to ALL selected; unticking filters the
  report. The same selection feeds Bill-wise (chips still add on top).

### ZATCA PDF — Arabic company heading fixed
- jsPDF's built-in fonts cannot render Arabic, so the taxpayer name printed
  as mojibake. The company heading is now drawn by the BROWSER (which shapes
  Arabic correctly) onto a canvas and embedded as a crisp centered image —
  any script works. Duplicate Latin 'Taxpayer' line removed.

### Export Pack — reconciliation block rebuilt
- The register footer is now a labeled mini-table (Reconciliation / Amount /
  VAT) whose arithmetic CHAINS: Invoiced in period − Deferred + Included from
  other periods = VAT for this return. Previously numbers landed under
  unrelated register columns and the base figure did not chain — confusing,
  now fixed.

### P&L account drill — comparison values
- Account rows under a source row now show REAL prior-year values (FY-1) and
  growth %, on screen and in all four exports, alongside Actual and % of
  Revenue. Budget and %ACH remain row-level by design: budget books bind
  amounts to report rows, not to chart-of-accounts entries.

## v2.33.0 — 2026-07-16

### Summary AR/AP Ageing — actual allocation (now the default)
- The summary ageing follows the LEDGER like Bill-wise: each payment settles
  exactly the invoice it was applied to (against_voucher from Payment Entry
  references); receipts/payments not applied to any invoice appear as
  negative amounts aged by their own date. Summary and Bill-wise now share
  the same allocation logic and can never disagree.
- New "Allocation" selector (persisted): **Actual (as linked)** — default —
  or **FIFO (estimate)** for ledgers where references are not maintained.
  The header badge and footnote state which mode produced the numbers.

## v2.32.1 — 2026-07-16

### Bill-wise — ACTUAL allocations + unallocated sections
- Allocation now follows the LEDGER, not FIFO: a payment or credit note is
  applied to exactly the invoice its GL row names in against_voucher (what
  ERPNext writes from Payment Entry references). Partial payments show one
  allocation row per referenced invoice with that bill's remaining balance.
- Receipts/payments with NO invoice reference are kept out of the bill flow
  (main rows marked "(unallocated)") and listed in a separate red-headed
  section at the bottom of each party — "Unallocated receipts — received from
  customer, not applied to any invoice" (AR) / "Unallocated payments — paid
  to supplier, not applied to any purchase" (AP) — with a total, on screen,
  in Print/PDF and in CSV.
- The summary AR/AP Ageing intentionally keeps FIFO (aggregate ageing);
  bill-wise is now the exact ledger truth.

## v2.32.0 — 2026-07-16

### VAT drill — per-invoice include/exclude checkboxes
- Every invoice row in a box drill has a checkbox (default: all counted).
  Unticking excludes the invoice from THIS return (governed VAT Adjustment,
  reason prompted, audit-trailed); excluded invoices move to a red-headed
  "Excluded from this return — VAT not payable this period" section at the
  bottom of the drill with their reasons, and can be re-included with one
  tick. Included-from-other-period rows show green. Return, Export Pack
  registers (green/red rows + reconciliation) and drill all stay consistent
  because they share the same adjustments engine.

### Export Pack — GL ledger sheet options
- "Print the opening balance row" toggle (on by default).
- Custom-ledger mode now offers a MULTI-SELECT of the company's leaf accounts
  instead of typing account names.

### Ageing — exclusions + Bill-wise Analysis
- "Excluded ▾" manager: parties under dispute / legal hold are kept off the
  AR/AP report — searchable add, one-click restore, persisted per side.
- New **Bill-wise** view: pick multiple customers/suppliers; each renders a
  stacked per-party statement (multi-ledger concept adopted for bills):
  documents in date order, FIFO payment allocation with Against Voucher,
  per-bill remaining balance, cumulative balance, party subtotal, and an
  "Open bills (aged)" table using the user's slabs. Print/PDF (colour-exact)
  and CSV included.

### Export format consistency (app-wide)
- New shared csvHeader standard: every CSV now opens with the same block the
  PDFs carry — Company / Report / Period / Generated (dd-mm-yyyy) — applied
  to VAT Return, Ageing, Bill-wise and Cash Flow CSVs; future reports use the
  same helper so no format is ever "naked" versus another.

## v2.31.0 — 2026-07-14

### Report exports mirror the screen (Excel / PDF / CSV / Print)
- Exports now reproduce the EXACT on-screen expand/collapse state: expanded
  source rows carry their account drill rows (indented, Actual columns) into
  every format; collapsed rows export collapsed. One shared matrix builder
  feeds all four formats, so they can never disagree.
- Export header now reads "<Company Name> — <Report Name>" instead of
  "Neotec Insight — …", and the duplicated company name is removed from the
  subtitle line (it stays when the scope differs from the company).

### Section-scoped expand / collapse
- New "Sections ▾" multi-select next to Expand all / Collapse all: tick any
  sections (Revenue, Cost of revenue, …) and Expand/Collapse selected acts on
  those sections' rows only.

### Formula row keys (report designer)
- Every non-section row now shows an editable KEY in the designer. Formula
  rows can be referenced by other formulas (rows evaluate top-to-bottom, so
  chaining like total_admin + total_ga + total_selling works) — and renaming
  a key automatically rewrites every formula that references it.

## v2.30.0 — 2026-07-13

### New Reports tab: Ageing (AR / AP)
- Receivables and payables aged per party, GL-based with **FIFO open-item
  allocation** — payments settle the oldest items first, and unallocated
  payments/advances appear as negative amounts aged by their own date
  (matching the client's manual workbook, including its negative rows).
- **User-defined slabs**: comma-separated boundaries (e.g. 30,60,90,120)
  aged in **days or calendar months** — the entered slabs persist per mode
  until the user changes them.
- **Top 5 / 10 / 20 / All** parties with an aggregated "Others" row and grand
  total; slab summary cards; ageing base switchable between due date and
  posting date; columns mirror the client workbook (Invoiced / Paid /
  Outstanding / slabs / Total Due); CSV export; advances shown in red
  parentheses.

## v2.29.0 — 2026-07-13

### VAT period adjustments — the accountant's green/red rows, governed
- New ⇄ Adjustments panel on the VAT Return: INCLUDE an out-of-period invoice
  in this return (e.g. a government/SWA invoice whose VAT falls due on
  payment, paid this quarter) or EXCLUDE/defer an in-period invoice (unpaid,
  VAT due in its payment quarter). Direction is inferred from the invoice
  date; a REASON is mandatory and every adjustment is stored per period with
  owner and timestamp — the audit trail the manual workbook approximated.
- The 16-box return recomputes with adjustments applied (both sales and
  purchase sides); a summary strip shows counts and the net VAT effect.
- Export Pack registers render included rows GREEN and deferred rows RED
  (visible but never totalled), and append an automated reconciliation
  footer: In-period + Included from other periods − Deferred = VAT for this
  return — the exact footer the accountant was building by hand, bilingual.
- New `Insight VAT Adjustment` DocType; validation refuses meaningless
  adjustments (excluding an out-of-period invoice, including an in-period one).

## v2.28.0 — 2026-07-13

### Export Packs — configurable audit workbooks (new Compliance tab)
- A PACK IS CONFIGURATION, NOT CODE: an ordered list of sheet components,
  each with schema-driven options. New client requirement → new pack in the
  designer, no build. New sheet types added to the backend catalog appear in
  the designer automatically.
- Sheet component catalog: **VAT Return (16 boxes)** · **Sales VAT Register**
  (invoice- or item-level, customer VAT numbers from tax_id, credit notes as
  negatives) · **Purchases VAT Register** (Purchase Invoices + non-invoice
  sources such as Expenses Entry from the strict-tagged Input VAT GL) ·
  **GL Ledger** (Output VAT / Input VAT tagged accounts or any custom account
  list, with opening row and running balance).
- Per-sheet column picker, bilingual EN/AR headers (or single-language),
  totals rows, dd-mm-yyyy dates, styled server-side workbook.
- Seeded default pack **"VAT Breakdown (Quarterly)"** replicating the live
  client's manual workbook sheet-for-sheet (return + item-level sales &
  purchase registers + both VAT GL ledgers). Seed is idempotent and never
  overwrites user edits.
- The ZATCA 16-box return tab is untouched — packs are additive.

## v2.27.1 — 2026-07-13

### VAT Return — account detection corrected (contamination fix)
- The old detector treated every Liability/Asset account containing 'ضريبة'
  as VAT: WHT accrual accounts (ضريبة الإستقطاع) fed Output VAT (that is why
  WHT journals like the Feb accrual appeared in the return), and the VAT
  settlement account (تسوية) pulled the quarterly ZATCA Sadad payment in as a
  large negative output line.
- Heuristics hardened: tax-named NON-VAT accounts (WHT/withholding/استقطاع,
  zakat, income tax, settlement/تسوية/Sadad) are excluded from auto-detection.
- NEW Classification tags: **Output VAT (sales)**, **Input VAT (purchases)**,
  **Not VAT (exclude)**. Tagging any account on a side switches that side to
  STRICT mode — only tagged accounts count, heuristics off. Accounts tagged
  as anything else are always excluded from VAT detection. Recommended for
  every client: tag the real VAT control accounts once and the return becomes
  fully deterministic.

## v2.27.0 — 2026-07-12

### Exports that look like the report
- **Styled Excel export** (server-side, openpyxl): the workbook mirrors the
  on-screen report — dark header, group bands, Sales/Returns bands, subtotal
  and grand-total styling, thousands separators, real date cells formatted
  DD-MM-YYYY, auto column widths — plus a letterhead block (company name,
  address, contacts, VAT number). Pivot exports keep the client-side path.
- **Print / PDF with colours and letterhead**: print output now embeds the
  selected ERPNext Letter Head (header + footer HTML) and forces
  print-color-adjust so band colours survive into printed pages and
  browser-saved PDFs. Generated date on every print.
- **Letterhead picker in the Studio toolbar** — this is where the user defines
  the printed header. Designs are managed in ERP under "Letter Head"; the
  choice persists per user and drives Print/PDF and Excel alike.

### Dates
- Filter values on Date/Datetime fields accept the formats humans type:
  01012026, 010126, 01/01/2026, 1-3-26, 31.03.2026, ISO — normalised
  day-first (dd-mm-yyyy) unless the first token is 4 digits (ISO). Fixes the
  "417: not a valid date string" on prompted parameters.
- The parameter prompt shows native DATE PICKERS for Date fields.
- Date columns render dd-mm-yyyy on screen, in print and in Excel.

### Usability
- Saved reports now appear as cards on the "Pick a document to begin" empty
  state — one click to open, no digging for the Open-saved dropdown.

## v2.26.0 — 2026-07-12

**BI intelligence release: Account Classification Studio, the Dataset wizard
with live preview, prompted report parameters — and the ERP menu fix.**

### Account Classification Studio (🏷 in Financial Health)
- Tag any account once; every report obeys: COGS → Gross Margin, Inventory /
  Payable Days, Cash Conversion Cycle; Cash / Investing / Financing /
  Provision → Cash Flow buckets and the Zakat base. User tags OVERRIDE
  account_type and every name heuristic (resolution: your tag → account_type
  → auto), fixing the classic untyped-direct-costs CoA without touching
  ERPNext. Stored per company in the new `Insight Account Tag` DocType.
- CUSTOM labels — management's own vocabulary ("Direct Project Costs") —
  taggable now, summarised via the new label_summary endpoint, and the
  foundation for the v2.27 Management P&L layout designer.

### Dataset wizard (Studio → Datasets → New dataset)
- Model straight against the DocType meta: explicit aggregation per measure
  (sum/avg/min/max/count), proper business names, deliberate dimensions,
  Submitted-only base filter — and a LIVE PREVIEW on real data before saving
  (new preview_dataset endpoint, same validation/permission path as
  run_dataset). "Save as Dataset" from the Builder remains as the shortcut.

### Prompted report parameters (Studio Builder)
- Any filter can be marked "Ask": opening the saved report prompts for those
  values before running — reusable parameterised reports (date range,
  customer, cost centre) without rebuilding. Parameters persist in the report
  config; schedules use the stored defaults.

### Fixes
- ERP menu: the v2.24.0 nav switched to overflow-x:auto, which clipped the
  ERP dropdown invisible. Nav now wraps instead of scrolling; the menu opens.

## v2.25.1 — 2026-07-10

### Colour themes — expanded pack + instant image palettes
- Six new presets (12 total): Rose Quartz, Graphite Steel, Sandstone Coffee,
  Teal Oasis, Burgundy Reserve, and Indigo Night (a second dark theme) —
  alongside Classic, Desert Gold, Emerald Riyadh, Royal Violet, Ocean Blue and
  Midnight.
- "Or from any image": pick ANY image file (brand artwork, brochure, photo)
  and the palette generates instantly through the same extractor as the
  Company-logo option. The image is read locally in the browser (FileReader →
  canvas) — it is never uploaded. Generated palette persists like any theme.

## v2.25.0 — 2026-07-10

### Menu setup — manage the navigation from the frontend
- New ☰ button (visible to users with edit access) opens the Menu Setup
  modal: reorder sections and tabs (arrow controls), rename sections, move
  tabs between sections, hide tabs, create new sections, and Reset to default.
- Layout is stored SITE-WIDE in the new `Insight Menu Settings` Single DocType
  (write gated to System Manager / Accounts Manager); everyone sees the
  arranged menu on next load.
- Robust merge on boot: saved order wins; tabs unknown to the running build
  are dropped; tabs added by newer versions are appended to their default
  section automatically — a stale saved layout can never hide new features or
  break the shell. At least one visible tab is enforced on save.

## v2.24.1 — 2026-07-10

### Navigation — two-level menu (replaces the dropdown grouping)
- Row 1 = SECTIONS: CFO Briefing · Dashboard · Reports · Studio · Analysis ·
  Compliance · Operations. The active section carries an accent underline.
- Row 2 = the active section's tabs, ALWAYS VISIBLE as a sub-menu strip (pill
  tabs with the section name as a label) — nothing hidden behind dropdowns:
  Reports → Financial Reports / General Ledger / Cash Flow / Visuals;
  Analysis → Financial Health / Group; Compliance → VAT Return / Zakat;
  Operations → Bank / People. Single-tab sections show no sub-row.
- Clicking a section returns to its last-visited tab. Utilities (theme dots,
  language, backup, ERP) stay right-aligned in row 1.

## v2.24.0 — 2026-07-10

**Phase 2: the semantic layer, live cross-filter dashboards, scheduled
distribution — plus the Zakat tab and a grouped navigation redesign.**

### Semantic layer — Insight Dataset
- New `Insight Dataset` DocType: a governed model over a base DocType with
  named MEASURES (field + aggregation, defined once) and DIMENSIONS, plus base
  filters baked into every query. "Net Revenue" now means one thing everywhere.
- Studio gains a third mode — **Datasets** — an explorer that aggregates any
  combination of a dataset's measures by any of its dimensions instantly
  (chart + table + totals). "Save as Dataset" turns the current query builder
  state into a dataset in one click.
- All dataset queries run through frappe.get_list (user permissions enforced)
  with every fieldname validated against meta before touching SQL.

### Live dashboards — cross-filtering
- Clicking any bar / slice / point on a Studio Dashboard tile broadcasts that
  category as a filter to EVERY tile; chips show active cross-filters. The
  backend silently drops the filter on doctypes that lack the field, so
  heterogeneous tiles coexist safely.
- Dashboard-level date range broadcasts posting_date to all tiles.

### Scheduled distribution
- New `Insight Report Schedule` DocType + full implementation of the
  previously stubbed daily scheduler: Daily / Weekly (weekday) / Monthly
  (day-of-month, clamped) cadences, dispatched on the long queue.
- Delivery: email with XLSX or CSV attachment (openpyxl), grand totals in the
  body — and an optional WhatsApp text summary via the WhatsApp Business Cloud
  API when site_config provides whatsapp_token / whatsapp_phone_id (silently
  skipped otherwise). Manage from Studio → Schedules; "Run now" for testing.

### New tab: Zakat (Compliance)
- Zakat base estimation by the equity (indirect) method: equity excl. profit,
  adjusted net profit, long-term funding & provisions, less net fixed assets /
  CWIP / long-term investments — each expandable to account level. Base
  floored at adjusted profit per ZATCA practice (raw base shown when the floor
  applies). Hijri 2.5% / Gregorian 2.577683% toggle. Clearly labelled as a
  preparation estimate for advisor review.

### Navigation redesign
- The 13-button flat bar is now grouped: Reports · CFO Briefing · Dashboard ·
  Studio stay direct; **Statements** (General Ledger, Cash Flow),
  **Compliance** (VAT Return, Zakat), **Analytics** (Financial Health,
  Visuals, Group), **Operations** (Bank, People) become dropdowns whose
  trigger shows the active tab's name. Utilities (theme, language, backup,
  ERP) sit right-aligned; the theme button now renders three colour dots in
  pure CSS — no icon-font dependency.

## v2.23.0 — 2026-07-10

**Studio → BI Phase 1, Cash Flow statement, and the Colour Theme pack.**

### Studio
- **Child-table sources.** Line-level doctypes (Sales Invoice Item, Purchase
  Invoice Item, …) are now first-class report sources, scoped to their primary
  parent via parenttype and permission-checked against the parent DocType. A
  synthetic `Parent (…)` link exposes every parent field (customer, dates,
  status) as joined columns — product-mix and item-margin reporting unlocked.
- **Time Intelligence.** One click computes MTD, prior-MTD, QTD, YTD,
  prior-year YTD, rolling 12M and prior 12M for up to six measures, with MoM%,
  YoY% and Δ12M% server-side; windows respect the ERPNext Fiscal Year (KSA
  Jan-start supported), optional split by the Group-by field.
- **Chart drill-through.** Click any bar, point or slice to drill into its
  underlying rows; a drill chip shows the active drill and clears it.

### New tab: Cash Flow
- Statement of Cash Flows (indirect method) assembled from the GL: net profit,
  depreciation add-back, working-capital changes, investing, financing — each
  section expandable to account level, reconciled to the actual bank & cash
  movement with any residual shown explicitly as Unclassified (never hidden).
  Opening entries and Period Closing Vouchers excluded. CSV export.

### Colour themes
- **Theme pack:** Insight Classic, Desert Gold, Emerald Riyadh, Royal Violet,
  Ocean Blue, Midnight (dark) — applied live via the CSS design-token system,
  persisted per user.
- **Theme from your company logo:** Insight samples the Company logo, extracts
  the dominant brand colours (saturation-weighted hue quantisation), and
  generates a full matching palette — accent family, tints, and
  brand-tinted surfaces. One click per company in the new palette picker.

# 2.21.2
- VAT Return: input VAT is now detected on ALL VAT control accounts (by name, not only accounts flagged account_type=Tax), so input VAT posted by Payment Entries, Journal Entries and custom expense-entry apps is included — previously only Purchase Invoices were counted. Added an 'Other input VAT (non-invoice)' reconciliation line so boxes 7-11 tie back to the GL total in box 12.

# 2.21.1
- AI analysis (Financial Health) and Ask AI now fail gracefully when the AI endpoint is unreachable: instead of a hard 417 error, they return an actionable message and log quietly. Note that 'host.docker.internal' only resolves in local Docker; on Frappe Cloud set a publicly reachable AI Endpoint in Insight AI Settings or turn AI off.

# Changelog — Neotec Insight

All notable changes are recorded here. Versions follow the package
`__version__` in `neotec_insight/__init__.py`, which is what the in-app badge
and Frappe Cloud report.

## [2.21.0] — 2026-06-24

### Added — Default Row Expand on every report; selectable backup
- **Default Row Expand** (Expanded / Collapsed) is now on-screen in the
  **Profit & Loss Statement**, **Balance Sheet**, and **Trial Balance** views too
  (it was already on Consolidated P&L), applied on each run across Period,
  Dimension and Combo. (Layout / P&L Drill is P&L-specific, so it stays on the two
  P&L reports.)
- **Backup is now selectable.** The Configuration backup lists each area —
  report definitions, account map, mapping rules, budgets, equity, dashboards,
  variance notes, quick links, AI settings — each with its record count, and you
  tick only the areas you want. Ideal for test environments where only part of
  the setup matters. Backend `export_configuration(sections)` +
  `config_section_counts`.
## [2.20.0] — 2026-06-24

### Added — Layout option in the Profit & Loss Statement combo
- The standalone **Profit & Loss Statement** report (a separate runner from
  Consolidated P&L) now has the **Layout** selector in its Combo view: **Cross-tab**
  (the existing two-dimension pivot) or **P&L Drill (with subtotals)**, which
  renders the hierarchical P&L via `pl_hierarchy` using the chosen outer/inner
  dimensions and the view's date range, finance book, and dimension filters.
- Note: Layout/P&L-Drill is P&L-specific, so it is intentionally not added to the
  Balance Sheet or Trial Balance statement views (a P&L drill doesn't apply there).
## [2.19.0] — 2026-06-24

### Added — on-screen "Default Row Expand" at the report header
- The Expanded/Collapsed choice (previously only in the report definition) is now
  a live selector in the Reports filter strip. The user decides on screen; it
  drives both the period **Matrix** drill and the **P&L Drill** hierarchy, and
  re-applies when toggled. Still initialises from the definition's default.

### Note — Layout in every view (from v2.18)
- The **Layout** selector (Standard / Cross-tab / P&L Drill with subtotals) is
  available across all report sub-tabs, not just Combo. Picking a pivot layout
  switches into the Combo presentation; Standard keeps the current view.
## [2.18.0] — 2026-06-24

### Added — on-screen row expand/collapse + Layout in every view
- **Expand all / Collapse all** controls now sit above the report matrix, so you
  decide on screen whether rows start expanded or collapsed — overriding the
  definition's "Default Row Expand" without editing the report.
- **Layout** (Standard / Cross-tab / P&L Drill with subtotals) is now available
  in **every view** (Period, Dimension, Years, Combo), not just Combo. "Standard"
  keeps the current view; choosing a pivot layout switches into Combo.
## [2.17.0] — 2026-06-24

### Added — people-liabilities line in the CFO brief
- The CFO morning brief now shows a single **People liabilities** figure —
  **EOSB + annual vacation + ticket + insurance** — as a headline stat and a
  ranked alert that breaks the total down by component. Ticket/insurance are
  included when their source is configured (People → Configure sources),
  otherwise the alert notes which sources are unset.
## [2.16.0] — 2026-06-24

### Added — app-wide Print / PDF
- Print/PDF is now a **shared utility** (`utils/printDoc` + a reusable `PrintBar`
  toolbar) with the **definable letterhead** (organisation name, address, logo —
  saved once, used everywhere) and **Portrait/Landscape** that adjusts the
  full-width header to the page.
- Any report can print two ways: custom HTML (used by the **Bank Reconciliation
  Statement**, including the balance bridge) or an on-screen element carrying the
  app styles. The **People & Payroll** view now prints with the same header.
- The main Reports tab keeps its existing letterhead export. Future reports get
  print by dropping in `<PrintBar/>`.
## [2.15.1] — 2026-06-24

### Changed — clearer "Recent payroll runs"
- Added a **Month** column (e.g. "Apr 2026") so runs are easy to read, plus the
  **payroll run ID** and a **For** column (branch/department or frequency) so
  multiple runs in the same month are distinguishable.
## [2.15.0] — 2026-06-24

### Added — bank reconciliation balance bridge (book → bank)
- The Report tab now shows the auditor-grade **balance bridge** above the
  statement: starts from the **GL (book) balance**, adds back **payments issued
  but not presented**, removes **deposits in transit**, and adjusts for
  **bank-side items not yet booked** (charges/credits) to arrive at the
  **expected bank statement balance** — all computed from posted data.
- Enter the **actual statement closing balance** to get the **difference**
  (green ✓ at zero, red ⚠ otherwise), pinpointing anything unaccounted.
- The bridge is included in the **printed/PDF statement**, completing the
  classic Bank Reconciliation Statement (bridge + detailed lines).
- New endpoint `reconcile.reconciliation_bridge`.
## [2.14.0] — 2026-06-24

### Fixed
- **Misleading payroll variance.** When no salary slips exist for the selected
  period (e.g. the current month before payroll is run), the variance no longer
  shows a large negative "paid below master". It now reads "—  payroll not
  processed yet" with guidance to pick a completed period.

### Added — people provisions (vacation, ticket, insurance)
- **Annual vacation provision** — Saudi entitlement (21 days <5y, 30 days ≥5y;
  overridable) valued on each active employee's daily wage.
- **Annual ticket provision** and **Insurance provision** with a **configurable
  source**: read an Employee numeric field, a Salary Component (annualised ×12),
  or a fixed amount per employee. "Configure sources" panel with pickers;
  choices saved in settings. Shows "not set" until configured.
## [2.13.0] — 2026-06-24

### Added — People tab: period selector, defined-vs-processed, slab-wise EOSB
- **Period selector** (this/last month, this/last quarter, half-year, YTD, last
  12 months) scoping the salary figures, with the resolved date range shown.
- **Defined (master) vs Processed (actual) vs Variance**: defined payroll comes
  from the active Salary Structure Assignment (committed per contracts),
  processed from submitted Salary Slips (actuals), plus **Additional Salary** for
  the period and the **variance** (actual − defined) with a plain-language read
  of what's driving it (overtime/off-cycle vs LOP/joiners-leavers).
- **EOSB provision is now slab-wise**: tap the card to expand a per-employee
  table — years of service, base wage, the ½-month×first-5-years slab, the
  1-month×beyond-5-years slab, and the per-employee total, with slab subtotals.
- Next-payroll in the CFO brief now uses the **defined (master)** total as the
  forward commitment.

## [2.12.0] — 2026-06-24

### Added — People (HR) tab + payroll/accruals in the CFO brief
- New **People** tab: headcount (with Saudization % when nationality is on file),
  monthly payroll cost, next payroll, **accrued unpaid salary**, **EOSB
  provision** (Saudi Labour Law: ½ month/yr first 5 years, 1 month/yr after, on
  each active employee's latest base wage), headcount by department, and recent
  payroll runs. Reads Frappe HR (Employee, Salary Slip, Salary Structure
  Assignment, Payroll Entry); shows a clear notice if HR isn't installed.
- The **CFO morning brief now reflects payroll**: next-payroll vs cash (flagged
  High when payroll exceeds cash), accrued unpaid salary, and the EOSB provision
  — so salaries and accruals move the CFO dashboard, not just the HR view.

## [2.11.0] — 2026-06-24

### Added — CFO morning brief (CFO "brain", stage 1)
- New **"What needs your attention"** panel at the top of CFO Briefing. A
  deterministic engine (`cfo.morning_brief`) computes the facts a CFO checks
  first — **cash & runway, overdue receivables (worst-aged, top debtors),
  payables due soon, VAT payable, revenue MoM/YoY, gross margin, unreconciled
  bank items** — straight from posted GL/AR/AP/VAT/bank data.
- It then **ranks what matters** into severity-tagged alerts (High/Medium/Low)
  with a recommended action each, and writes a short **CFO narrative**. The
  narrative is generated **locally via Ollama** when configured, with a
  deterministic fallback — no data leaves the server.
- This is stage 1 of the CFO brain; cash-flow forecast, margin cause-analysis,
  and a threshold/alert engine follow.

## [2.10.0] — 2026-06-24

### Added — printable reconciliation statement with definable header
- **Print / PDF** button on the reconciliation report. Opens a clean,
  print-ready Bank Reconciliation Statement and triggers the browser print
  dialog (save as PDF from there).
- **Definable header** ("Define header"): organisation name, address/sub-header,
  and logo URL — saved in settings and rendered full-width on the printout, so
  it adjusts to the page in either orientation.
- **Portrait / Landscape** selector; the page (`@page size`) and the full-width
  header + table reflow to the chosen orientation.

## [2.9.2] — 2026-06-24

### Changed — cleared date sourced from the bank statement
- The reconciliation report's **Cleared Date** now comes from the imported bank
  line's **value date** (when it actually cleared on the statement) rather than
  the often-empty voucher clearance_date — so it is never blank for a reconciled
  row.
- **Confirm** and **Book charge** now stamp the voucher's `clearance_date` with
  the bank value date, keeping ERPNext consistent. Added **"Sync cleared dates
  to vouchers"** (`backfill_clearance`) to stamp already-reconciled vouchers.

## [2.9.1] — 2026-06-24

### Added — Bank Reconciliation Statement (document view)
- The Report tab now shows, below the KPI cards, a **document-style Bank
  Reconciliation Statement**: each bank line with its value date, bank
  reference, amount (in/out), the **reconciled document type and number**
  (Payment Entry / Journal Entry), the **document date**, **cleared date**,
  party, and status (Reconciled / Open). Open items are highlighted.
- Backed by `reconcile.reconciliation_report` (period-filterable), suitable as
  the CEO/CFO bank-reconciliation evidence document.

## [2.9.0] — 2026-06-24

### Added — fee/VAT split, reconciled view, reconciliation report
- **Bank fee handling.** Fee lines (INSTANT PAYMENT FEES / BANK FEES) share the
  transfer's reference, so they previously matched the transfer's entry with a
  wrong amount. The matcher now detects them and proposes **"Book charge"** —
  posting a Journal Entry that debits **Bank Charges** and **Input VAT
  (recoverable)** and credits the bank, then reconciles the fee line to it.
- **Account pickers** for Bank Charges and Input VAT in the Reconcile tab,
  remembered (Insight AI Settings) and used when booking fees.
- **Reconciled view** — toggle to see what's matched (bank line → voucher) with
  an **Unmatch** button to undo.
- **Report sub-tab** — bank reconciliation status: reconciled %, open items,
  bank charges, **recoverable input VAT (ZATCA)**, incoming/outgoing for the
  period. Backed by `reconcile.reconciliation_summary`, ready to feed the
  CEO/CFO views.

## [2.8.0] — 2026-06-24

### Added — reconciliation matcher (Milestone 2, part 2)
- New **Reconcile** sub-tab in the Bank view. For each unreconciled Bank
  Transaction it proposes candidate vouchers — **Payment Entries and Journal
  Entries** — ranked in confidence passes:
  1. **Exact reference** — statement REF == Payment Entry Reference No / Journal
     Entry Cheque No.
  2. **Cited invoice** — an incoming line naming a Sales Invoice (SINV …) matches
     that invoice's Payment Entry.
  3. **Amount + date** — same amount and direction within an adjustable window
     (Tight −1/+3, **Standard −3/+7**, Wide −7/+14), ranked by date closeness,
     with a bonus when the beneficiary IBAN matches.
- **Propose-only**: nothing is reconciled until you click **Confirm** on a match.
  Confirming submits the Bank Transaction (if it was a draft) and allocates it to
  the chosen voucher; **Unmatch** undoes it.
- Statement import now stores the invoice ref + counterparty IBAN in the Bank
  Transaction description (feeding passes 2–3) and **submits** transactions on
  import so they are reconcilable.

## [2.7.1] — 2026-06-24

### Fixed — account statement (Excel) parsing
- Statement Import now **locates the real header row** instead of assuming row 1,
  so bank exports with a title/summary preamble (client, account number, balance)
  parse correctly. Handles merged-cell column gaps, `SAR` prefixes on amounts,
  and newlines inside cells; pulls the **account number from the preamble** for
  bank-account matching; cleans `REF`/Arabic noise from references.
- Validated end-to-end on the real Riyad Bank Excel export: **124 transactions,
  all reconcile against the running balance (0 mismatches)** — vs ~85% from PDF.
- Preview now shows a **running-balance reconciliation check** (✓ all reconcile,
  or a warning with the mismatch count) as a parse-confidence signal.

## [2.7.0] — 2026-06-24

### Added — current-account statement support (Statement Import)
- Statement Import now auto-detects and parses **current-account statements**
  (Value Date / Details / Reference / Transaction Type / Credit / Debit /
  Balance) in addition to merchant settlement files. CSV + Excel (PDF export is
  not reliable across bank layouts — tested on a 13-page Riyad statement at ~85%
  via coordinates, so CSV/Excel is recommended).
- Per-line normalisation: direction from Credit/Debit, **bank fee + VAT-on-fee
  extracted** from fee-line narration, **Sales Invoice references** (SINV …) and
  counterparty IBANs captured, and **fee lines grouped with their transfer** by
  shared reference (one entry ↔ transfer + fee line).
- Account statements import as one **Bank Transaction per line** (deposit=credit,
  withdrawal=debit), idempotent on reference. The UI shows incoming/outgoing
  totals, fees, VAT, and invoice-citing counts before import.

### Notes
- These are the inputs the reconciliation **matcher** will consume next: group
  by reference (covers transfer+fee), match outgoing to Payment Entries and
  incoming to Sales Invoices, validate against the running balance.

## [2.6.1] — 2026-06-24

### Fixed
- Re-reading an existing slip now **re-classifies its direction** under the
  current logic instead of returning the stale saved value (slips read before
  the v2.6.0 classifier could show the wrong direction). Manual ▴/▾ corrections
  are preserved and never overwritten.

## [2.6.0] — 2026-06-23

### Added — inward/outward direction classifier
- Slips are now classified **Incoming vs Outgoing** by anchoring on the
  company's own identity: account numbers + IBANs read from **company Bank
  Account records**, plus name tokens (IRSAA / ارساء, editable in AI Settings).
  Arabic is NFKC-normalized so presentation-form text still matches. Rule: if
  the company is the **beneficiary/recipient** -> Incoming; if it's the payer /
  statement holder -> Outgoing; if it can't be identified -> left unconfirmed.
  Validated on the three live slips: SNB & Riyad -> Outgoing, Alinma -> Incoming
  (previously all showed as payments).
- Applied authoritatively on the text path and injected into the LLM/vision
  prompt; the basis is shown in the review panel with one-click **Out/In**
  override (`set_slip_direction`).

## [2.5.0] — 2026-06-23

### Added — Statement Import (Milestone 2, part 1)
- **Statement parser** (`statement_reader`) for bank/merchant statements (CSV +
  Excel; PDF rejected with guidance to use CSV/Excel). Tolerant header mapping,
  DD/MM/YYYY and thousands handling. Validated on a real BSF merchant
  e-statement: 31 card transactions → 2 settlement batches with correct gross /
  fees / VAT / net.
- **Batch summarisation** — lines grouped into settlement batches (the unit that
  hits the bank); net deposit = gross − fees − VAT.
- **Import to ERPNext Bank Transactions** — `preview_statement` (review, no
  writes) and `import_statement` (creates Bank Transactions per batch deposit,
  or per transaction), idempotent on reference. Bank account matched by account
  number or picked.
- **Bank tab: "Statement Import" sub-tab** — upload, preview batches with
  gross/fees/VAT/net, pick the bank account, import. Sits beside the Slip Reader.

## [2.4.1] — 2026-06-23

### Changed
- Bank tab: slip amounts are now colour-coded by direction — **payments
  (outgoing) in red, receipts (incoming) in green**, with a small ▴/▾ marker —
  in both the list and the review panel.

## [2.4.0] — 2026-06-23

### Added — reader review: descriptions, account pickers, image & Excel
- **Description / narration captured and shown.** Slips without a clean
  beneficiary field (Riyad utility bill, Alinma transfer) now surface their
  Detail/Narration/Description text, plus a "Show full slip text" view, so the
  user can read the context and choose the account.
- **Account picker** ("book against") — searchable leaf GL accounts; and a
  **Bank account picker** (source / paid-from). Both persist on the slip and
  flow into the staged Payment Entry (paid_from from the bank account's GL
  account; paid_to from the chosen account when there's no party).
- **Image reading** — scanned/image slips now go through the Ollama vision model
  (Qwen2.5-VL): OCR + structure in one call, Arabic + English.
- **Excel reading** — `.xlsx/.xls` single slips are flattened and structured.
  (Multi-row bank *statements* belong to reconciliation, Milestone 2.)
- **Duplicate guard** — re-reading a slip with a bank reference already staged
  returns the existing slip instead of creating a second.

## [2.3.1] — 2026-06-23

### Fixed
- **Stage Draft Payment Entry: "Source Exchange Rate is mandatory" (417).**
  `stage_draft_payment_entry` now sets `source_exchange_rate` /
  `target_exchange_rate` (1.0 for same-currency payments in a same-currency
  company; the slip's own rate or a looked-up rate otherwise) and the paid
  from/to account currencies, so the draft Payment Entry validates and is
  created. (ERPNext runs the exchange-rate check even under ignore_mandatory.)

## [2.3.0] — 2026-06-23

### Added — Bank tab in the Insight app
- A **Bank** tab in the Insight navbar: upload a slip, see it parsed, review the
  extracted fields, pick the Supplier/Customer from a rich search dropdown, and
  **Stage Draft Payment Entry** (opens the draft for approval). Lists recent
  staged slips with status. This is the in-app home the reader was missing; the
  reconciliation engine (Milestone 2) will live in the same tab.

## [2.2.0] — 2026-06-23

### Added — Bank Slip Reader (Milestone 1, engine)
- **`bank_reader` pipeline** — reads a bank transfer/payment slip and stages it
  for approval, end to end:
  - **Extraction:** PyMuPDF for digital PDFs; vision path (Ollama Qwen2.5-VL)
    reserved for scanned/image slips.
  - **Structuring:** LLM-first via local **Ollama** (open-source, on-prem,
    PDPL-safe) returning the normalized slip schema, with a deterministic
    label-based **fallback** so the reader works offline. Validated on three
    live KSA slips (Riyad Bank 200.00 · SNB 12,051.75 · Alinma 13,566.15) —
    amounts, fees, VAT, bank, and reference all parse correctly.
  - **Staging:** `read_slip(file_url)` creates an `Insight Bank Slip`
    (status=Extracted); `stage_draft_payment_entry(slip)` creates a **draft,
    unsubmitted** Payment Entry carrying the bank reference — nothing posts
    without human approval.
- **Model picker:** `list_ollama_models()` returns the models actually pulled
  on the Ollama host; a "Fetch Ollama Models" button in Insight AI Settings
  lists them and one-click assigns text/vision slots (no typed tags).
- **Party picker:** `search_parties(party_type, txt)` returns full
  supplier/customer detail (name, tax id, group, currency, contact) for the
  review dropdown, plus `party_type`/`party` fields on the slip — the user's
  pick drives the draft entry's party instead of a fragile name match.
- **Embedded in Payment Entry & Journal Entry.** A "Read Bank Slip" button on
  both forms (via `doctype_js` hooks) uploads a slip, auto-fills the document
  (`read_slip_into` returns a per-doctype field map: amount, reference,
  dates, remarks), and for Payment Entry opens the rich party dropdown to set
  Supplier/Customer. Works the same in one app — no separate app needed to hook
  the core accounting documents. Each fetch also stages an Insight Bank Slip for
  the audit trail / reconciliation reference.
- **Ollama config** added to Insight AI Settings (URL + text/vision models),
  overridable via `site_config`. No keys, no cloud, data stays on-prem.
- Declares **PyMuPDF** as an app dependency.

## [2.1.0] — 2026-06-23

### Added — Bank milestone (foundation)
- **`Insight Bank Slip` doctype** — the normalized staging schema for bank
  transfer/payment slips read from PDF/image/Excel. Captures direction, amount,
  fee, VAT, computed total, currency + conversion, source & counterparty
  accounts, value/processing dates, purpose, and crucially the **bank
  reference** that becomes the reconciliation key. Links to the Payment Entry /
  Journal Entry / Bank Transaction it produces. Validated against three live KSA
  bank slips (Riyad Bank, SNB, Alinma).

## [2.0.2] — 2026-06-23

### Fixed — frontend updates now actually reach the browser
- **Cache-busting of the main bundle.** The Vite build emitted the entry and CSS
  at fixed names (`index.js` / `index.css`), and `insight.html` referenced those
  exact URLs — so after every deploy the browser kept serving the *cached* old
  bundle. Backend changes appeared immediately while anything frontend (the
  version badge, the P&L Drill, Arabic edit controls) stayed frozen. Entry and
  CSS are now content-hashed (`index-<hash>.js` / `index-<hash>.css`) and the
  generated `insight.html` references the hashed names, so each deploy forces a
  fresh fetch. This is the fix for "version not updating / changes not
  reflecting" on the UI.
- **Version badge now reflects the real build.** The badge was a hardcoded
  string (`v1.9.96`) in `App.tsx`, so it never changed regardless of the actual
  version — which made it look like deploys weren't landing even when the
  backend updated. It now reads the build version injected by Vite
  (`__APP_VERSION__` from `package.json`), so a successful frontend deploy shows
  the true version. `package.json` and `__init__.py` are both at 2.0.2.

## [2.0.1] — 2026-06-23

### Fixed / Hardened
- **`after_migrate` can no longer abort a site migrate.** Each default-seeding
  step now runs in isolation: a failure is logged via `frappe.log_error` and
  skipped instead of raising. Previously, one seed error would fail the whole
  bench's `bench migrate`, blocking the deploy rollout for every app on the
  bench. (No functional change when seeds succeed.)

## [2.0.0] — 2026-06-23

### Added
- **P&L Drill (Combo tab).** New hierarchical Profit & Loss drill-down:
  Primary dimension (e.g. Cost Center) → Secondary dimension (e.g. Intercompany)
  → P&L section (Revenue / Cost of Sales / Operating Expenses) → Account.
  Gross Profit, Net Profit and margins are computed at every node, with a
  grand-total strip, revenue-share per primary node, and Expand/Collapse.
  Backend: `report.pl_hierarchy` (single grouped GL query, read-only).
- **General Ledger account tree picker.** "Browse tree" opens the chart of
  accounts; tick a group to select all leaf accounts under it (resolved via
  nested-set lft/rgt), plus Select all / Clear. Backend: `report.account_tree`.
- **Arabic translation overrides.** New `Insight Translation Override` doctype
  + `ai.save_translation_override` / `ai.delete_translation_override`. In Arabic
  mode, account names show an inline ✎ editor; edits persist and apply
  immediately. An amber dot flags names still falling back to English.
  `ai.arabic_labels` now layers: user override → source field → English name.
- **Explicit EBITDA add-back tagging** wired end to end: the calculation now
  consumes `Insight EBITDA Addback` tags (explicit → typed Depreciation →
  bilingual/Islamic-finance keyword fallback), so EBIT/EBITDA are exact and
  naming-independent.
- **Integrity & coverage audit** for reports (coverage %, double-count, orphan
  mappings, empty rows, new members).
- **VAT Return:** ZATCA 16-box PDF export.

### Fixed
- **Trial Balance — group rows now reconcile to the totals.** Group rows show
  gross debit/credit per side instead of being re-netted, so the top-level group
  lines sum exactly to the column totals even when groups contain contra
  accounts (e.g. accumulated depreciation under Assets).
- **Trial Balance — ordering.** Rows are emitted in tree order with siblings
  sorted by account number (1, 2, 3, 4, 5, 6) instead of nested-set order.
- **General Ledger — stale results.** Clearing the account selection now clears
  the previous ledger output instead of leaving it on screen.
- **`run_trial_balance_multi_period` 500 (NameError: flt).** `flt` is now
  imported at module level in `report.py`.
- **CSRF endpoint.** Restored the missing `report.get_csrf` function header that
  was causing POST actions (e.g. saving add-backs, applying account types) to
  fail with 400.
- **VAT Return** box drill-down classification and export-country handling.

### Build / deploy
- `pyproject.toml` hardened with `[tool.bench.frappe-dependencies]`.
- Package version bumped to `2.0.0`.

[2.0.0]: https://github.com/jamunachi08/neotec_insight/releases/tag/v2.0.0
