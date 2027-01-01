const notice = [
  [
    "What is stored",
    "Your account details, your gender if you give it, the health information you enter or import, the reports you upload, your reminders and messages, and a log of logins and report access.",
  ],
  [
    "How it is protected",
    "Passwords are hashed. Report files, notes, reminders, messages and emergency phone numbers are encrypted before they are stored. Reports have no public links.",
  ],
  [
    "Who can see it",
    "You. A doctor sees only what you choose to share with them, until you stop sharing. Anyone with an SOS link you started sees your name and, if you shared it, your location, but no health information. Your gender and the cycle log are seen only by you; the log is offered when your gender is Female. The people who run this installation control the server and its encryption keys.",
  ],
  [
    "Connected devices",
    "A phone or sensor sends readings only after you connect it, and only the kinds you allow on the phone. PulseIQ keeps when each sync happened and which app recorded a reading. You can disconnect it, or remove it together with everything it sent.",
  ],
  [
    "Your location",
    "It is used only when you press Near me or start an SOS. A hospital search doesn't store it. If you choose to look on the public map, your position rounded to about 1 km is sent to the map service, without your name or account. If you type a town instead, only its name is sent.",
  ],
  [
    "Goals and suggestions",
    "Your goals, diet and any limits from a doctor are seen only by you. Suggestions are worked out by fixed rules on the PulseIQ server, never by an AI service, and you can turn them off on the food page.",
  ],
  [
    "The assistant",
    "It is off until you turn it on. Your questions, and your readings, alerts, logs and health profile if you allow it, are then sent to an AI service outside PulseIQ (Anthropic or Google; the assistant page says which, and whether that service may keep what is sent) to write answers. Your name, contact details, reports and cycle log are not sent.",
  ],
  [
    "Email",
    "Your address is used only to send codes that confirm it is yours or reset your password, and password notices. These emails hold no health information. Messages about appointments, sharing, alerts and reminders stay inside PulseIQ.",
  ],
  [
    "What you can do",
    "You can edit or delete your entries and reports at any time, and delete your whole account in Settings. That removes everything it holds, including report files. The log of actions keeps only random account numbers and times, no names or health information. If a doctor deletes their account, their name stays on the appointments and notes of the patients they saw.",
  ],
  [
    "What PulseIQ is not",
    "It is a student project. It does not diagnose, treat, or replace a doctor, and it has not been clinically validated.",
  ],
] as const;

export function PrivacyPage() {
  return (
    <div className="max-w-2xl">
      <h1 className="page-title">Privacy notice</h1>
      <p className="mt-1 text-muted">Version 2027-01-01</p>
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
