import { useMutation } from "@tanstack/react-query";
import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { ConfirmButton } from "../../components/ConfirmButton";
import { formatDay, formValues } from "../../components/format";
import { Button, ErrorMessage, Field, Loaded, Section } from "../../components/ui";
import { KmSelect, WhereTo, type Kind, type Spot } from "./Outside";

type Claim = Schemas["ClaimOut"];
type Place = Schemas["OutsidePlaces"]["places"][number];

const statuses: Record<Claim["status"], string> = {
  pending: "Waiting for a reviewer",
  approved: "Accepted. On the map, patients now see a link to your PulseIQ page.",
  rejected: "Not accepted. You can try again with other proof.",
};

/** Looks up the map and lets the owner choose the one entry that is theirs. */
function Choose({ kind, path }: { kind: Kind; path: string }) {
  const [radius, setRadius] = useState(5);
  const [name, setName] = useState("");
  const [chosen, setChosen] = useState<Place>();
  const search = useMutation({
    mutationFn: async ({ latitude, longitude }: Spot) => {
      const body = { kind, latitude, longitude, radius_km: radius };
      const response = await send("POST", "/directory/outside", body);
      return (await response.json()) as Schemas["OutsidePlaces"];
    },
  });
  const claim = useAction((form: HTMLFormElement) =>
    send("POST", path, { place_ref: chosen?.ref, ...formValues(form) }),
  );
  const places = (search.data?.places ?? []).filter((place) =>
    place.name.toLowerCase().includes(name.trim().toLowerCase()),
  );
  if (chosen) {
    return (
      <form
        className="mt-4 space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          claim.mutate(event.currentTarget);
        }}
      >
        <p>
          <span className="font-semibold">{chosen.name}</span>
          {chosen.address && `, ${chosen.address}`}
        </p>
        <Field
          label="How can a reviewer check that it is yours?"
          name="proof"
          multiline
          required
          minLength={10}
          maxLength={500}
          hint="For example, a phone number on the official website that the reviewer can call. Don't write passwords or patient details."
          error={claim.error}
        />
        <ErrorMessage error={claim.error} />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" disabled={claim.isPending}>
            {claim.isPending ? "Sending…" : "Send claim"}
          </Button>
          <Button variant="secondary" onClick={() => setChosen(undefined)}>
            Choose another
          </Button>
        </div>
      </form>
    );
  }
  return (
    <div className="mt-4 space-y-4">
      <div>
        <WhereTo busy={search.isPending} onSpot={(spot) => search.mutate(spot)}>
          <KmSelect value={radius} onChange={setRadius} />
        </WhereTo>
      </div>
      {search.isPending && <p role="status">Looking on the map…</p>}
      <ErrorMessage error={search.error} />
      {search.data && (
        <>
          <label className="block max-w-sm font-medium">
            Find by name in this list
            <input
              type="search"
              value={name}
              onChange={(event) => setName(event.target.value)}
              className="mt-1 block w-full control font-normal"
            />
          </label>
          {places.length === 0 ? (
            <p>Nothing with this name is on the map here.</p>
          ) : (
            <ul className="max-h-96 divide-y divide-line overflow-y-auto">
              {places.map((place) => (
                <li key={place.ref} className="flex items-center justify-between gap-3 py-2">
                  <span className="min-w-0 break-words">
                    {place.name}
                    <span className="block text-sm text-muted">{place.address}</span>
                  </span>
                  <Button
                    variant="secondary"
                    aria-label={`${place.name} is mine`}
                    onClick={() => setChosen(place)}
                  >
                    This is mine
                  </Button>
                </li>
              ))}
            </ul>
          )}
          <p className="text-sm text-muted">{search.data.credit}</p>
        </>
      )}
    </div>
  );
}

/** A registered hospital or doctor links their own entry on the public map to this account. */
export function ClaimSection({ kind }: { kind: Kind }) {
  const path = `/${kind}/claim`;
  const summary = useGet<Schemas["DirectorySummary"]>("/directory/summary");
  const claim = useGet<Claim | null>(path);
  const withdraw = useAction(() => send("DELETE", path));
  if (!summary.data?.outside_search) return null;
  return (
    <Section title="Your place on the public map">
      <p className="max-w-2xl text-muted">
        Patients can also look for places on a public map. If yours is there, claim it, and a link
        to your PulseIQ page is added after a reviewer has checked it. PulseIQ never makes an
        account from the map by itself.
      </p>
      <Loaded query={claim}>
        {(mine) => (
          <>
            {mine && (
              <div className="mt-4 note">
                <p className="font-semibold break-words">{mine.place_name}</p>
                <p>{statuses[mine.status]}</p>
                <p className="text-sm text-muted">Claimed {formatDay(mine.created_at)}</p>
                {mine.status !== "rejected" && (
                  <div className="mt-1 -ml-2">
                    <ConfirmButton
                      label="Withdraw claim"
                      question="Remove the link between this place and your account?"
                      onConfirm={() => withdraw.mutateAsync()}
                    />
                  </div>
                )}
              </div>
            )}
            {(!mine || mine.status === "rejected") && <Choose kind={kind} path={path} />}
          </>
        )}
      </Loaded>
    </Section>
  );
}
