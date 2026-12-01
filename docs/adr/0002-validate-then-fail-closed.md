# 2. Validate every claim, repair at most twice, then fail closed

Status: accepted

## Context
A brief that cites evidence which does not exist, or states a number no tool computed, is worse than no brief: operators
act on it.

## Decision
The drafter returns structured JSON. Each claim lists citations and the numbers it relies on by fact name. The validator
checks citations against this run's evidence, numbers against tool results (5% tolerance) and text against restricted
terms. Problems go back as feedback, at most `max_repairs` times; then a template assessment built by code is returned at
low confidence and flagged for an analyst.

## Consequences
Without validation about 12 bad claims a period went out; with it, none. The cost is a few repairs and rare fallbacks.
