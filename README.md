# IntentDiff

## Problem Statement

LLM-based query rewriters frequently introduce silent constraint regressions—such as altering numeric thresholds, flipping comparison operators, inverting require/exclude polarity, or dropping and adding filters—while preserving high surface or cosine similarity to the original user query. IntentDiff detects and classifies these semantic constraint regressions deterministically.

## Scope

- **Language & Domains**: English synthetic queries across travel, shopping, restaurants, local services, and jobs.
- **Architecture**: CPU-first Python 3.13 standard library core (`intentdiff/schema.py`).

## Decision Contract

- **PASS**: All extracted source constraints are preserved in the rewrite with matching fields, operators, values, units, and polarities, and no unsupported or ambiguous spans remain.
- **BLOCK**: One or more constraint regressions are detected (`VALUE_CHANGED`, `OP_CHANGED`, `POLARITY_FLIPPED`, `DROPPED`, or `ADDED`).
- **REVIEW**: No explicit constraint regression is confirmed, but extraction or comparison encounters `UNSUPPORTED` spans or unresolved ambiguities requiring human or downstream review.

## Target Users

- Search and relevance engineers evaluating LLM query rewriters.
- ML platform teams gating query-rewriting pipelines against constraint-preservation regressions.
