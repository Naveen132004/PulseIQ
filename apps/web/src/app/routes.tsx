import { Link, type RouteObject } from "react-router";

import { LoginPage, RegisterPage } from "../features/auth/AuthPages";
import { PrivacyPage } from "../features/auth/PrivacyPage";
import { RequirePatient } from "../features/auth/session";
import { SettingsPage } from "../features/auth/SettingsPage";
import { HomePage } from "../features/home/HomePage";
import { OverviewPage } from "../features/patient/OverviewPage";
import { ProfilePage } from "../features/patient/ProfilePage";
import { RecordsPage } from "../features/patient/RecordsPage";
import { StatusPage } from "../features/status/StatusPage";
import { PatientLayout, PublicLayout } from "./Layouts";

function MessagePage({ title, text }: { title: string; text: string }) {
  return (
    <>
      <h1 className="text-2xl font-semibold">{title}</h1>
      <p className="mt-2 text-muted">{text}</p>
      <Link to="/" className="mt-4 inline-block text-teal underline">
        Go to the home page
      </Link>
    </>
  );
}

const errorElement = (
  <main className="p-8">
    <MessagePage title="Something went wrong" text="Reload the page to try again." />
  </main>
);

export const routes: RouteObject[] = [
  {
    path: "/app",
    element: <PatientLayout />,
    errorElement,
    children: [
      {
        element: <RequirePatient />,
        children: [
          { index: true, element: <OverviewPage /> },
          { path: "profile", element: <ProfilePage /> },
          { path: "records", element: <RecordsPage /> },
          { path: "settings", element: <SettingsPage /> },
        ],
      },
    ],
  },
  {
    element: <PublicLayout />,
    errorElement,
    children: [
      { index: true, element: <HomePage /> },
      { path: "login", element: <LoginPage /> },
      { path: "register", element: <RegisterPage /> },
      { path: "privacy", element: <PrivacyPage /> },
      { path: "status", element: <StatusPage /> },
      {
        path: "*",
        element: <MessagePage title="Page not found" text="Check the address and try again." />,
      },
    ],
  },
];
