import type { Schemas } from "../../api/client";

export type Scope = Schemas["Scope"];

export const scopeLabels: Record<Scope, string> = {
  profile_basic: "Basic profile",
  conditions_history: "Conditions and surgeries",
  allergies_medications: "Allergies and medications",
  symptoms: "Symptoms",
  reports_selected: "Reports you choose",
  measurements: "Watch and phone readings (daily summaries)",
};
export const scopes = Object.keys(scopeLabels) as Scope[];

export const statusLabels: Record<Schemas["PatientAppointment"]["status"], string> = {
  requested: "Waiting for the doctor",
  accepted: "Confirmed",
  rejected: "Declined by the doctor",
  cancelled: "Cancelled",
  completed: "Completed",
};

export const formatTime = (value: string) =>
  new Date(value).toLocaleTimeString("en-IN", { timeStyle: "short" });
