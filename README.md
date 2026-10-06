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

Early development. Data sources, financial assumptions, and the final interface are still being defined.

## Team

DSO 585 project team — add names and responsibilities here.