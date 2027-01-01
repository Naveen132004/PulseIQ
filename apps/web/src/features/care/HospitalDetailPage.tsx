import { Link, useParams } from "react-router";

import type { Schemas } from "../../api/client";
import { useGet } from "../../api/hooks";
import { directionsTo } from "../../components/location";
import { buttonClass, linkClass } from "../../components/styles";
import { Loaded, Section } from "../../components/ui";
import { DoctorCard, SampleBadge } from "./DoctorCard";
import { dial } from "./Outside";

export function HospitalDetailPage() {
  const { hospitalId = "" } = useParams();
  const hospital = useGet<Schemas["HospitalDetail"]>(`/directory/hospitals/${hospitalId}`);
  return (
    <Loaded query={hospital}>
      {(found) => (
        <div className="space-y-6">
          <div>
            <Link to="/app/hospitals" className={linkClass}>
              All hospitals
            </Link>
            <h1 className="mt-2 page-title break-words">{found.name}</h1>
            {found.is_sample && (
              <p className="mt-2">
                <SampleBadge what="hospital" />
              </p>
            )}
            <p className="mt-2 text-muted">
              {found.address}, {found.city}
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <a href={dial(found.phone)} className={buttonClass()}>
                Call {found.phone}
              </a>
              <a
                href={directionsTo(found)}
                target="_blank"
                rel="noopener noreferrer"
                className={buttonClass("secondary")}
              >
                Directions
              </a>
              {found.website && (
                <a
                  href={found.website}
                  target="_blank"
                  rel="noopener noreferrer"
                  className={linkClass}
                >
                  Website
                </a>
              )}
            </div>
          </div>
          <Section title="Departments">
            {found.departments.length === 0 ? (
              <p className="text-muted">The hospital hasn't listed any.</p>
            ) : (
              <ul className="flex flex-wrap gap-2">
                {found.departments.map((department) => (
                  <li key={department} className="rounded-lg bg-mint px-3 py-1 text-leaf-dark">
                    {department}
                  </li>
                ))}
              </ul>
            )}
          </Section>
          <section>
            <h2 className="mb-3 text-xl font-bold">Doctors you can book</h2>
            {found.doctor_list.length === 0 ? (
              <p className="note">
                No doctor at this hospital takes bookings on PulseIQ yet. Call the hospital instead.
              </p>
            ) : (
              <ul className="space-y-4">
                {found.doctor_list.map((doctor) => (
                  <DoctorCard key={doctor.id} doctor={doctor} />
                ))}
              </ul>
            )}
          </section>
        </div>
      )}
    </Loaded>
  );
}
