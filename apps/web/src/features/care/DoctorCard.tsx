import { Link } from "react-router";

import type { Schemas } from "../../api/client";
import { formatDateTime } from "../../components/format";
import { buttonClass, linkClass } from "../../components/styles";

export type Doctor = Schemas["DoctorPublic"];

export function SampleBadge({ what }: { what: "doctor" | "hospital" }) {
  return (
    <span className="inline-block rounded-md border border-attention px-2 py-0.5 text-sm font-semibold text-attention">
      Sample, not a real {what}
    </span>
  );
}

export const formatFee = (fee: number | null) =>
  fee === null ? "Fee not given" : fee === 0 ? "No fee" : `₹${fee.toLocaleString("en-IN")}`;

export const experience = (doctor: Doctor) =>
  doctor.years_experience != null &&
  `${doctor.years_experience} year${doctor.years_experience === 1 ? "" : "s"} of experience`;

export function DoctorCard({ doctor }: { doctor: Doctor }) {
  return (
    <li className="card flex flex-wrap items-start justify-between gap-x-6 gap-y-3">
      <div className="min-w-0 flex-1 basis-64 break-words">
        <p className="flex flex-wrap items-center gap-2">
          <span className="text-lg font-bold">{doctor.full_name}</span>
          {doctor.is_sample && <SampleBadge what="doctor" />}
        </p>
        <p className="font-medium text-leaf-dark">{doctor.specialization}</p>
        <p className="text-muted">
          {[doctor.qualifications, experience(doctor)].filter(Boolean).join(", ")}
        </p>
        <p className="text-muted">
          {doctor.hospital_id ? (
            <>
              <Link to={`/app/hospitals/${doctor.hospital_id}`} className={linkClass}>
                {doctor.hospital_name}
              </Link>
              {doctor.city && `, ${doctor.city}`}
            </>
          ) : (
            ["Independent practice", doctor.city].filter(Boolean).join(", ")
          )}
        </p>
      </div>
      <div className="flex flex-col gap-2 sm:items-end sm:text-right">
        <p className="font-semibold">{formatFee(doctor.consultation_fee)}</p>
        <p className="text-sm text-muted">
          {doctor.next_free
            ? `Next free ${formatDateTime(doctor.next_free)}`
            : "No free times at the moment"}
        </p>
        <Link
          to={`/app/doctors/${doctor.id}`}
          aria-label={`View and book ${doctor.full_name}`}
          className={buttonClass("secondary")}
        >
          View and book
        </Link>
      </div>
    </li>
  );
}
