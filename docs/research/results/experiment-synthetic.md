# Experiment: synthetic people with injected events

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
| M isolation forest (machine learning) | 0.932 (0.849 to 1.0) | 0.204 (0.161 to 0.251) | 0.335 | 0.006 (0.0 to 0.014) | 0.015 | 0.575 |
| P (attention or higher) or M | 0.866 (0.812 to 0.915) | 0.76 (0.703 to 0.822) | 0.81 | 0.047 (0.029 to 0.068) | 0.077 | 0.523 |
| P (notice or higher) and M | 0.953 (0.875 to 1.0) | 0.204 (0.161 to 0.251) | 0.336 | 0.004 (0.0 to 0.01) | 0.015 | 0.575 |

## Recall by the size of the injected change (z = 2)

Size is in units of the person's own day-to-day noise. Small changes are expected to be missed.

| Method | x2 | x3 | x4 | x6 |
|---|---|---|---|---|
| T fixed limits | 0.0 | 0.078 | 0.333 | 0.426 |
| B personal baseline | 0.84 | 0.961 | 1.0 | 1.0 |
| P proposed, without context | 0.38 | 0.804 | 0.896 | 1.0 |
| P proposed (attention or higher) | 0.38 | 0.804 | 0.875 | 1.0 |
| P proposed (notice or higher) | 0.84 | 0.941 | 1.0 | 1.0 |
| M isolation forest (machine learning) | 0.0 | 0.196 | 0.208 | 0.426 |
| P (attention or higher) or M | 0.38 | 0.804 | 0.875 | 1.0 |
| P (notice or higher) and M | 0.0 | 0.196 | 0.208 | 0.426 |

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
| M isolation forest (machine learning) | 2.0 | 0.932 | 0.204 | 0.335 | 0.006 |
| P (attention or higher) or M | 2.0 | 0.866 | 0.76 | 0.81 | 0.047 |
| P (notice or higher) and M | 2.0 | 0.953 | 0.204 | 0.336 | 0.004 |
| B personal baseline | 2.5 | 0.578 | 0.878 | 0.697 | 0.272 |
| P proposed, without context | 2.5 | 0.79 | 0.633 | 0.703 | 0.068 |
| P proposed (attention or higher) | 2.5 | 0.961 | 0.633 | 0.763 | 0.01 |
| P proposed (notice or higher) | 2.5 | 0.62 | 0.878 | 0.727 | 0.229 |
| B personal baseline | 3.0 | 0.672 | 0.765 | 0.715 | 0.159 |
| P proposed, without context | 3.0 | 0.818 | 0.505 | 0.624 | 0.045 |
| P proposed (attention or higher) | 3.0 | 0.99 | 0.505 | 0.669 | 0.002 |
| P proposed (notice or higher) | 3.0 | 0.742 | 0.765 | 0.753 | 0.113 |

## Is the difference between methods more than chance?

Paired Wilcoxon signed-rank test over the same people, proposed (attention or higher) against personal baseline, z = 2, two-sided.

W+ is the rank sum of the people for whom the proposed method had the higher value: 0 means it was lower for every person who differed. So the proposed method raised fewer false alerts and had a higher F1, and it also found fewer of the injected events (lower recall). All three differences are unlikely to be chance in this simulation.

| Measure per person | People who differ | W+ | p |
|---|---|---|---|
| false alerts per person | 40 | 0 | < 0.001 |
| recall per person | 24 | 0 | < 0.001 |
| f1 per person | 40 | 800.0 | < 0.001 |

The same test, proposed (attention or higher) against the isolation forest. A W+ above half of the largest possible value favours the proposed method for recall and F1, and the forest for false alerts.

| Measure per person | People who differ | W+ | p |
|---|---|---|---|
| false alerts per person | 16 | 123.0 | 0.003 |
| recall per person | 39 | 780.0 | < 0.001 |
| f1 per person | 40 | 811.5 | < 0.001 |

## With days missing

The same simulated people with a share of all readings removed at random.

| Readings missing | Method | Precision | Recall | F1 | False alerts per user-week |
|---|---|---|---|---|---|
| 0% | B personal baseline | 0.47 | 0.95 | 0.629 | 0.467 |
| 0% | P proposed | 0.911 | 0.755 | 0.826 | 0.031 |
| 10% | B personal baseline | 0.47 | 0.94 | 0.627 | 0.457 |
| 10% | P proposed | 0.92 | 0.804 | 0.858 | 0.029 |
| 25% | B personal baseline | 0.513 | 0.924 | 0.66 | 0.387 |
| 25% | P proposed | 0.941 | 0.721 | 0.816 | 0.019 |
| 50% | B personal baseline | 0.512 | 0.851 | 0.639 | 0.34 |
| 50% | P proposed | 0.897 | 0.67 | 0.767 | 0.031 |

## With faulty readings: does the data-quality check matter?

3% of readings replaced by a far-out value from a partly recorded day. "Using data quality" skips days marked as partial, as the app does; "ignoring" treats every reading as good.

| Method | Precision | Recall | F1 | False alerts per user-week |
|---|---|---|---|---|
| P proposed, using data quality | 0.833 | 0.747 | 0.788 | 0.062 |
| P proposed, ignoring data quality | 0.71 | 0.763 | 0.736 | 0.13 |
| B personal baseline, using data quality | 0.441 | 0.929 | 0.598 | 0.515 |
| B personal baseline, ignoring data quality | 0.336 | 0.939 | 0.495 | 0.811 |

## Limits of this result

- The people are simulated. Real readings have trends, illness, travel and device faults that this simulation does not have.
- The same author wrote the event generator and the engine, and the injected events match what the engine was designed to look for. This favours the proposed method. The engine's settings were fixed before this script was first run and were not tuned on it.
- The proposed method raises fewer alerts by waiting for agreement or a second day, so it misses more small, short changes than the baseline method does.
- The faulty readings are marked as partial by construction, so the data-quality comparison shows what the check is worth when it works, not how often it works on real data.
- The isolation forest knows nothing about exercise or symptoms, and it was not tuned on these people: its two cut-offs are the usual value from the literature and the person's own 95th percentile.
- Fixed limits are generic numbers used only for comparison. They are not clinical guidance.
- Permitted wording: "detected injected deviations in simulated data with precision X". These numbers are not evidence about detecting illness.

