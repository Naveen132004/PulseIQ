export const genders = [
  ["female", "Female"],
  ["male", "Male"],
  ["other", "Other"],
  ["not_said", "Prefer not to say"],
] as const;

export const genderLabel = (value: string | null) =>
  genders.find(([code]) => code === value)?.[1] ?? null;
