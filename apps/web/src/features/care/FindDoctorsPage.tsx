import { useState } from "react";
import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { linkClass } from "../../components/styles";
import { Button, Loaded } from "../../components/ui";
import { DoctorCard, type Doctor } from "./DoctorCard";
import { KmSelect, OutsideList, OutsideOff, WhereTo, type Spot } from "./Outside";
import { useFilters } from "./useFilters";

const control = "mt-1 block w-full control font-normal";
const AT_ONCE = 20;
const fees = [300, 500, 1000, 2000];
const soon = [
  ["1", "Today or tomorrow"],
  ["3", "Within 3 days"],
  ["7", "Within a week"],
] as const;
const orders = [
  ["", "Name"],
  ["soonest", "Soonest free time"],
  ["fee", "Lowest fee"],
] as const;

function NothingFound({ filtered, onClear }: { filtered: boolean; onClear: () => void }) {
  const summary = useGet<Schemas["DirectorySummary"]>("/directory/summary");
  return (
    <Loaded query={summary}>
      {({ doctors, cities }) =>
        doctors === 0 ? (
          <div className="note space-y-2">
            <p className="font-semibold">No doctors are registered on PulseIQ yet.</p>
            <p>
              A doctor appears here after they create a doctor account, add their registration
              details and a reviewer accepts them. PulseIQ never lists doctors who haven't joined.
            </p>
            <p>
              <Link to="/app/hospitals" className={linkClass}>
                Find hospitals
              </Link>{" "}
              to get care near you.
            </p>
          </div>
        ) : (
          <div className="note space-y-2">
            <p className="font-semibold">
              None of the {doctors} registered doctors match this search.
            </p>
            {cities.length > 0 && <p>Cities with doctors or hospitals: {cities.join(", ")}.</p>}
            {filtered && (
              <Button variant="secondary" className="bg-surface" onClick={onClear}>
                Show all doctors
              </Button>
            )}
          </div>
        )
      }
    </Loaded>
  );
}

export function FindDoctorsPage() {
  const { query, value, set, clear, search } = useFilters();
  const specializations = useGet<string[]>("/directory/specializations");
  const hospitals = useGet<Schemas["HospitalPublic"][]>("/directory/hospitals");
  const summary = useGet<Schemas["DirectorySummary"]>("/directory/summary");
  const doctors = useGet<Doctor[]>(`/directory/doctors?${query}`);
  const [shown, setShown] = useState(AT_ONCE);
  const [spot, setSpot] = useState<Spot>();
  const [radius, setRadius] = useState(10);
  const specialization = value("specialization");
  const filters: [name: string, label: string, options: (readonly [string, string])[]][] = [
    [
      "specialization",
      "Specialization",
      [["", "Any"], ...(specializations.data ?? []).map((s) => [s, s] as const)],
    ],
    [
      "hospital_id",
      "Hospital",
      [["", "Any"], ...(hospitals.data ?? []).map((h) => [h.id, h.name] as const)],
    ],
    ["city", "City", [["", "Any"], ...(summary.data?.cities ?? []).map((c) => [c, c] as const)]],
    [
      "max_fee",
      "Fee up to",
      [
        ["", "Any"],
        ...fees.map((fee) => [String(fee), `₹${fee.toLocaleString("en-IN")}`] as const),
      ],
    ],
    ["within_days", "Free", [["", "Any time"], ...soon]],
    ["sort", "Sort by", [...orders]],
  ];
  return (
    <>
      <h1 className="page-title">Find Doctors</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Doctors with a PulseIQ account. A reviewer has accepted each one's registration details.
        PulseIQ does not check them with a medical council.
      </p>
      <form
        role="search"
        className="card mb-6 grid grid-cols-2 gap-4 lg:grid-cols-3"
        onSubmit={(event) => event.preventDefault()}
      >
        <label className="col-span-full font-medium">
          Name, specialization, hospital or city
          <input
            type="search"
            maxLength={100}
            {...search}
            placeholder="For example: heart, or a doctor's name"
            className={control}
          />
        </label>
        {filters.map(([name, label, options]) => (
          <label key={name} className="min-w-0 font-medium">
            {label}
            <select
              value={value(name)}
              onChange={(event) => set(name, event.target.value)}
              className={control}
            >
              {options.map(([choice, text]) => (
                <option key={choice} value={choice}>
                  {text}
                </option>
              ))}
            </select>
          </label>
        ))}
        {query !== "" && (
          <Button variant="secondary" className="justify-self-start" onClick={clear}>
            Clear
          </Button>
        )}
      </form>
      <Loaded query={doctors} lines={6}>
        {(items) =>
          items.length === 0 ? (
            <NothingFound filtered={query !== ""} onClear={clear} />
          ) : (
            <>
              <p role="status" className="mb-3 text-muted">
                {items.length} {items.length === 1 ? "doctor" : "doctors"}
              </p>
              <ul className="space-y-4">
                {items.slice(0, shown).map((doctor) => (
                  <DoctorCard key={doctor.id} doctor={doctor} />
                ))}
              </ul>
              {items.length > shown && (
                <Button
                  variant="secondary"
                  className="mt-4"
                  onClick={() => setShown(shown + AT_ONCE)}
                >
                  Show more
                </Button>
              )}
            </>
          )
        }
      </Loaded>
      {summary.data && (
        <section className="mt-10 space-y-4">
          <h2 className="text-lg font-bold">Not found here?</h2>
          {summary.data.outside_search ? (
            <>
              <div className="card">
                <WhereTo onSpot={setSpot}>
                  <KmSelect value={radius} onChange={setRadius} />
                </WhereTo>
              </div>
              {spot ? (
                <OutsideList
                  key={`${spot.latitude},${spot.longitude},${radius},${specialization}`}
                  kind="doctor"
                  spot={spot}
                  radius={radius}
                  specialization={specialization || undefined}
                />
              ) : (
                <p className="text-muted">
                  Choose a place to look for clinics and doctors outside PulseIQ on a public map.
                </p>
              )}
            </>
          ) : (
            <OutsideOff />
          )}
        </section>
      )}
    </>
  );
}
