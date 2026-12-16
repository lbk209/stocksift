# stocksift

## Purpose
- Identify relatively attractive long candidates within a stock universe.
- Support stock selection rather than predict overall market direction.

## Approach
- Assess stocks using valuation, fundamentals, momentum, and risk features.
- Filter out clearly unattractive candidates.
- Rank remaining candidates using configurable scoring rules.

## Design Principles
- Keep feature assessment, selection policy, and evaluation separate.

## Limitations
- Not intended to prove statistically significant alpha.
- Historical results are used to assess robustness rather than provide statistical proof.
- Selection filters do not guarantee lower portfolio risk.

## Technical Analysis

Use `stocksift.TechnicalAssessment` with daily closing prices to review the
MA-based Uptrend Pullback Profile. The
[Technical Analysis notebook](example_technical_analysis.ipynb) demonstrates
Stage selection, Step diagnosis, chart review, and YAML configuration. See the
[technical screening guide](docs/technical_screening/README.md) for the API,
weekly completion convention, and tested examples.
