import type { ReactNode } from "react";

import { send, type Schemas } from "../../api/client";
import { useAction, useGet } from "../../api/hooks";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";

function Review({ path, name, children }: { path: string; name: string; children: ReactNode }) {
  const decide = useAction((approve: boolean) => send("POST", `${path}/decision`, { approve }));
  return (
    <li className="flex flex-wrap items-center justify-between gap-3 py-3">
      <div className="min-w-0 flex-1 basis-60 break-words">
        {children}
        <ErrorMessage error={decide.error} />
      </div>
      <div className="flex gap-2">
        <Button
          disabled={decide.isPending}
          aria-label={`Approve ${name}`}
          onClick={() => decide.mutate(true)}
        >
          Approve
        </Button>
        <Button
          variant="secondary"
          disabled={decide.isPending}
          aria-label={`Reject ${name}`}
          onClick={() => decide.mutate(false)}
        >
          Reject
        </Button>
      </div>
    </li>
  );
}

export function AdminPage() {
  const hospitals = useGet<Schemas["HospitalOut"][]>("/admin/hospitals?status=pending");
  const claims = useGet<Schemas["ClaimReview"][]>("/admin/claims");
  const doctors = useGet<Schemas["PendingDoctorOut"][]>("/admin/doctors");
  return (
    <>
      <h1 className="page-title">Reviews</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Approving records your decision. PulseIQ does not check details with a medical council or
        any registry, so check them yourself first.
      </p>
      <div className="space-y-5">
        <Section title="Hospitals waiting for approval">
          <Loaded query={hospitals}>
            {(items) =>
              items.length === 0 ? (
                <p className="text-muted">None waiting.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {items.map((h) => (
                    <Review key={h.id} path={`/admin/hospitals/${h.id}`} name={h.name}>
                      <p className="font-medium">{h.name}</p>
                      <p className="text-muted">
                        {h.address}, {h.city}, {h.phone}
                      </p>
                    </Review>
                  ))}
                </ul>
              )
            }
          </Loaded>
        </Section>
        <Section title="Doctors waiting for review">
          <Loaded query={doctors}>
            {(items) =>
              items.length === 0 ? (
                <p className="text-muted">None waiting.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {items.map((d) => (
                    <Review key={d.id} path={`/admin/doctors/${d.id}`} name={d.full_name}>
                      <p className="font-medium">
                        {d.full_name}{" "}
                        <span className="font-normal text-muted">({d.specialization})</span>
                      </p>
                      <p className="text-muted">
                        Registration {d.registration_no}, {d.council}
                        {d.hospital_name &&
                          `, ${d.hospital_name} (its administrator can also review)`}
                      </p>
                    </Review>
                  ))}
                </ul>
              )
            }
          </Loaded>
        </Section>
        <Section title="Claims on map listings">
          <p className="mb-2 max-w-2xl text-muted">
            An account says that a place on the public map is theirs. Use a phone number or address
            you found yourself, not only what the claim says.
          </p>
          <Loaded query={claims}>
            {(items) =>
              items.length === 0 ? (
                <p className="text-muted">None waiting.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {items.map((claim) => (
                    <Review
                      key={claim.id}
                      path={`/admin/claims/${claim.id}`}
                      name={`${claim.account_name}'s claim on ${claim.place_name}`}
                    >
                      <p className="font-medium">
                        {claim.account_name}{" "}
                        <span className="font-normal text-muted">
                          ({claim.account_kind}) claims {claim.place_name}
                          {claim.place_address && `, ${claim.place_address}`}
                        </span>
                      </p>
                      <p className="whitespace-pre-line text-muted">Proof given: {claim.proof}</p>
                      {!claim.account_ready && (
                        <p className="font-medium text-attention">
                          Review the account itself first. The claim can't be approved before that.
                        </p>
                      )}
                    </Review>
                  ))}
                </ul>
              )
            }
          </Loaded>
        </Section>
      </div>
    </>
  );
}
