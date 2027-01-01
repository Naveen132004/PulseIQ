/** A round gap between axis labels: 1, 2 or 5 times a power of ten, or parts of an hour for sleep. */
export function roundStep(rough: number, hours: boolean): number {
  if (hours) return [15, 30, 60, 120, 240].find((minutes) => minutes >= rough) ?? 480;
  const power = 10 ** Math.floor(Math.log10(rough));
  return power * ([1, 2, 5, 10].find((m) => m * power >= rough) ?? 10);
}
