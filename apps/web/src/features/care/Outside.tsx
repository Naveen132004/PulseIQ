import { useMutation } from "@tanstack/react-query";
import { MapPin } from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { askLocation, directionsTo, type Position } from "../../components/location";
import { linkClass } from "../../components/styles";
import { Button, ErrorMessage } from "../../components/ui";

export type Kind = "hospital" | "doctor";
export interface Spot extends Position {
  /** How the place is spoken of: "you" or a town. */
  name: string;
}
type Found = Schemas["OutsidePlaces"];
type Place = Found["places"][number];

export const newTab = { target: "_blank", rel: "noopener noreferrer" };
export const dial = (phone: string) => `tel:${phone.replace(/[^+\d]/g, "")}`;

export function KmSelect({ value, onChange }: { value: number; onChange: (km: number) => void }) {
  return (
    <label className="font-medium">
      Within
      <select
        value={value}
        onChange={(event) => onChange(Number(event.target.value))}
        className="mt-1 block control font-normal"
      >
        {[5, 10, 25, 50].map((km) => (
          <option key={km} value={km}>
            {km} km
          </option>
        ))}
      </select>
    </label>
  );
}

/** Where to look: this device's position, or a town typed in. */
export function WhereTo({
  onSpot,
  busy,
  children,
}: {
  onSpot: (spot: Spot) => void;
  busy?: boolean;
  /** Fields for the start of the row. */
  children?: ReactNode;
}) {
  const summary = useGet<Schemas["DirectorySummary"]>("/directory/summary");
  const near = useMutation({
    mutationFn: () => askLocation(),
    onSuccess: (here) => onSpot({ ...here, name: "you" }),
  });
  const towns = useMutation({
    mutationFn: async (name: string) =>
      (await (await send("POST", "/directory/towns", { name })).json()) as Schemas["Town"][],
    onSuccess: ([only, another]) => {
      if (only && !another) onSpot(only);
    },
  });
  const choices = towns.data ?? [];
  return (
    <div>
      <div className="flex flex-wrap items-end gap-x-4 gap-y-3">
        {children}
        <Button
          variant="secondary"
          disabled={near.isPending || busy}
          onClick={() => {
            towns.reset();
            near.mutate();
          }}
        >
          <MapPin size={20} aria-hidden />
          {near.isPending ? "Finding you…" : "Near me"}
        </Button>
        {summary.data?.town_search && (
          <form
            className="flex min-w-0 flex-1 basis-64 items-end gap-2"
            onSubmit={(event) => {
              event.preventDefault();
              near.reset();
              towns.mutate(String(new FormData(event.currentTarget).get("town")));
            }}
          >
            <label className="min-w-0 flex-1 font-medium">
              Or a town or area in India
              <input
                name="town"
                required
                minLength={2}
                maxLength={80}
                className="mt-1 block w-full control font-normal"
              />
            </label>
            <Button type="submit" variant="secondary" disabled={towns.isPending}>
              {towns.isPending ? "Looking…" : "Find"}
            </Button>
          </form>
        )}
      </div>
      {near.error && (
        <p role="alert" className="mt-3 note">
          {near.error.message}
        </p>
      )}
      <div className="mt-3 empty:hidden">
        <ErrorMessage error={towns.error} />
      </div>
      {towns.data && choices.length === 0 && (
        <p role="status" className="mt-3">
          No town with this name was found. Check the spelling, or try a larger town nearby.
        </p>
      )}
      {choices.length > 1 && (
        <fieldset className="mt-3">
          <legend className="font-medium">Which one?</legend>
          <div className="mt-1 flex flex-wrap gap-2">
            {choices.map((town) => (
              <Button
                key={`${town.latitude},${town.longitude}`}
                variant="secondary"
                onClick={() => {
                  onSpot(town);
                  towns.reset();
                }}
              >
                {town.name}
              </Button>
            ))}
          </div>
        </fieldset>
      )}
    </div>
  );
}

const kinds = { hospital: "Hospital", clinic: "Clinic", doctor: "Doctor's practice" };

function PlaceRow({ place }: { place: Place }) {
  const own = place.hospital_id
    ? `/app/hospitals/${place.hospital_id}`
    : place.doctor_id
      ? `/app/doctors/${place.doctor_id}`
      : null;
  return (
    <li className="py-4">
      <p className="flex flex-wrap items-center gap-x-3 gap-y-1">
        <span className="font-semibold break-words">{place.name}</span>
        {own ? (
          <span className="rounded-md bg-mint px-2 py-0.5 text-sm font-semibold text-leaf-dark">
            Also on PulseIQ
          </span>
        ) : (
          <span className="rounded-md border border-control px-2 py-0.5 text-sm text-muted">
            Not on PulseIQ
          </span>
        )}
      </p>
      <p className="text-muted">
        {[place.kind && kinds[place.kind], place.address, `${place.distance_km} km away`]
          .filter(Boolean)
          .join(", ")}
      </p>
      {place.specializations.length > 0 && <p>{place.specializations.join(", ")}</p>}
      {(place.emergency || place.opening_hours) && (
        <p className="text-sm text-muted">
          {place.emergency && "The map says it has an emergency department. "}
          {place.opening_hours && `Hours on the map: ${place.opening_hours}`}
        </p>
      )}
      <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
        {own && (
          <Link to={own} className={linkClass}>
            Open on PulseIQ
          </Link>
        )}
        {place.booking_url && (
          <a href={place.booking_url} {...newTab} className={linkClass}>
            Their booking page
          </a>
        )}
        {place.phone && (
          <a href={dial(place.phone)} className={linkClass}>
            Call {place.phone}
          </a>
        )}
        {place.website && (
          <a href={place.website} {...newTab} className={linkClass}>
            Website
          </a>
        )}
        <a href={directionsTo(place)} {...newTab} className={linkClass}>
          Directions
        </a>
      </div>
    </li>
  );
}

const AT_ONCE = 10;
const MOST = 60; // the server gives no more
const words: Record<Kind, { title: string; many: string; one: string }> = {
  hospital: { title: "Hospitals outside PulseIQ", many: "hospitals", one: "hospital" },
  doctor: {
    title: "Clinics and doctors outside PulseIQ",
    many: "clinics and practices",
    one: "clinic or practice",
  },
};

/** Places from the public map, always apart from the registered ones. */
export function OutsideList({
  kind,
  spot,
  radius,
  specialization,
}: {
  kind: Kind;
  spot: Spot;
  radius: number;
  specialization?: string;
}) {
  const [shown, setShown] = useState(AT_ONCE);
  const [filter, setFilter] = useState("");
  const search = useMutation({
    mutationFn: async () => {
      const { latitude, longitude } = spot;
      const body = { kind, latitude, longitude, radius_km: radius, specialization };
      return (await (await send("POST", "/directory/outside", body)).json()) as Found;
    },
  });
  const wanted = filter.trim().toLowerCase();
  const places = (search.data?.places ?? []).filter(({ name, address }) =>
    `${name} ${address ?? ""}`.toLowerCase().includes(wanted),
  );
  const { title, many, one } = words[kind];
  return (
    <section className="rounded-2xl border-2 border-dashed border-control p-5 sm:p-6">
      <h2 className="text-lg font-bold">{title}</h2>
      <p className="mt-1 max-w-2xl text-muted">
        From a public map, within {radius} km of {spot.name}. PulseIQ has not checked these places.
        Those marked “Not on PulseIQ” can't be booked here. Call before you go: the map may be out
        of date.
      </p>
      {!search.data && (
        <>
          <Button
            variant="secondary"
            className="mt-3"
            disabled={search.isPending}
            onClick={() => search.mutate()}
          >
            {search.isPending ? "Looking…" : "Look on the public map"}
          </Button>
          <p className="mt-2 text-sm text-muted">
            This sends the position, rounded to about 1 km, to the map service. Nothing else about
            you is sent.
          </p>
        </>
      )}
      <div className="mt-3 empty:hidden">
        <ErrorMessage error={search.error} />
      </div>
      {search.data &&
        (search.data.places.length === 0 ? (
          <p className="mt-3">
            The map shows no {one}
            {specialization && ` marked ${specialization}`} within {radius} km. The map is
            incomplete, so there may be some anyway.
          </p>
        ) : (
          <>
            <label className="mt-3 block max-w-sm font-medium">
              Find by name in this list
              <input
                type="search"
                value={filter}
                onChange={(event) => setFilter(event.target.value)}
                className="mt-1 block w-full control font-normal"
              />
            </label>
            <p role="status" className="mt-3 text-muted">
              {search.data.places.length >= MOST && !wanted
                ? `The ${MOST} nearest ${many}`
                : `${places.length} ${places.length === 1 ? one : many}, nearest first`}
            </p>
            <ul className="divide-y divide-line">
              {places.slice(0, shown).map((place) => (
                <PlaceRow key={place.ref} place={place} />
              ))}
            </ul>
            {places.length > shown && (
              <Button variant="secondary" onClick={() => setShown(shown + AT_ONCE)}>
                Show more
              </Button>
            )}
            <p className="mt-3 text-sm text-muted">{search.data.credit}</p>
          </>
        ))}
    </section>
  );
}

/** Says plainly why there is no outside search, instead of leaving it out. */
export const OutsideOff = () => (
  <p className="text-muted">Looking up places outside PulseIQ is turned off on this server.</p>
);
