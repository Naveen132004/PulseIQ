# Literature Review: Starting Set

**In progress.** The target is 15 to 20 papers. These 12 were found on 20 December 2026 and
summarised **from their abstracts only**. Read each paper in full before citing it.

| # | Paper | What it shows | Why it matters to PulseIQ |
|---|---|---|---|
| 1 | Quer et al. 2020, [10.1371/journal.pone.0227709](https://doi.org/10.1371/journal.pone.0227709) | In 92,457 adults, normal resting heart rate differs by up to 70 bpm between people but is fairly stable within a person | Main evidence for personal baselines |
| 2 | Phipps et al. 2024, [10.1038/s41746-024-01129-1](https://doi.org/10.1038/s41746-024-01129-1) | Baseline correction improved event detection with smart rings, often modestly (COVID-19 AUC 0.725 to 0.739) | Expect small gains, not dramatic ones |
| 3 | Tognotti et al. 2026, [10.3389/fdgth.2026.1827279](https://doi.org/10.3389/fdgth.2026.1827279) | Letting the evaluated window into the baseline inflated accuracy by 3 to 13 points | **Method rule for us, see below** |
| 4 | Sunny et al. 2022, [10.3390/s22030756](https://doi.org/10.3390/s22030756) | Review of anomaly detection for wearables | Background and comparison methods |
| 5 | Tanantong et al. 2015, [10.3390/s150203952](https://doi.org/10.3390/s150203952) | Signal quality plus activity with rules cut false arrhythmia alarms from 9.58 % to 1.43 % | **Closest earlier idea**: quality and context together, but for ECG |
| 6 | Stojchevska et al. 2022, [10.1186/s12911-022-02010-5](https://doi.org/10.1186/s12911-022-02010-5) | Activity and sleep context improved stress detection | Supports RQ1 |
| 7 | Tran et al. 2023, [10.26502/fccm.92920314](https://doi.org/10.26502/fccm.92920314) | False smartwatch alerts were linked to worse perceived health and confidence | Why false alerts per week is a main metric |
| 8 | Cho et al. 2021, [10.2196/31618](https://doi.org/10.2196/31618) | Conformance, completeness and plausibility are key quality dimensions | Basis for the reliability score |
| 9 | Van Der Donckt et al. 2024, [10.1038/s41598-024-67767-3](https://doi.org/10.1038/s41598-024-67767-3) | Methods for non-wear and missing data, with code | Supports RQ2 |
| 10 | Abdelaal et al. 2024, [10.2196/53863](https://doi.org/10.2196/53863) | Explainability reviews rarely include user evaluation | Supports RQ4 |
| 11 | Zhang et al. 2025, [arXiv:2505.03039](https://arxiv.org/abs/2505.03039) | Explainable anomaly detection from sleep, steps and resting heart rate, for mental health | Same inputs, different goal and explanation method |
| 12 | Mirnezami et al. 2026, [arXiv:2612.27764](https://arxiv.org/abs/2612.27764) | Links smartwatch anomalies to possible causes and evidence-based explanations | **Closest current work**, posted 17 December 2026 |

## What this changes

1. **Narrow the novelty claim.** Papers 5, 11 and 12 show that "context plus explanation" is not
   new by itself. The remaining candidate is the combination for consumer devices: an explicit
   reliability gate, context-specific baselines, deterministic traceable priority, and a controlled
   comparison with ablations. Read papers 5 and 12 in full first; they decide whether this holds.
2. **No baseline leakage.** A baseline may use only data from before the reading it judges. This is
   a fixed rule for the engine and the evaluation, and it needs an automated test.
3. **Plan for modest improvements.** Paper 2 suggests that gains may be small, so confidence
   intervals matter.

## Still to search

Medication and symptom context, Isolation Forest on daily wearable features, alert fatigue among
consumers, studies with Indian participants, and the LifeSnaps and PMData papers.
