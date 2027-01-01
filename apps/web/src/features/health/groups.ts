import {
  Activity,
  Droplet,
  Flame,
  Footprints,
  Gauge,
  HeartPulse,
  Moon,
  Scale,
  Wind,
  type LucideIcon,
} from "lucide-react";

import type { Metric } from "./metrics";

export interface Group {
  slug: string;
  title: string;
  metrics: Metric[];
  /** What to keep in mind when reading the numbers. General facts, never advice for one person. */
  context: string[];
}

/** One page of Health Analytics each. */
export const groups = [
  {
    slug: "heart-rate",
    title: "Heart rate",
    metrics: ["heart_rate", "resting_heart_rate", "hrv_sdnn"],
    context: [
      "Moving, caffeine, stress, heat and fever all raise it for a while. Resting heart rate is steadier, so it is the one PulseIQ compares most closely.",
      "A watch measures through the skin and can be wrong when it sits loosely or you move a lot.",
    ],
  },
  {
    slug: "blood-oxygen",
    title: "Blood oxygen",
    metrics: ["spo2"],
    context: [
      "Cold fingers, nail polish, skin tone and a loose strap can make a reading too low or too high.",
      "Watches give an estimate. They are not a replacement for a medical pulse oximeter.",
    ],
  },
  {
    slug: "blood-pressure",
    title: "Blood pressure",
    metrics: ["blood_pressure_systolic", "blood_pressure_diastolic"],
    context: [
      "It changes through the day. Readings compare best when taken seated, rested and at the same time.",
      "Most watches can't measure it. Readings here usually come from an arm cuff.",
    ],
  },
  {
    slug: "sleep",
    title: "Sleep",
    metrics: ["sleep"],
    context: [
      "A watch works out sleep from movement and heart rate. Its stages are estimates, not a sleep study.",
      "A night counts for the day you woke up.",
    ],
  },
  {
    slug: "activity",
    title: "Steps and activity",
    metrics: ["steps", "exercise_minutes"],
    context: [
      "When a phone and a watch both counted, the larger count is used and the two are never added.",
      "Exercise is the time of recorded workouts. Walking about without one is only in the steps.",
    ],
  },
  {
    slug: "calories",
    title: "Calories burned",
    metrics: ["total_energy", "active_energy"],
    context: [
      "These are estimates worked out by the watch or phone from your size, movement and heart rate.",
      "Total calories include rest. Active calories are from moving only.",
    ],
  },
  {
    slug: "weight",
    title: "Weight",
    metrics: ["weight"],
    context: [
      "Water, food and clothes change it by a kilogram or more within one day. The direction over weeks says more.",
      "PulseIQ never raises an alert about weight.",
    ],
  },
  {
    slug: "breathing",
    title: "Breathing rate",
    metrics: ["respiratory_rate"],
    context: ["Watches usually measure it during sleep, when it is steadiest."],
  },
] as const satisfies readonly Group[];

export type GroupSlug = (typeof groups)[number]["slug"];

export const groupOf = (slug: string | undefined): Group | undefined =>
  groups.find((group) => group.slug === slug);

export interface CardSpec {
  label: string;
  Icon: LucideIcon;
  group: GroupSlug;
  /** The first one that has a value is shown. Blood pressure shows both. */
  metrics: Metric[];
  kind: "reading" | "pair" | "total" | "sleep";
}

/** The cards that are always there, with or without readings. */
export const cards: CardSpec[] = [
  {
    label: "Heart rate",
    Icon: HeartPulse,
    group: "heart-rate",
    metrics: ["heart_rate", "resting_heart_rate"],
    kind: "reading",
  },
  {
    label: "Blood oxygen",
    Icon: Droplet,
    group: "blood-oxygen",
    metrics: ["spo2"],
    kind: "reading",
  },
  {
    label: "Blood pressure",
    Icon: Gauge,
    group: "blood-pressure",
    metrics: ["blood_pressure_systolic", "blood_pressure_diastolic"],
    kind: "pair",
  },
  { label: "Sleep", Icon: Moon, group: "sleep", metrics: ["sleep"], kind: "sleep" },
  { label: "Steps", Icon: Footprints, group: "activity", metrics: ["steps"], kind: "total" },
  {
    label: "Physical activity",
    Icon: Activity,
    group: "activity",
    metrics: ["exercise_minutes"],
    kind: "total",
  },
  {
    label: "Calories burned",
    Icon: Flame,
    group: "calories",
    metrics: ["total_energy", "active_energy"],
    kind: "total",
  },
  { label: "Weight", Icon: Scale, group: "weight", metrics: ["weight"], kind: "reading" },
];

/** Shown on the analytics page only. */
export const breathingCard: CardSpec = {
  label: "Breathing rate",
  Icon: Wind,
  group: "breathing",
  metrics: ["respiratory_rate"],
  kind: "reading",
};
