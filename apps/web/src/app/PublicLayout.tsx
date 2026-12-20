import { Link, NavLink, Outlet } from "react-router";

export function PublicLayout() {
  return (
    <div className="flex min-h-dvh flex-col">
      <a href="#main" className="sr-only focus:not-sr-only focus:p-3">
        Skip to content
      </a>
      <header className="border-b border-line bg-surface">
        <div className="mx-auto flex max-w-5xl items-center justify-between px-5 py-4">
          <Link to="/" className="flex items-center gap-2.5 text-lg font-semibold">
            <img src="/favicon.svg" alt="" className="size-7" />
            PulseIQ
          </Link>
          <nav aria-label="Main">
            <NavLink
              to="/status"
              className="rounded px-2 py-1 text-muted hover:text-navy aria-[current=page]:text-teal"
            >
              System status
            </NavLink>
          </nav>
        </div>
      </header>
      <main id="main" className="mx-auto w-full max-w-5xl flex-1 px-5 py-10 sm:py-14">
        <Outlet />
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
