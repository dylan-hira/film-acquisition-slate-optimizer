# Local acquisition workflow update — December 14, 2026

## Current executive interface update

The latest layout removes on-page worker logs, raw settings tables/JSON, and the
budget price-basis selector. **Advanced customization** combines additional
requirements and acquisition-price assumptions. New submissions consistently use
the upper estimate for budgeting, spending, and ROI; setting Upper / base to 1
uses base prices. Existing saved scenarios retain their original settings.
Server diagnostics remain available to the operator without appearing in the UI.

The written-brief input and extraction/review controls have been removed. Set
requirements manually; runtime validation, price assumptions, prediction assets,
and the existing optimizer remain unchanged. Film cards emphasize acquisition
spend and forecast box office; award/risk probabilities remain expandable.

The results headline gross-based forecast ROI: (forecast box office − assumed
acquisition cost) / acquisition cost. This excludes revenue sharing and other
costs, and does not represent net studio ROI. The selected price basis is used
consistently in the displayed spend, ROI, comparison table, and JSON export.

An editable target percentage produces the sentence "To target Y% gross-based
return, spend no more than X on acquisitions" using X = forecast / (1 + Y/100).
The target is saved per scenario but does not modify optimizer selection. Manual
runtime and scenario tests continue using recorded real Cannes predictions.

The original offline-parser implementation and its tests are retained as unused
historical code; the application no longer imports or exposes the parser. Model
text-feature generation is separate and remains required for inference.

The sections below document the earlier interface and its validation at that
time. Its text-brief controls and "hosting paused" status are superseded.

Hosting work is paused. This update continues the existing app and changes its
interface plus a new offline brief translator. Saved prediction models,
`optimizer_core.py`, backend inference, and the two inference dependency targets
are unchanged.

## Workflow

1. **Choose and score a festival slate.** Select the included lineup or upload a
   slate, run the existing prediction workers, and inspect coverage. Missing films
   remain visible. Predictions and technical verification logs are expandable.
2. **Define the studio’s acquisition brief.** Minimum and maximum runtime are
   adjacent in the main Hard requirements section. Both remain inclusive; unknown
   runtimes fail the filter and reversed bounds are rejected by the existing
   optimizer. Preferences rank feasible slates; they do not create requirements.
3. **Review and compare recommended slates.** Film cards show forecasts,
   probabilities, runtime, language, and hypothetical acquisition ranges. Every
   successful optimization saves its submitted settings, prices, selected films,
   and summary for comparison. The latest five successful scenarios for the current
   scored slate are retained in session memory. Failed optimizations retain prior
   successful scenarios. New prediction runs clear scenario history. Download a
   scenario to keep it beyond the browser session.

The native Streamlit theme uses warm surfaces, burgundy accents, serif headings,
and bordered groups. Fonts are local system families; no external font request
was added. Technical explanations stay expandable. Assumed prices, the profit
limitation, historical model overlap, and full-corpus text leakage remain labeled.

## Brief translation and API configuration

Inspection found no OpenAI/Anthropic/Azure/Gemini API-key environment variables or
project/global Streamlit secrets files at the standard inspected locations. No
credentials were printed. No LLM client, external parsing call, or paid resource
was introduced. Manual controls always work without an LLM.

`brief_parser.py` translates a small explicit language locally. Use semicolons,
new lines, or separate sentences, for example:

> We want three films; budget $10M; runtime 90–120 minutes; no Horror; prioritize awards

The flow is **extract → inspect settings and unresolved requests → apply → edit
structured controls → optimize**. Extraction changes no controls. Application
runs no optimizer. The structured form is the final source of truth.

Supported requests include exact film count, dollar/explicit USD budget, whole-
minute runtime bounds, available genre inclusion/exclusion, available original
languages, exact quoted eligible titles, price basis, award metric, and priorities.
“Prioritize awards” visibly proposes 5/5 for awards and retains other weights.
“Under 120 minutes” proposes 119; “at most 120” proposes 120. Lists replace the
corresponding control. Unspecified controls retain submitted values.

Only whole clauses match. “Prefer Drama” is not converted into a hard genre
filter. “Low risk” is not converted into an invented numerical ceiling.
Family suitability, rights availability, genre intersections, profit targets,
guaranteed awards, unknown titles, and other unrecognized clauses remain flagged.
Partial application requires explicit acknowledgment that unresolved requests
will not be enforced. Conflicts block application; editing the text invalidates
the old proposal until extraction is repeated. The manual form remains usable.

This is a constrained offline parser, not a general language model. The proposed
future LLM adapter should return allowlisted structured settings with supporting
phrases and unresolved requests, validate types/ranges/enums against the current
slate locally, and enter this same review flow. It must not execute code, infer
missing metadata, generate forecasts, or alter the optimizer. Provider selection,
credentials, disclosure of brief text, cost approval, and live API testing remain
future work; no automatic API fallback is enabled.

## Verification

Runtime and UX were implemented and tested before the brief interface was added.

- Cannes 2022 was rerun through real workers and the redesigned Streamlit UI:
  20/21 fully scored; default three-film optimum and numerical parity unchanged.
  Nostalgia retains its missing-metadata status.
- Eleven retained unittest tests cover parsing, unsupported and negated requests,
  exact vocabularies/titles, conflicts, strict/inclusive runtime limits, extraction
  without mutation, explicit application, final manual override, stale drafts,
  unresolved acknowledgment, runtime filtering/equal bounds/reversed bounds, and
  scenario snapshots and five-run retention. UI tests reuse recorded real Cannes
  predictions; they do not fabricate forecasts.
- The real Streamlit HTTP agent API checks scoring, 90–120 minute filtering,
  reversed-bound validation, extraction, application, manual override, and solving.
- Headless Chromium checks the actual browser/WebSocket flow through Cannes
  scoring, extraction, application, and recommendation display at desktop
  1440×1050 and mobile 390×844. No page JavaScript errors or mobile page overflow
  were observed. Screenshots were inspected locally.
- `ty check app.py brief_parser.py --python .venv` passes.
- Accessibility review: native labeled inputs, descriptive page title, meaningful
  dataframe descriptions, textual status explanations, and native responsive
  layouts. Measured theme contrast ratios: body/page 14.75, body/panel 13.06,
  white/primary button 8.69. This is not a claim of accessibility certification.

Reproduce from the `filmslate` folder:

```powershell
.\.venv\Scripts\python.exe -m unittest test_brief_parser test_ux -v
.\.venv\Scripts\python.exe validate_local.py
```

Keep the usual local server running for `validate_local.py`'s health check.
The UI tests need one successful recorded Cannes run under `validation_runs`;
run `validate_local.py` first on a fresh copy. Browser and HTTP development probes
and screenshots are in ignored private `validation_runs` storage. Development
tools live separately in ignored `.venv-dev`; model/UI dependencies were unchanged.

These checks do not establish predictive accuracy, leakage-free evaluation,
market-price validity, all upload paths, every constraint combination, simultaneous
users, hosted/Linux operation, or a live LLM integration. Earlier failed checks
are retained in local evidence (sandbox worker access and a test-fixture selection
issue); the completed checks use the final code. The temporary agent test server
is separate from the user's normal app and is stopped after verification.
