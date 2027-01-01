/** Checks the PulseIQ address typed by the owner. Health data must not travel unencrypted. */

const HOME = /^(localhost|127\.0\.0\.1|10(\.\d{1,3}){3}|192\.168(\.\d{1,3}){2}|172\.(1[6-9]|2\d|3[01])(\.\d{1,3}){2})$/;

export function serverAddress(typed: string): string {
  const text = typed.trim();
  const match = /^(?:(https?):\/\/)?([^/\s:?#@]+)(:\d{1,5})?(?:\/.*)?$/i.exec(text);
  if (!match?.[2]) throw new Error("Type the address you open PulseIQ with, such as https://pulseiq.example.");
  const host = match[2].toLowerCase();
  const scheme = match[1]?.toLowerCase() ?? (HOME.test(host) ? "http" : "https");
  if (scheme === "http" && !HOME.test(host)) {
    throw new Error("This address must start with https, so your readings are encrypted on the way.");
  }
  return `${scheme}://${host}${match[3] ?? ""}`;
}
