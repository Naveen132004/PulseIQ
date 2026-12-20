const notice = [
  [
    "What is stored",
    "Your account details, the health information you enter, the reports you upload, and a log of logins and report access.",
  ],
  [
    "How it is protected",
    "Passwords are hashed. Report files, notes and emergency phone numbers are encrypted before they are stored. Reports have no public links.",
  ],
  [
    "Who can see it",
    "You. A doctor sees only what you choose to share with them, until you stop sharing. Anyone with an SOS link you started sees your name and, if you shared it, your location, but no health information. The cycle log is seen only by you. The people who run this installation control the server and its encryption keys.",
  ],
  [
    "The assistant",
    "It is off until you turn it on. Your questions, and your readings, alerts, logs and health profile if you allow it, are then sent to an AI service outside PulseIQ (Anthropic or Google; the assistant page says which, and whether that service may keep what is sent) to write answers. Your name, contact details, reports and cycle log are not sent.",
  ],
  [
    "What you can do",
    "You can edit or delete your entries and reports at any time. Deleting your whole account is not available yet.",
  ],
  [
    "What PulseIQ is not",
    "It is a student project. It does not diagnose, treat, or replace a doctor, and it has not been clinically validated.",
  ],
] as const;

export function PrivacyPage() {
  return (
    <div className="max-w-2xl">
      <h1 className="text-2xl font-semibold">Privacy notice</h1>
      <p className="mt-1 text-muted">Version 2026-12</p>
      <dl className="mt-6 space-y-5">
        {notice.map(([title, text]) => (
          <div key={title}>
            <dt className="font-semibold">{title}</dt>
            <dd className="mt-1">{text}</dd>
          </div>
        ))}
      </dl>
    </div>
  );
}
