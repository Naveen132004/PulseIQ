import { formatDate, formatDateTime } from "../../components/format";
import type { FieldProps } from "../../components/ui";

export type Entry = { id: string } & Record<string, string | number | null>;
type Value = Entry[string] | undefined;

export interface ListConfig {
  path: string;
  title: string;
  /** Used in "Add condition". */
  noun: string;
  fields: FieldProps[];
  /** Main line, then details. Empty details are left out. */
  describe: (entry: Entry) => [string, ...Value[]];
}

const onDate = (label: string, value: Value) => value && `${label} ${formatDate(String(value))}`;
const notes: FieldProps = { label: "Notes", name: "notes", multiline: true, maxLength: 2000 };
const severities = ["Very mild", "Mild", "Moderate", "Severe", "Very severe"];

export const lists: ListConfig[] = [
  {
    path: "/patient/conditions",
    title: "Conditions",
    noun: "condition",
    fields: [
      { label: "Condition", name: "name", required: true, maxLength: 120 },
      {
        label: "Status",
        name: "status",
        required: true,
        options: [
          ["active", "Active"],
          ["resolved", "Resolved"],
        ],
      },
      { label: "Diagnosed on", name: "diagnosed_on", type: "date" },
      notes,
    ],
    describe: (e) => [
      String(e.name),
      e.status === "active" ? "Active" : "Resolved",
      onDate("Diagnosed", e.diagnosed_on),
      e.notes,
    ],
  },
  {
    path: "/patient/medications",
    title: "Medications",
    noun: "medication",
    fields: [
      { label: "Medication", name: "name", required: true, maxLength: 120 },
      { label: "Dosage", name: "dosage", maxLength: 120, hint: "As written on your prescription." },
      { label: "Started on", name: "start_date", type: "date" },
      {
        label: "Ends on",
        name: "end_date",
        type: "date",
        hint: "Leave empty if there is no end date.",
      },
      notes,
    ],
    describe: (e) => [
      String(e.name),
      e.dosage,
      onDate("Started", e.start_date),
      onDate("Ends", e.end_date),
      e.notes,
    ],
  },
  {
    path: "/patient/allergies",
    title: "Allergies",
    noun: "allergy",
    fields: [
      { label: "Allergic to", name: "substance", required: true, maxLength: 120 },
      {
        label: "Severity",
        name: "severity",
        required: true,
        options: [
          ["unknown", "Not sure"],
          ["mild", "Mild"],
          ["moderate", "Moderate"],
          ["severe", "Severe"],
        ],
      },
      { label: "Reaction", name: "reaction", maxLength: 200 },
    ],
    describe: (e) => [
      String(e.substance),
      e.severity === "unknown" ? "Severity not known" : `Severity: ${e.severity}`,
      e.reaction,
    ],
  },
  {
    path: "/patient/symptoms",
    title: "Symptoms",
    noun: "symptom",
    fields: [
      { label: "Symptom", name: "name", required: true, maxLength: 120 },
      {
        label: "Severity",
        name: "severity",
        required: true,
        options: severities.map((label, i) => [String(i + 1), `${i + 1}: ${label}`] as const),
      },
      { label: "Started", name: "onset_at", type: "datetime-local", required: true },
      notes,
    ],
    describe: (e) => [
      String(e.name),
      severities[Number(e.severity) - 1],
      `Started ${formatDateTime(String(e.onset_at))}`,
      e.notes,
    ],
  },
  {
    path: "/patient/surgeries",
    title: "Surgeries",
    noun: "surgery",
    fields: [
      { label: "Surgery", name: "name", required: true, maxLength: 120 },
      { label: "Performed on", name: "performed_on", type: "date" },
      notes,
    ],
    describe: (e) => [String(e.name), onDate("Performed", e.performed_on), e.notes],
  },
  {
    path: "/patient/emergency-contacts",
    title: "Emergency contacts",
    noun: "emergency contact",
    fields: [
      { label: "Name", name: "name", required: true, maxLength: 120 },
      { label: "Relationship", name: "relationship_label", required: true, maxLength: 60 },
      {
        label: "Phone",
        name: "phone",
        type: "tel",
        required: true,
        pattern: "\\+?[0-9][0-9 \\-]{6,17}",
        hint: "Include the country code, such as +91 98765 43210.",
      },
    ],
    describe: (e) => [String(e.name), e.relationship_label, e.phone],
  },
];

const list = (path: string) => lists.filter((config) => config.path === `/patient/${path}`);

export const medicationLists = list("medications");
export const contactLists = list("emergency-contacts");
/** Everything without a page of its own. */
export const historyLists = lists.filter(
  (config) => !medicationLists.includes(config) && !contactLists.includes(config),
);
