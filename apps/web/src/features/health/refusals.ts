/** Why the server refused a reading, by its code. */
export const refusals: Record<string, string> = {
  out_of_range: "value not physically possible",
  not_a_number: "value is not a number",
  unexpected_unit: "unexpected unit",
  ends_before_it_starts: "ends before it starts",
  in_the_future: "dated in the future",
  too_old: "dated before 2000",
  unreadable_time: "unreadable date",
  too_fast: "more steps than is possible in the time",
  longer_than_a_day: "longer than a day",
  unknown_sleep_stage: "unknown sleep stage",
  pressures_swapped: "the upper and lower blood pressure are swapped",
  no_duration: "no duration",
};
