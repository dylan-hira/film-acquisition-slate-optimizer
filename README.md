# Film Acquisition Slate Optimizer

A DSO 585 team project exploring how a film distributor could evaluate and select a portfolio of independent films for acquisition.

## Project goal

Build a decision-support tool that combines film data, comparable titles, financial scenarios, and portfolio constraints to help evaluate potential acquisitions. The tool is intended to make assumptions and tradeoffs visible to a decision maker, rather than predict a film's profit with certainty.

## Planned approach

1. Assemble and clean film and market datasets.
2. Research comparable films and potential revenue streams.
3. Estimate downside, base, and upside outcomes for each candidate.
4. Select a slate subject to a budget and other user-defined preferences.
5. Present recommendations and assumptions in a dashboard.

## Data

Current and potential sources include Sundance lineup data, box office results, Netflix viewing data, and publicly reported acquisition deals. We will document each source, its coverage, and its limitations as we add it.

## Repository structure

- `data/` — small datasets and data documentation
- `notebooks/` — exploratory analysis
- `src/` — reusable cleaning, modeling, and optimization code
- `app/` — dashboard code
- `docs/` — methodology and project materials

## Status

The `app/` folder now contains the working FilmSlate.AI Streamlit prototype: festival slate selection, feature preparation, saved-model predictions, an editable acquisition brief, exact constrained optimization, and scenario comparison. Historical overlap, full-corpus text-feature leakage, and hypothetical acquisition-price assumptions remain explicit limitations. The existing team datasets and preparation scripts are preserved.

### Run FilmSlate.AI locally

Use Python 3.13, open a terminal in the repository, then run:

```bash
cd app
python launch.py
```

The first run installs the UI and separate model dependency targets. Awards/risk uses scikit-learn 1.7.1; revenue uses 1.6.1. Do not combine those targets. The default local URL is http://127.0.0.1:8501. See [application instructions](app/README.md), [validation scope](app/VALIDATION.json), and [integration record](docs/FILMSLATE_INTEGRATION.md).

The working integration has been merged into `main`. The owner selected a **$0 hosting budget**: the free Streamlit Community Cloud route is on `feature/community-cloud`; see [free hosting instructions](cloud/README.md). Docker/Render preparation remains on `feature/render-docker` as an optional reference and does not provision a paid service. Bundled inference data/models must remain in approved private storage and must not be published to a public repository without permission.

## Team

DSO 585 project team — add names and responsibilities here.
