# Experiment: real wearable data with injected events

Produced by `python -m research.real_data`. Do not edit by hand.

Data: LifeSnaps version 4, Yfantidou et al., *Scientific Data* 9, 663 (2022), [doi:10.1038/s41597-022-01764-x](https://doi.org/10.1038/s41597-022-01764-x), [CC BY 4.0](https://zenodo.org/records/7229547). Fitbit Sense readings of real adults, anonymised by its authors. Only totals over all people are shown here.

- Seed 20261231, engine `context-1`, unchanged from the first experiment. The rules were written in the script before its first run.
- 53 of 71 people had enough data: 320 person-weeks judged, a median of 34 days each.
- People with at least 35 days of each signal: resting heart rate 53, heart rate variability 34, respiratory rate 34, blood oxygen 20, sleep 49, steps 53.
- 1593 injected events that should raise an alert and 376 after-exercise events that should not, over 10 random placements per person.

**These people have no health labels.** An alert on an untouched day may be a real change, so it is counted as an alert, not as a false alert, and precision is not given.

## At the default setting (z = 2)

Chance is the share of the same dates that alert when nothing is injected.

| Method | Alerts per user-week on untouched data (95% CI) | Injected events found (95% CI) | Chance | After-exercise events flagged | Chance | Mean delay (days) |
|---|---|---|---|---|---|---|
| T fixed limits | 0.322 (0.249 to 0.4) | 0.415 (0.337 to 0.49) | 0.153 | 0.713 | 0.13 | 0.393 |
| B personal baseline | 0.672 (0.571 to 0.767) | 0.891 (0.866 to 0.917) | 0.357 | 0.92 | 0.309 | 0.085 |
| P proposed, without context | 0.206 (0.15 to 0.258) | 0.777 (0.746 to 0.807) | 0.114 | 0.739 | 0.125 | 0.788 |
| P proposed (attention or higher) | 0.194 (0.14 to 0.246) | 0.738 (0.701 to 0.772) | 0.1 | 0.218 | 0.12 | 0.815 |
| P proposed (notice or higher) | 0.651 (0.549 to 0.749) | 0.889 (0.863 to 0.915) | 0.342 | 0.758 | 0.301 | 0.117 |
| P proposed, also told of vigorous exercise | 0.185 (0.129 to 0.235) | 0.657 (0.611 to 0.703) | 0.091 | 0.202 | 0.093 | 0.844 |

Proposed against personal baseline, paired Wilcoxon over people: fewer alerts (p < 0.001) and fewer injected events found (p < 0.001).

## At the same alert rate

A method that alerts more often also finds more. Here the baseline method's limit is raised to z = 3.5, where it alerts about as rarely as the proposed method at z = 2.

| | Personal baseline | Proposed | Difference (95% CI) |
|---|---|---|---|
| Alerts per user-week, untouched data | 0.203 | 0.194 | -0.009 (-0.055 to 0.036) |
| Injected events found | 0.638 | 0.738 | 0.1 (0.059 to 0.134) |
| After-exercise events flagged | 0.665 | 0.218 | -0.447 (-0.523 to -0.38) |
| Mean delay (days) | 0.153 | 0.815 |  |

Injected events found, paired Wilcoxon over people: p < 0.001.

## Injected events found, by size (z = 2)

Size is in units of the person's own spread. Small changes are expected to be missed.

| Method | x2 | x3 | x4 | x6 |
|---|---|---|---|---|
| T fixed limits | 0.316 | 0.419 | 0.452 | 0.477 |
| B personal baseline | 0.731 | 0.874 | 0.977 | 0.987 |
| P proposed, without context | 0.461 | 0.737 | 0.935 | 0.979 |
| P proposed (attention or higher) | 0.425 | 0.696 | 0.899 | 0.936 |
| P proposed (notice or higher) | 0.721 | 0.874 | 0.977 | 0.987 |
| P proposed, also told of vigorous exercise | 0.391 | 0.608 | 0.82 | 0.808 |

## Across settings

| Method | z | Alerts per user-week | Injected events found | Chance | After-exercise events flagged |
|---|---|---|---|---|---|
| B personal baseline | 1.5 | 0.966 | 0.954 | 0.501 | 0.971 |
| B personal baseline | 2.0 | 0.672 | 0.891 | 0.357 | 0.92 |
| B personal baseline | 2.5 | 0.435 | 0.824 | 0.234 | 0.824 |
| B personal baseline | 3.0 | 0.288 | 0.738 | 0.159 | 0.742 |
| B personal baseline | 3.5 | 0.203 | 0.638 | 0.101 | 0.665 |
| B personal baseline | 4.0 | 0.141 | 0.544 | 0.062 | 0.59 |
| B personal baseline | 4.5 | 0.097 | 0.454 | 0.047 | 0.508 |
| B personal baseline | 5.0 | 0.081 | 0.372 | 0.041 | 0.431 |
| P proposed, without context | 1.5 | 0.385 | 0.864 | 0.229 | 0.867 |
| P proposed, without context | 2.0 | 0.206 | 0.777 | 0.114 | 0.739 |
| P proposed, without context | 2.5 | 0.094 | 0.67 | 0.056 | 0.622 |
| P proposed, without context | 3.0 | 0.047 | 0.577 | 0.018 | 0.516 |
| P proposed, without context | 3.5 | 0.034 | 0.484 | 0.016 | 0.42 |
| P proposed, without context | 4.0 | 0.022 | 0.382 | 0.014 | 0.309 |
| P proposed, without context | 4.5 | 0.013 | 0.31 | 0.011 | 0.226 |
| P proposed, without context | 5.0 | 0.013 | 0.246 | 0.011 | 0.181 |
| P proposed (attention or higher) | 1.5 | 0.382 | 0.814 | 0.215 | 0.356 |
| P proposed (attention or higher) | 2.0 | 0.194 | 0.738 | 0.1 | 0.218 |
| P proposed (attention or higher) | 2.5 | 0.091 | 0.648 | 0.05 | 0.154 |
| P proposed (attention or higher) | 3.0 | 0.044 | 0.559 | 0.018 | 0.154 |
| P proposed (attention or higher) | 3.5 | 0.031 | 0.473 | 0.016 | 0.165 |
| P proposed (attention or higher) | 4.0 | 0.019 | 0.374 | 0.014 | 0.13 |
| P proposed (attention or higher) | 4.5 | 0.013 | 0.309 | 0.011 | 0.114 |
| P proposed (attention or higher) | 5.0 | 0.013 | 0.246 | 0.011 | 0.117 |

## What this shows

- **Waiting for agreement or a second day helps on real data too.** At the same alert rate, the proposed method found more of the injected events than the personal baseline.
- **Exercise context did little on ordinary recorded life.** It changed the alert rate on untouched data from 0.206 to 0.194 per user-week, and events found from 0.777 to 0.738. Its clear gain is on the injected after-exercise events (0.739 to 0.218 flagged), which were built to look like what it checks.
- **Telling the engine about days with 30 or more vigorous minutes cost more than it gave:** events found fell to 0.657, with 0.185 alerts per user-week. A likely reason, not tested here, is that frequent exercise then explains away too many changes.

## Limits of this result

- The readings are real, but the events are not. Nothing here is evidence about detecting illness.
- The same author wrote the events and the engine. Every injected event that should alert lasts two or three days, which suits a method that waits for a second day; a one-day event would favour the baseline method.
- Events were placed only where readings and a baseline existed. In daily use, days without the watch would be missed as well.
- Alerts already present in a person's data can fall on an injected event. The chance columns show how often.
- The people are few, wore one device model and are not a sample of India. Many have no heart rate variability, breathing rate or blood oxygen.
- Fitbit gives heart rate variability as RMSSD, not SDNN as Apple does. That does not matter against a person's own range, but the fixed limit for it is not comparable, so the fixed-limits row is a rough reference only.
- The event script uses the person's whole record to set the size of an event. The engine never sees later days.
- Permitted wording: "found X of the deviations injected into real wearable data, at Y alerts per user-week". Not permitted: "detects illness".
