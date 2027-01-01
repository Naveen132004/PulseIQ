# 8. Main User Workflows

## 8.1 Patient onboarding

Register → core privacy notice and consent → basic profile → allergies, conditions, medications (each skippable) → emergency contact → connect a phone or strap under Connected Devices, upload an Apple Health export, or continue with manual entry → dashboard with "Building your baseline: 0 of 14 days".

## 8.2 Doctor onboarding

Register → profile → submit registration number, council and document → `pending` → hospital or platform admin checks it against the official register manually → `verified` or `rejected` with a reason → set availability → appears in search.

## 8.3 Appointment and consultation

```mermaid
stateDiagram-v2
  [*] --> requested: patient picks slot
  requested --> confirmed: doctor accepts
  requested --> rejected: doctor rejects
  requested --> cancelled: patient cancels
  requested --> expired: slot passes
  confirmed --> reschedule_proposed: either side
  reschedule_proposed --> confirmed: other side agrees
  reschedule_proposed --> cancelled: declined
  confirmed --> cancelled
  confirmed --> completed: consultation saved
  confirmed --> no_show
  completed --> [*]
```

Consent is offered, not assumed, when booking. Access ends on expiry or revocation.

## 8.4 SOS

```mermaid
stateDiagram-v2
  [*] --> countdown: user presses SOS
  countdown --> cancelled: cancelled within 10 s
  countdown --> dispatching: timer ends or "Send now"
  dispatching --> delivered: all recipients delivered
  dispatching --> partially_delivered: some failed
  dispatching --> failed: all failed after retries
  partially_delivered --> acknowledged
  delivered --> acknowledged: recipient responds
  failed --> acknowledged: late response
  acknowledged --> resolved: user marks safe
  delivered --> resolved
  partially_delivered --> resolved
  failed --> resolved
```

The countdown runs on the phone. "Call 112" is visible in every state and needs no server. With no network the app queues the event, tells the user plainly that nothing has been sent, and offers a prefilled SMS from the phone's own messaging app.

## 8.5 Alert review

Alert raised → notification with neutral wording and no health values on the lock screen → explanation page → reviewed or dismissed → optional usefulness rating, used in evaluation.

## 8.6 Report explanation

Upload → text extracted → patient checks the extracted text when OCR was used → asks a question → answer with quoted values, units and printed reference ranges → items to discuss with a professional → AI label.
