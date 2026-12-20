import { useState } from "react";
import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { formValues } from "../../components/format";
import { buttonClass } from "../../components/styles";
import { Button, Loaded } from "../../components/ui";

type Doctor = Schemas["DoctorPublic"];
const control = "mt-1 block rounded-md border border-slate-400 bg-surface px-3 py-2 font-normal";

export function describeDoctor(doctor: Doctor) {
  return [
    doctor.specialization,
    doctor.qualifications,
    doctor.years_experience != null && `${doctor.years_experience} years of experience`,
    doctor.hospital_name && `${doctor.hospital_name}, ${doctor.city}`,
    doctor.department_name,
  ]
    .filter(Boolean)
    .join(" · ");
}

export function FindDoctorsPage() {
  const [query, setQuery] = useState("");
  const specializations = useGet<string[]>("/directory/specializations");
  const doctors = useGet<Doctor[]>(`/directory/doctors?${query}`);
  return (
    <>
      <h1 className="text-2xl font-semibold">Find a doctor</h1>
      <p className="mt-2 mb-6 text-muted">
        A reviewer has accepted each doctor's registration details. PulseIQ does not check them with
        a medical council.
      </p>
      <form
        role="search"
        className="mb-5 flex flex-wrap items-end gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          const values = formValues(event.currentTarget);
          const filled = Object.entries(values).filter(([, value]) => value !== null);
          setQuery(new URLSearchParams(filled as [string, string][]).toString());
        }}
      >
        <label className="min-w-0 flex-1 basis-52 font-medium">
          Name, hospital or city
          <input type="search" name="q" maxLength={100} className={`${control} w-full`} />
        </label>
        <label className="font-medium">
          Specialization
          <select name="specialization" className={control}>
            <option value="">Any</option>
            {specializations.data?.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </label>
        <Button type="submit" variant="secondary">
          Search
        </Button>
      </form>
      <Loaded query={doctors}>
        {(items) =>
          items.length === 0 ? (
            <p className="text-muted">No doctors match this search.</p>
          ) : (
            <ul className="divide-y divide-line rounded-md border border-line bg-surface px-5">
              {items.map((doctor) => (
                <li
                  key={doctor.id}
                  className="flex flex-wrap items-center justify-between gap-3 py-4"
                >
                  <div className="min-w-0 flex-1 basis-60 break-words">
                    <p className="font-medium">{doctor.full_name}</p>
                    <p className="text-muted">{describeDoctor(doctor)}</p>
                  </div>
                  <Link
                    to={`/app/doctors/${doctor.id}`}
                    aria-label={`Book ${doctor.full_name}`}
                    className={buttonClass("secondary")}
                  >
                    Book
                  </Link>
                </li>
              ))}
            </ul>
          )
        }
      </Loaded>
    </>
  );
}
