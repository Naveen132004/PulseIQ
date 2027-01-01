import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { directionsTo } from "../../components/location";
import { buttonClass, linkClass } from "../../components/styles";
import { Button, ErrorMessage, Loaded } from "../../components/ui";
import { SampleBadge } from "./DoctorCard";
import { dial, KmSelect, newTab, OutsideList, OutsideOff, WhereTo, type Spot } from "./Outside";
import { useFilters } from "./useFilters";

type Hospital = Schemas["HospitalPublic"];
const control = "mt-1 block w-full control font-normal";

export function HospitalCard({ hospital }: { hospital: Hospital }) {
  return (
    <li className="card">
      <div className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2">
        <div className="min-w-0 flex-1 basis-64 break-words">
          <p className="flex flex-wrap items-center gap-2">
            <span className="text-lg font-bold">{hospital.name}</span>
            {hospital.is_sample && <SampleBadge what="hospital" />}
          </p>
          <p className="text-muted">
            {hospital.address}, {hospital.city}
            {hospital.distance_km != null && ` (${hospital.distance_km} km away)`}
          </p>
          <p className="mt-1">
            {hospital.departments.length > 0
              ? hospital.departments.join(", ")
              : "No departments listed"}
          </p>
        </div>
        <p className="font-semibold">
          {hospital.doctors === 1
            ? "1 doctor to book"
            : hospital.doctors
              ? `${hospital.doctors} doctors to book`
              : "No doctors to book yet"}
        </p>
      </div>
      <div className="mt-3 flex flex-wrap items-center gap-3">
        <Link
          to={`/app/hospitals/${hospital.id}`}
          aria-label={`Details of ${hospital.name}`}
          className={buttonClass("secondary")}
        >
          Details and doctors
        </Link>
        <a href={directionsTo(hospital)} {...newTab} className={linkClass}>
          Directions
        </a>
        <a href={dial(hospital.phone)} className={linkClass}>
          Call {hospital.phone}
        </a>
      </div>
    </li>
  );
}

export function FindHospitalsPage() {
  const { query, value, set, clear, search } = useFilters();
  const summary = useGet<Schemas["DirectorySummary"]>("/directory/summary");
  const [radius, setRadius] = useState(10);
  const near = useMutation({
    mutationFn: async (spot: Spot) => {
      const { latitude, longitude } = spot;
      const body = { latitude, longitude, radius_km: radius };
      const response = await send("POST", "/directory/hospitals/nearby", body);
      return { spot, radius, hospitals: (await response.json()) as Hospital[] };
    },
  });
  const all = useGet<Hospital[]>(`/directory/hospitals?${query}`, !near.data);
  const registered = near.data ? { ...all, data: near.data.hospitals } : all;
  return (
    <>
      <h1 className="page-title">Find Hospitals</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        In an emergency, call{" "}
        <a href="tel:112" className="font-semibold text-critical underline">
          112
        </a>{" "}
        instead of searching here.
      </p>
      <div className="card mb-6 space-y-5">
        <form
          role="search"
          className="grid gap-4 sm:grid-cols-[2fr_1fr]"
          onSubmit={(event) => event.preventDefault()}
        >
          <label className="font-medium">
            Hospital, department or city
            <input
              type="search"
              maxLength={100}
              value={search.value}
              onChange={(event) => {
                near.reset();
                search.onChange(event);
              }}
              className={control}
            />
          </label>
          <label className="font-medium">
            City
            <select
              value={value("city")}
              onChange={(event) => {
                near.reset();
                set("city", event.target.value);
              }}
              className={control}
            >
              <option value="">Any</option>
              {summary.data?.cities.map((city) => (
                <option key={city}>{city}</option>
              ))}
            </select>
          </label>
        </form>
        <div className="border-t border-line pt-4">
          <WhereTo busy={near.isPending} onSpot={(spot) => near.mutate(spot)}>
            <KmSelect value={radius} onChange={setRadius} />
          </WhereTo>
        </div>
        <p className="text-sm text-muted">
          For “Near me” your browser asks first. PulseIQ uses the position for this search and
          doesn't store it.
        </p>
      </div>
      <div className="mb-6 empty:hidden">
        <ErrorMessage error={near.error} />
      </div>
      <section className="mb-8">
        <h2 className="text-lg font-bold">Hospitals on PulseIQ</h2>
        <p className="mb-3 text-muted">
          {near.data
            ? `Within ${near.data.radius} km of ${near.data.spot.name}, nearest first.`
            : "Registered here and accepted by a reviewer. You can book their doctors."}
        </p>
        <Loaded query={registered} lines={5}>
          {(items) =>
            items.length > 0 ? (
              <ul className="space-y-4">
                {items.map((hospital) => (
                  <HospitalCard key={hospital.id} hospital={hospital} />
                ))}
              </ul>
            ) : (
              <p className="note">
                {summary.data?.hospitals === 0
                  ? "No hospital is registered on PulseIQ yet. A hospital appears here after it creates an account and a reviewer accepts it."
                  : near.data
                    ? "No registered hospital this close has given its position. Try a larger distance, or search by city."
                    : "No registered hospital matches this search."}
              </p>
            )
          }
        </Loaded>
        {(near.data || query !== "") && (
          <Button
            variant="secondary"
            className="mt-4"
            onClick={() => {
              near.reset();
              clear();
            }}
          >
            Show all registered hospitals
          </Button>
        )}
      </section>
      {summary.data &&
        (!summary.data.outside_search ? (
          <OutsideOff />
        ) : near.data ? (
          <OutsideList
            key={`${near.data.spot.latitude},${near.data.spot.longitude},${near.data.radius}`}
            kind="hospital"
            spot={near.data.spot}
            radius={near.data.radius}
          />
        ) : (
          <p className="text-muted">
            Choose “Near me” or a town to also look for hospitals outside PulseIQ on a public map.
          </p>
        ))}
    </>
  );
}
