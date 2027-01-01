import { useMutation } from "@tanstack/react-query";
import { ChevronDown, LogOut, Menu, Siren, X, type LucideIcon } from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router";

import { buttonClass, linkClass } from "../components/styles";
import { ErrorMessage } from "../components/ui";
import { ConfirmSignUp } from "../features/auth/CodePages";
import { useMe, useSessionActions } from "../features/auth/session";
import { stopSensor } from "../features/devices/bluetooth";
import { useLiveUpdates } from "../features/live/updates";
import { useNotifications } from "../features/notices/useNotifications";
import { useProfile } from "../features/patient/useProfile";

const SkipLink = () => (
  <a
    href="#main"
    className="sr-only focus:not-sr-only focus:fixed focus:z-20 focus:bg-surface focus:p-3"
  >
    Skip to content
  </a>
);

const Logo = ({ to }: { to: string }) => (
  <Link to={to} className="flex items-center gap-2.5 rounded-lg text-xl font-bold">
    <img src="/favicon.svg" alt="" className="size-8" />
    PulseIQ
  </Link>
);

const Footer = () => (
  <footer className="px-5 py-6 text-sm text-muted sm:px-8">
    PulseIQ is a student project for health awareness. It does not diagnose or treat. In an
    emergency in India, call{" "}
    <a href="tel:112" className="font-semibold text-ink underline">
      112
    </a>
    .{" "}
    <Link to="/privacy" className="underline">
      Privacy notice
    </Link>
    {", "}
    <Link to="/status" className="underline">
      system status
    </Link>
  </footer>
);

function PublicFrame({ nav, children }: { nav?: ReactNode; children: ReactNode }) {
  return (
    <div className="mx-auto flex min-h-dvh max-w-6xl flex-col">
      <SkipLink />
      <header className="flex items-center justify-between gap-4 px-5 py-4 sm:px-8">
        <Logo to="/" />
        {nav}
      </header>
      <main id="main" className="w-full flex-1 px-3 pb-10 sm:px-8">
        {children}
      </main>
      <Footer />
    </div>
  );
}

export function PublicLayout() {
  return (
    <PublicFrame
      nav={
        <nav aria-label="Main" className="flex items-center gap-1 sm:gap-3">
          <NavLink
            to="/login"
            className="flex min-h-11 items-center rounded-lg px-3 font-semibold hover:bg-mint"
          >
            Log in
          </NavLink>
          <NavLink to="/register" className={`${buttonClass()} max-sm:hidden`}>
            Create account
          </NavLink>
        </nav>
      }
    >
      <Outlet />
    </PublicFrame>
  );
}

const Unread = ({ count }: { count: number }) => (
  <>
    {" "}
    <span className="ml-auto rounded-full bg-marigold px-2 text-sm font-bold text-ink">
      {count > 99 ? "99+" : count} <span className="sr-only">unread</span>
    </span>
  </>
);

export interface MenuItem {
  to: string;
  label: string;
  Icon: LucideIcon;
  /** Items with the same group are listed together under its name. */
  group?: string;
}

/** With more pages than this, each group opens on its own. */
const FLAT_MENU = 8;

const itemClass =
  "flex min-h-11 w-full items-center gap-3 rounded-lg px-3 py-1 lg:min-h-9 text-left transition-colors hover:bg-theatre-line aria-[current=page]:bg-white aria-[current=page]:font-semibold aria-[current=page]:text-theatre";

/** The signed-in frame for one kind of account. The first page is its home. */
export function AreaLayout({ pages }: { pages: MenuItem[] }) {
  const me = useMe();
  const { end } = useSessionActions();
  const logout = useMutation({ mutationFn: () => end() });
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();
  /** The group opened by hand, and on which page that was. Another page opens its own group. */
  const [chosen, setChosen] = useState<{ group?: string; on: string }>();
  const ready = !!me.data && !me.data.signup_pending;
  const unread = useNotifications(ready).data?.unread ?? 0;
  const profile = useProfile(ready && me.data?.role === "patient");
  useLiveUpdates(ready && me.data?.role === "patient");
  // A sensor must not go on sending after its owner has left.
  useEffect(() => stopSensor, []);
  const home = pages[0]?.to ?? "/";
  const sos = pages.find(({ to }) => to.endsWith("/sos"));

  if (me.data?.signup_pending) {
    return (
      <PublicFrame>
        <ConfirmSignUp me={me.data} />
      </PublicFrame>
    );
  }

  const shown = pages.filter(({ to }) => !to.endsWith("/cycle") || profile.data?.cycle_available);
  const groups = [...new Set(shown.map(({ group }) => group))];
  const folds = shown.length > FLAT_MENU;
  const here = shown.find(({ to }) => to !== home && pathname.startsWith(to))?.group;
  const openGroup = chosen?.on === pathname ? chosen.group : here;
  return (
    <div className="lg:grid lg:grid-cols-[16.5rem_minmax(0,1fr)]">
      <SkipLink />
      <header className="on-dark z-10 bg-theatre text-white max-lg:sticky max-lg:top-0 lg:sticky lg:top-0 menu-scroll lg:flex lg:h-dvh lg:flex-col lg:overflow-y-auto">
        <div className="flex items-center justify-between gap-2 px-4 py-3 lg:px-6 lg:py-5">
          <Logo to={home} />
          <div className="flex items-center gap-2 lg:hidden">
            {sos && (
              <Link
                to={sos.to}
                aria-label="Go to SOS"
                className="flex min-h-11 items-center gap-2 rounded-lg bg-critical px-3 font-bold sm:px-4"
              >
                <Siren size={20} aria-hidden className="max-sm:hidden" />
                SOS
              </Link>
            )}
            <button
              type="button"
              aria-expanded={open}
              aria-controls="main-menu"
              onClick={() => setOpen(!open)}
              className="flex min-h-11 items-center gap-2 rounded-lg border border-white/40 px-3 font-semibold"
            >
              {open ? <X size={20} aria-hidden /> : <Menu size={20} aria-hidden />}
              Menu
              {unread > 0 && <Unread count={unread} />}
            </button>
          </div>
        </div>
        <nav
          id="main-menu"
          aria-label="Main"
          className={`${open ? "block" : "hidden"} max-h-[calc(100dvh-4.5rem)] overflow-y-auto px-3 pb-6 lg:block lg:max-h-none lg:overflow-visible`}
        >
          {groups.map((group) => {
            const items = shown.filter((page) => page.group === group);
            const folded = folds && group !== undefined;
            const isOpen = !folded || group === openGroup;
            const GroupIcon = items[0]?.Icon;
            const hasUnread = unread > 0 && items.some(({ to }) => to.endsWith("/notifications"));
            return (
              <div key={group ?? "home"} className={folded ? "mb-0.5" : "mb-3"}>
                {folded ? (
                  <button
                    type="button"
                    aria-expanded={isOpen}
                    onClick={() => setChosen({ group: isOpen ? undefined : group, on: pathname })}
                    className={`${itemClass} lg:min-h-11`}
                  >
                    {GroupIcon && <GroupIcon size={20} aria-hidden className="shrink-0" />}
                    {group}
                    {hasUnread && !isOpen && <Unread count={unread} />}
                    <ChevronDown
                      size={18}
                      aria-hidden
                      className={`shrink-0 text-white/70 transition-transform ${hasUnread && !isOpen ? "" : "ml-auto"} ${isOpen ? "rotate-180" : ""}`}
                    />
                  </button>
                ) : (
                  group && <p className="px-3 pb-1 text-sm text-white/70">{group}</p>
                )}
                <ul
                  hidden={!isOpen}
                  className={`gap-0.5 ${isOpen ? "grid" : ""} ${folded ? "mb-2 ml-5 border-l border-theatre-line pl-2" : ""}`}
                >
                  {items.map(({ to, label, Icon }) => (
                    <li key={to}>
                      <NavLink
                        to={to}
                        end={to === home}
                        onClick={() => setOpen(false)}
                        className={itemClass}
                      >
                        {!folded && <Icon size={20} aria-hidden className="shrink-0" />}
                        {label}
                        {to.endsWith("/notifications") && unread > 0 && <Unread count={unread} />}
                      </NavLink>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
          <button
            type="button"
            disabled={logout.isPending}
            onClick={() => logout.mutate()}
            className={itemClass}
          >
            <LogOut size={20} aria-hidden className="shrink-0" />
            Log out
          </button>
        </nav>
        {sos && (
          <div className="sticky bottom-0 mt-auto bg-theatre px-3 py-4 max-lg:hidden">
            <Link
              to={sos.to}
              className="flex min-h-12 items-center justify-center gap-2 rounded-lg bg-critical font-bold hover:opacity-90"
            >
              <Siren size={20} aria-hidden />
              Emergency SOS
            </Link>
          </div>
        )}
      </header>
      <div className="flex min-h-dvh min-w-0 flex-col">
        <main id="main" className="w-full max-w-6xl flex-1 px-4 py-6 sm:px-8 sm:py-10">
          <ErrorMessage error={logout.error} />
          {me.data?.is_sample && (
            <p className="mb-6 note font-medium">
              Sample data: this account does not belong to a real person.
            </p>
          )}
          {me.data && !me.data.is_sample && !me.data.email_verified && (
            <p className="mb-6 note">
              Your email address is not confirmed yet.{" "}
              <Link to={`${home}/settings`} className={linkClass}>
                Confirm it with a code in Settings
              </Link>
            </p>
          )}
          <Outlet />
        </main>
        <Footer />
      </div>
    </div>
  );
}
