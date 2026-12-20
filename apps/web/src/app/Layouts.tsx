import { useMutation } from "@tanstack/react-query";
import type { ReactNode } from "react";
import { Link, NavLink, Outlet } from "react-router";

import { ErrorMessage } from "../components/ui";
import { useMe, useSessionActions } from "../features/auth/session";

const navClass = "rounded px-2 py-1 text-muted hover:text-navy aria-[current=page]:text-teal";

function Shell({ home, nav, children }: { home: string; nav: ReactNode; children: ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:p-3">
        Skip to content
      </a>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-5 py-4">
          <Link to={home} className="flex items-center gap-2.5 text-lg font-semibold">
            <img src="/favicon.svg" alt="" className="size-7" />
            PulseIQ
          </Link>
          <nav aria-label="Main" className="-mx-2 flex flex-wrap items-center gap-1">
            {nav}
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 py-10">
        {children}
      </main>
      <footer className="border-t border-line px-5 py-5 text-center text-sm text-muted">
        PulseIQ is a student project for health awareness. It does not diagnose or treat. In an
        emergency in India, call{" "}
        <a href="tel:112" className="font-semibold text-navy underline">
          112
        </a>
        .
      </footer>
    </div>
  );
}

export function PublicLayout() {
  return (
    <Shell
      home="/"
      nav={
        <>
          <NavLink to="/status" className={navClass}>
            System status
          </NavLink>
          <NavLink to="/login" className={navClass}>
            Log in
          </NavLink>
        </>
      }
    >
      <Outlet />
    </Shell>
  );
}

type Pages = readonly (readonly [to: string, label: string])[];

/** The signed-in frame for one kind of account. The first page is its home. */
export function AreaLayout({ pages }: { pages: Pages }) {
  const me = useMe();
  const { end } = useSessionActions();
  const logout = useMutation({ mutationFn: () => end() });
  const home = pages[0]?.[0] ?? "/";
  return (
    <Shell
      home={home}
      nav={
        <>
          {pages.map(([to, label]) => (
            <NavLink key={to} to={to} end={to === home} className={navClass}>
              {label}
            </NavLink>
          ))}
          <button
            type="button"
            disabled={logout.isPending}
            onClick={() => logout.mutate()}
            className="rounded px-2 py-1 text-muted hover:text-navy"
          >
            Log out
          </button>
        </>
      }
    >
      <ErrorMessage error={logout.error} />
      {me.data?.is_sample && (
        <p className="mb-6 rounded-md bg-cyan-soft px-4 py-3 font-medium">
          Sample data: this account does not belong to a real person.
        </p>
      )}
      <Outlet />
    </Shell>
  );
}
