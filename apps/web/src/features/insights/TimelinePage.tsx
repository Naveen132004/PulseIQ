import { useInfiniteQuery } from "@tanstack/react-query";
import { useState } from "react";

import { send, type Schemas } from "../../api/client";
import { retryIfUseful } from "../../api/hooks";
import { formatDate } from "../../components/format";
import { Button, ErrorMessage, Loaded } from "../../components/ui";
import { formatTime } from "../care/labels";

type Timeline = Schemas["Timeline"];
type Kind = Timeline["events"][number]["kind"];

const kinds: Record<Kind, string> = {
  alert: "Alerts",
  symptom: "Symptoms",
  report: "Reports",
  medication: "Medicines",
  condition: "Conditions",
  surgery: "Surgeries",
  appointment: "Appointments",
  device: "Devices",
  sos: "SOS",
};

export function TimelinePage() {
  const [chosen, setChosen] = useState<Kind[]>([]);
  const filter = chosen.map((kind) => `&kind=${kind}`).join("");
  const timeline = useInfiniteQuery({
    queryKey: ["/patient/timeline", filter],
    initialPageParam: "",
    queryFn: async ({ pageParam }) => {
      const before = pageParam && `&before=${pageParam}`;
      const response = await send("GET", `/patient/timeline?count=40${before}${filter}`);
      return (await response.json()) as Timeline;
    },
    getNextPageParam: (page) => page.earlier ?? undefined,
    retry: retryIfUseful,
  });
  return (
    <>
      <h1 className="page-title">Health Timeline</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Everything in your record in the order it happened. What you log under Women's Health is
        never shown here.
      </p>
      <div className="mb-6 flex flex-wrap gap-2" role="group" aria-label="Show only">
        {(Object.keys(kinds) as Kind[]).map((kind) => {
          const on = chosen.includes(kind);
          return (
            <Button
              key={kind}
              variant={on ? "primary" : "secondary"}
              aria-pressed={on}
              onClick={() => setChosen(on ? chosen.filter((k) => k !== kind) : [...chosen, kind])}
            >
              {kinds[kind]}
            </Button>
          );
        })}
      </div>
      <Loaded query={timeline}>
        {({ pages }) => {
          const events = pages.flatMap((page) => page.events);
          if (events.length === 0) {
            return (
              <p className="note">
                {chosen.length
                  ? "Nothing of this kind is in your record."
                  : "Nothing in your record yet. Add a condition, a medicine or a report, or connect a device."}
              </p>
            );
          }
          const days = [...new Set(events.map(({ day }) => day))];
          return (
            <>
              <ol className="space-y-6 border-l-2 border-line pl-6">
                {days.map((day) => (
                  <li key={day} className="relative">
                    <span
                      aria-hidden="true"
                      className="absolute top-2 -left-[1.95rem] size-3 rounded-full bg-leaf"
                    />
                    <h2 className="font-bold">{formatDate(day)}</h2>
                    <ul className="mt-1 space-y-2">
                      {events
                        .filter((event) => event.day === day)
                        .map((event, i) => (
                          <li key={`${event.kind}${event.title}${i}`} className="break-words">
                            <span className="font-medium">{event.title}</span>{" "}
                            <span className="text-sm text-muted">
                              {event.at && formatTime(event.at)}
                            </span>
                            {event.detail && <p className="text-muted">{event.detail}</p>}
                          </li>
                        ))}
                    </ul>
                  </li>
                ))}
              </ol>
              <div className="mt-6 space-y-3">
                <ErrorMessage error={timeline.error} />
                {timeline.hasNextPage ? (
                  <Button
                    variant="secondary"
                    disabled={timeline.isFetchingNextPage}
                    onClick={() => void timeline.fetchNextPage()}
                  >
                    {timeline.isFetchingNextPage ? "Loading…" : "Show earlier"}
                  </Button>
                ) : (
                  <p className="text-muted">That is everything.</p>
                )}
              </div>
            </>
          );
        }}
      </Loaded>
    </>
  );
}
