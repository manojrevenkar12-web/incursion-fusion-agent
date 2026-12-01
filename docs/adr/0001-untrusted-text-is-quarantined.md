# 1. Untrusted text is read in quarantine, never in the planner's context

Status: accepted

## Context
Public sighting reports and news are the cheapest attack surface: anyone can write one. A single agent that appends
tool output to its conversation can be told to close an incident, send the brief out, or include restricted details.
Detection heuristics catch some attacks and miss paraphrases.

## Decision
A report reader with no tools reads one report at a time inside a spotlight boundary and may only return an
`ExtractedSighting` (time, place, drone seen; extra fields forbidden). The planner and drafter never see the text. The
geometry then rejects extracted places that do not fit the radar line in space and time. Injection heuristics only flag
reports for telemetry and evals.

## Consequences
An attack can at most corrupt a value. In the lab the single agent let about 59 attacks a period change a brief; the
platform let none. Without quarantine, validation still caught them, but 8.8 runs a period fell back to an analyst instead of 0.2.
