export interface Position {
  latitude: number;
  longitude: number;
}

/** Asks the browser for the position. The browser asks the person, unless they already chose. */
export function askLocation(waitMs = 15_000): Promise<Position> {
  return new Promise((resolve, reject) => {
    if (typeof navigator.geolocation?.getCurrentPosition !== "function") {
      reject(new Error("This browser can't give a location. Search by city instead."));
      return;
    }
    navigator.geolocation.getCurrentPosition(
      ({ coords }) => resolve({ latitude: coords.latitude, longitude: coords.longitude }),
      (error) =>
        reject(
          new Error(
            error.code === error.PERMISSION_DENIED
              ? "Location is blocked for this site. Allow it in the browser, or search by city."
              : "Your location couldn't be found. Try again, or search by city.",
          ),
        ),
      { timeout: waitMs, maximumAge: 5 * 60_000 },
    );
  });
}

/** Opens directions in a new tab. The destination is the only thing sent. */
export const directionsTo = (place: {
  name: string;
  address?: string | null;
  city?: string;
  latitude: number | null;
  longitude: number | null;
}) => {
  const destination =
    place.latitude !== null && place.longitude !== null
      ? `${place.latitude},${place.longitude}`
      : [place.name, place.address, place.city].filter(Boolean).join(", ");
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`;
};
