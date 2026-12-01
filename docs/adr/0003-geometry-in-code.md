# 3. The geometry is code, not model reasoning

Status: accepted

## Context
Where a drone came from depends on fitting a track, projecting it back past radar cover and matching a platform that sat
on the line at a time the speed allows. Models are unreliable at this arithmetic and cannot be checked.

## Decision
`core/geo.py` does it: least-squares inbound leg, AIS and number-plate candidates scored by distance from the line and
speed agreement, a loiter test for vessels (passing traffic keeps moving), and timing checks on sightings. The model
writes the assessment from these facts and the validator holds it to them.

## Consequences
Launch points are found within 3 km for about 62% of incursions against 41% by hand. Launches from fields, with nothing
to match, remain the hard case. When the platform names an operator it is right about 72% of the time, so attribution is
shown with its ownership path and left to the operator.
