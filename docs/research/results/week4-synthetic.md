# Week 4 experiment: synthetic people with injected events

Produced by `python -m research.experiment`. Do not edit by hand.

- Seed 20261220, engine `context-1`, 40 synthetic people, 120 days each.
- 196 injected events that should raise an alert and 65 after-exercise events that should not.
- An event counts as detected if any alert falls on it or the day after. Alert days in a row count as one alert.

## At the default setting (z = 2)

| Method | Precision (95% CI) | Recall (95% CI) | F1 | False alerts per user-week (95% CI) | After-exercise events flagged | Mean delay (days) |
|---|---|---|---|---|---|---|
| T fixed limits | 0.745 (0.614 to 0.865) | 0.204 (0.135 to 0.272) | 0.32 | 0.029 (0.012 to 0.047) | 0.123 | 0.4 |
| B personal baseline | 0.448 (0.415 to 0.48) | 0.949 (0.916 to 0.979) | 0.609 | 0.488 (0.443 to 0.531) | 0.846 | 0.145 |
| P proposed, without context | 0.725 (0.665 to 0.787) | 0.765 (0.708 to 0.826) | 0.744 | 0.117 (0.089 to 0.146) | 0.631 | 0.527 |
| P proposed (attention or higher) | 0.882 (0.83 to 0.929) | 0.76 (0.703 to 0.822) | 0.816 | 0.041 (0.023 to 0.062) | 0.062 | 0.53 |
| P proposed (notice or higher) | 0.464 (0.431 to 0.497) | 0.944 (0.908 to 0.975) | 0.622 | 0.455 (0.408 to 0.502) | 0.662 | 0.151 |

## Recall by the size of the injected change (z = 2)

Size is in units of the person's own day-to-day noise. Small changes are expected to be missed.

| Method | x2 | x3 | x4 | x6 |
|---|---|---|---|---|
| T fixed limits | 0.0 | 0.078 | 0.333 | 0.426 |
| B personal baseline | 0.84 | 0.961 | 1.0 | 1.0 |
| P proposed, without context | 0.38 | 0.804 | 0.896 | 1.0 |
| P proposed (attention or higher) | 0.38 | 0.804 | 0.875 | 1.0 |
| P proposed (notice or higher) | 0.84 | 0.941 | 1.0 | 1.0 |

## Across settings

| Method | z | Precision | Recall | F1 | False alerts per user-week |
|---|---|---|---|---|---|
| B personal baseline | 1.5 | 0.316 | 0.995 | 0.48 | 0.912 |
| P proposed, without context | 1.5 | 0.626 | 0.888 | 0.734 | 0.216 |
| P proposed (attention or higher) | 1.5 | 0.722 | 0.878 | 0.792 | 0.138 |
| P proposed (notice or higher) | 1.5 | 0.332 | 0.99 | 0.497 | 0.834 |
| T fixed limits | 2.0 | 0.745 | 0.204 | 0.32 | 0.029 |
| B personal baseline | 2.0 | 0.448 | 0.949 | 0.609 | 0.488 |
| P proposed, without context | 2.0 | 0.725 | 0.765 | 0.744 | 0.117 |
| P proposed (attention or higher) | 2.0 | 0.882 | 0.76 | 0.816 | 0.041 |
| P proposed (notice or higher) | 2.0 | 0.464 | 0.944 | 0.622 | 0.455 |
| B personal baseline | 2.5 | 0.578 | 0.878 | 0.697 | 0.272 |
| P proposed, without context | 2.5 | 0.79 | 0.633 | 0.703 | 0.068 |
| P proposed (attention or higher) | 2.5 | 0.961 | 0.633 | 0.763 | 0.01 |
| P proposed (notice or higher) | 2.5 | 0.62 | 0.878 | 0.727 | 0.229 |
| B personal baseline | 3.0 | 0.672 | 0.765 | 0.715 | 0.159 |
| P proposed, without context | 3.0 | 0.818 | 0.505 | 0.624 | 0.045 |
| P proposed (attention or higher) | 3.0 | 0.99 | 0.505 | 0.669 | 0.002 |
| P proposed (notice or higher) | 3.0 | 0.742 | 0.765 | 0.753 | 0.113 |

## Limits of this result

- The people are simulated. Real readings have trends, illness, travel and device faults that this simulation does not have.
- The same author wrote the event generator and the engine, and the injected events match what the engine was designed to look for. This favours the proposed method. The engine's settings were fixed before this script was first run and were not tuned on it.
- The proposed method raises fewer alerts by waiting for agreement or a second day, so it misses more small, short changes than the baseline method does.
- Fixed limits are generic numbers used only for comparison. They are not clinical guidance.
- Permitted wording: "detected injected deviations in simulated data with precision X". These numbers are not evidence about detecting illness.

