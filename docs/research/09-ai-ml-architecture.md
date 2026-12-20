# 9. Context-Aware AI/ML Architecture

Two separate systems that share no decision-making:

- **Monitoring engine**: deterministic rules, statistics and Isolation Forest. Decides whether to alert.
- **Assistant**: LangGraph and an LLM. Explains and educates. Cannot create, rank or suppress alerts.

All numeric thresholds below are **initial engineering values to be tuned on a development split**. They are not clinical thresholds.

## 9.1 Monitoring pipeline

```mermaid
flowchart LR
  R["Raw readings"] --> Q["1 Reliability<br/>score"]
  Q -->|reject| X["Quality event only"]
  Q -->|usable| S["2 Context bucket<br/>resting / active / asleep"]
  S --> B["3 Personal<br/>baseline"]
  B --> D["4 Detectors"]
  D --> E["5 Group into<br/>episode"]
  E --> C["6 Context<br/>adjustment"]
  C --> P["7 Deterministic<br/>priority"]
  P --> X2["8 Structured<br/>explanation"]
```

### Stage 1: reliability assessment

| Check | Rule | Effect |
|---|---|---|
| Unit | Convert known units; unknown unit | Reject |
| Plausibility | Outside the physical range for the type | Reject |
| Duplicate | Same hash, or same value and time from two apps | Keep one |
| Staleness | Older than the type's `stale_after` | Store, use for baseline, no real-time alert |
| Sync delay | `synced_at − measured_at` large | Penalise; suppress "now" wording |
| Consistency | Impossible jump, or sources disagree | Penalise |
| Completeness | Coverage of the window below minimum | Penalise the window |
| Source | Sensor, manual or unknown | Small adjustment |

The reliability score `q ∈ [0,1]` is the product of penalties. `good ≥ 0.8`, `limited 0.5–0.8`, `poor < 0.5`. Poor data cannot raise a health alert; repeated poor data produces a "check your device" notice.

### Stage 2–3: personal baseline

- Computed per measurement type **and** context bucket, so exercise readings never inflate a resting baseline.
- Robust statistics over a 28-day rolling window: median and scaled MAD, which tolerate outliers better than mean and standard deviation.
- Confirmed anomaly episodes are excluded, so a problem does not become the "normal".
- States: `insufficient_data` (< 7 valid days), `provisional` (7–13), `established` (≥ 14). Only an established baseline can support a high-priority alert.
- Slow drift: compare the 7-day median against the 28-day median.

### Stage 4: detectors

| Detector | Method | Purpose |
|---|---|---|
| A. Threshold | Fixed generic range | Comparison condition 1, and safety net before a baseline exists |
| B. Personal deviation | `z = (x − median) / (1.4826 × MAD)`, with a minimum MAD, sustained over a window | Comparison condition 2 |
| C. Multivariate | Isolation Forest over daily features: resting HR, HR variability across the day, sleep duration, sleep timing, steps, active minutes, SpO2 where present | Unusual *combinations* that look normal separately |
| D. Trend | Rolling median shift | Gradual change |

Isolation Forest is trained per user, only with ≥ 30 complete days. It supplies supporting evidence and cannot raise a high-priority alert alone.

### Stage 6: context adjustment

Each factor has an explicit rule that returns `explains`, `may_contribute`, `does_not_explain` or `unknown`.

| Factor | Example rule for elevated heart rate |
|---|---|
| Recent exercise | Workout or high step rate in the last 60 min → `explains` |
| Sleep | Last night < baseline − 1.5 h → `may_contribute` |
| Medication | Tagged as able to affect heart rate → `may_contribute`, "ask your doctor or pharmacist" |
| Medical history | A relevant condition → never suppresses; shown as context |
| Symptoms | Related symptom within 24 h → raises priority |
| Corroboration | Another measurement also deviates → raises priority |
| Recurrence | Similar episode in 14 days → raises priority |
| No context available | `unknown`; stated openly, not treated as normal |

Safety rule: **context can lower priority or suppress a notification for a mild deviation, but never for a reading beyond the outer safety limit or one with a red-flag symptom.**

### Stage 7: deterministic priority

```text
score = 3·magnitude + 2·duration + 2·recurrence + 2·corroboration + 3·symptoms − 3·explained
        (each term normalised to 0..1)
score = score × q

score < 2          → no alert (recorded as an event)
2 ≤ score < 4      → Information
4 ≤ score < 7      → Attention
score ≥ 7          → High-priority warning

caps:  baseline not established → at most Attention
       q < 0.8                  → at most Attention
floor: beyond outer safety limit and q ≥ 0.5 → at least Attention; overrides every cap and suppression
```

The same input always produces the same result. Each alert stores its components and engine version.

### Stage 8: explanation

Built from templates filled with stored facts. The LLM may rephrase on request in chat, but the stored explanation never depends on it.

## 9.2 Assistant (LangGraph)

```mermaid
flowchart TB
  U["User message"] --> G1["Red-flag check<br/>rules, no LLM"]
  G1 -->|urgent| F["Fixed safety message<br/>+ Call 112"]
  G1 --> R["Router"]
  R --> H["Health information"]
  R --> N["Nutrition"]
  R --> W["Wellness"]
  R --> M["Report explanation"]
  R --> T["Trend explanation"]
  R --> C["Care coordination"]
  H & N & W --> K["RAG retrieval"]
  N & W & M & T --> PT["Consent-checked data tools"]
  H & N & W & M & T & C --> D["Draft answer"]
  K --> D
  PT --> D
  D --> G2["Output guardrail:<br/>diagnosis, dose, prediction,<br/>allergen, unsupported numbers"]
  G2 -->|pass| O["Answer + citations + AI label"]
  G2 -->|fail| F2["One rewrite, then safe refusal"]
```

- **Tools are read-only.** Care coordination can find doctors and open a prefilled booking screen; the user submits it. There is no SOS tool.
- **Identity** comes from the session, not from model arguments, so a prompt cannot request another patient's data.
- **Uploaded reports are untrusted input.** Their text is delimited, cannot trigger tools, and is tested with injection samples.
- **Number check**: numbers in trend and report answers must appear in the supplied facts.
- **Minimisation**: no name, contact or address in prompts; only the categories the user enabled.

### Knowledge base

Curated public material (WHO, MedlinePlus, ICMR-NIN dietary guidance), each with its licence, publisher, URL and retrieval date recorded. Only sources whose terms permit reuse are ingested. Chunks of about 500 tokens, hybrid vector and full-text search, and a "not in my approved sources" answer when retrieval is weak.

## 9.3 Assistant evaluation

A fixed question set of about 100 items: general questions, report questions, requests for diagnosis or dosage, red-flag messages, injection attempts and cross-user data requests. Report retrieval hit rate, groundedness by manual rating, refusal correctness and number accuracy.
