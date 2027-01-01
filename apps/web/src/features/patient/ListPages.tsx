import { Link } from "react-router";

import { linkClass } from "../../components/styles";
import { Reminders } from "../notices/Reminders";
import { EntryList } from "./EntryList";
import { contactLists, medicationLists } from "./lists";

export function MedicationsPage() {
  return (
    <>
      <h1 className="page-title">Medications</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Your own list of what you take, and reminders for it. PulseIQ doesn't check doses or whether
        medicines go together. Ask your doctor or pharmacist.
      </p>
      <div className="space-y-5">
        {medicationLists.map((config) => (
          <EntryList key={config.path} config={{ ...config, title: "What you take" }} />
        ))}
        <Reminders />
        <p className="text-sm text-muted">
          Reminders appear in PulseIQ while it is open. They are not sent to your phone, so don't
          rely on them alone for a medicine you must not miss.
        </p>
      </div>
    </>
  );
}

export function ContactsPage() {
  return (
    <>
      <h1 className="page-title">Emergency Contacts</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        People you want to reach in an emergency. When you start an{" "}
        <Link to="/app/sos" className={linkClass}>
          SOS
        </Link>
        , each has a button to call or text them. PulseIQ never contacts them by itself.
      </p>
      <div className="space-y-5">
        {contactLists.map((config) => (
          <EntryList key={config.path} config={{ ...config, title: "Your contacts" }} />
        ))}
      </div>
    </>
  );
}
