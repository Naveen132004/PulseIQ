import { Link } from "react-router";

import { send, type Schemas } from "../../api/client";
import { useAction } from "../../api/hooks";
import { formatDateTime } from "../../components/format";
import { linkButton } from "../../components/styles";
import { Button, ErrorMessage, Loaded, Section } from "../../components/ui";
import { useMe } from "../auth/session";
import { Reminders } from "./Reminders";
import { useNotifications } from "./useNotifications";

type Item = Schemas["NotificationOut"];

/** Where each kind of message leads, for the accounts that have such a page. */
const pages: Record<string, Partial<Record<Item["kind"], [to: string, label: string]>>> = {
  patient: {
    appointment: ["/app/appointments", "Open appointments"],
    sharing: ["/app/sharing", "Open sharing"],
    alert: ["/app/alerts", "Open alerts"],
  },
  doctor: {
    appointment: ["/doctor", "Open appointments"],
    sharing: ["/doctor", "Open patients"],
    account: ["/doctor/profile", "Open profile"],
  },
};

export function NotificationsPage() {
  const me = useMe();
  const role = me.data?.role ?? "";
  const list = useNotifications();
  const read = useAction((id?: string) =>
    send("POST", id ? `/me/notifications/${id}/read` : "/me/notifications/read"),
  );
  return (
    <>
      <h1 className="page-title">Notifications</h1>
      <p className="mt-2 mb-6 max-w-2xl text-muted">
        Messages appear here while PulseIQ is open. They are not sent to your phone or email, so
        don't rely on them for anything urgent.
      </p>
      <div className="space-y-5">
        <Section
          title="Messages"
          action={
            !!list.data?.unread && (
              <Button variant="secondary" disabled={read.isPending} onClick={() => read.mutate("")}>
                Mark all as read
              </Button>
            )
          }
        >
          <ErrorMessage error={read.error} />
          <Loaded query={list}>
            {({ items }) =>
              items.length === 0 ? (
                <p className="text-muted">No messages yet.</p>
              ) : (
                <ul className="divide-y divide-line">
                  {items.map((item) => {
                    const page = pages[role]?.[item.kind];
                    const unread = !item.read_at;
                    return (
                      <li
                        key={item.id}
                        className="flex flex-wrap items-start justify-between gap-x-4 gap-y-1 py-3"
                      >
                        <div className="min-w-0 flex-1 basis-60 break-words">
                          <p className={unread ? "font-semibold" : ""}>
                            {unread && <span className="text-leaf">New: </span>}
                            {item.kind === "reminder" && "Reminder: "}
                            {item.text}
                          </p>
                          <p className="text-sm text-muted">{formatDateTime(item.created_at)}</p>
                        </div>
                        <div className="flex items-center gap-1">
                          {page && (
                            <Link
                              to={page[0]}
                              className={linkButton}
                              onClick={() => unread && read.mutate(item.id)}
                            >
                              {page[1]}
                            </Link>
                          )}
                          {unread && (
                            <button
                              type="button"
                              className={linkButton}
                              disabled={read.isPending}
                              onClick={() => read.mutate(item.id)}
                            >
                              Mark as read
                            </button>
                          )}
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )
            }
          </Loaded>
        </Section>
        {role === "patient" && <Reminders />}
      </div>
    </>
  );
}
