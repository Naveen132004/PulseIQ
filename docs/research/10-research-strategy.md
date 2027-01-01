# 10. Research Novelty and Evaluation Strategy

## 10.1 What can honestly be claimed

Personal baselines, wearable anomaly detection and Isolation Forest all exist in published work. None is novel alone. The defensible contribution is the **combination**:

> A reproducible framework that gates alerts on data reliability, compares readings with context-specific personal baselines, adjusts priority using explicit multimodal context, and produces an explanation traceable to stored evidence, evaluated against threshold-only and baseline-only monitoring.

A literature review (15–20 papers) must be completed in Phase 1 before this wording is final.

## 10.2 Research questions

| | Question | Measure |
|---|---|---|
| RQ1 | Does context reduce false alerts compared with threshold and baseline monitoring at similar recall? | Precision, recall, false alerts per user-week |
| RQ2 | Does reliability gating keep performance stable with missing, delayed or corrupted data? | Change in F1 as corruption increases |
| RQ3 | How many days are needed for a stable personal baseline? | Baseline change against days used |
| RQ4 | Do users find contextual explanations clearer than plain alerts? | Ratings in a small user study |

## 10.3 Conditions

1. **T**: fixed thresholds.
2. **B**: personal baseline only.
3. **P**: proposed context-aware engine.

Ablations of P: without reliability, without context, without Isolation Forest. These show which component earns its place.

## 10.4 Data

| Data | Use | Caution |
|---|---|---|
| **LifeSnaps** (71 participants, about 4 months; heart rate, sleep, activity, SpO2, mood) | Main replay data; done, see [experiment-lifesnaps.md](results/experiment-lifesnaps.md) | Version 4 is open, CC BY 4.0. Many people lack some signals |
| **PMData** (Fitbit and self-reports; 16 participants in the paper) | Second data set | Sources disagree on CC BY or CC BY-NC; confirm on the Simula page |
| Synthetic users | Controlled scenarios, demo | Never presented as real evidence |
| Team members' own data | Integration demonstration | Voluntary consent only; not used for accuracy claims |

## 10.5 The ground-truth problem

These data sets have **no labels for health anomalies**. This is the largest research risk. The approach:

1. **Injected anomalies.** Insert controlled events into real series: sustained resting HR rise, sleep loss, combined changes. Because the events are inserted, their time and type are known.
2. **Explained changes.** Use real exercise periods, plus injected rises that coincide with exercise, as cases that *should not* alert.
3. **Corruption.** Remove, delay, duplicate and mis-unit records at 0–50 %.
4. **Manual review.** Two team members independently label a sample of real flagged episodes as "explained" or "unexplained"; report agreement (Cohen's κ).

**No baseline leakage:** a baseline uses only data recorded before the reading it judges. See [literature-review.md](literature-review.md), paper 3.

**Avoiding a circular result:** the person who writes the injection generator should not tune the engine; parameters are frozen on development users before test users are opened; splits are by user; magnitudes include subtle cases where failure is expected.

## 10.6 Metrics and reporting

Event-level precision, recall and F1; false alerts per user-week; detection delay; degradation curves; baseline stability. Report 95 % bootstrap confidence intervals over users and a paired Wilcoxon test. Compare methods across an operating curve, not at one favourable threshold.

**Negative results are reported.** If P does not beat B, the ablation explains why, and that is still a valid project outcome.

Permitted wording: "detected injected deviations with precision X". Not permitted: "detects illness with X % accuracy".

## 10.7 User study (optional, recommended)

12–20 adult volunteers view plain and contextual alerts in random order using **sample data**, and rate clarity, trust and alarm. Ask the department whether ethics approval is needed before recruiting.

## 10.8 Limitations to state

Injected events are not illness; consumer devices vary; the cohorts are small and not representative of India; medication effects cannot be evaluated with these data; there is no clinical validation.
