import { Link, type RouteObject } from "react-router";

import { AdminPage } from "../features/admin/AdminPage";
import { LoginPage, RegisterPage } from "../features/auth/AuthPages";
import { PrivacyPage } from "../features/auth/PrivacyPage";
import { RequireRole } from "../features/auth/session";
import { SettingsPage } from "../features/auth/SettingsPage";
import { AppointmentsPage } from "../features/care/AppointmentsPage";
import { BookPage } from "../features/care/BookPage";
import { FindDoctorsPage } from "../features/care/FindDoctorsPage";
import { SharingPage } from "../features/care/SharingPage";
import { DoctorHome } from "../features/doctor/DoctorHome";
import { DoctorProfilePage } from "../features/doctor/DoctorProfilePage";
import { PatientViewPage } from "../features/doctor/PatientViewPage";
import { HealthPage } from "../features/health/HealthPage";
import { LifestylePage } from "../features/health/LifestylePage";
import { AssistantPage } from "../features/personal/AssistantPage";
import { CyclePage } from "../features/personal/CyclePage";
import { AlertsPage } from "../features/safety/AlertsPage";
import { HelperPage, SosPage } from "../features/safety/SosPage";
import { HomePage } from "../features/home/HomePage";
import { HospitalPage } from "../features/hospital/HospitalPage";
import { OverviewPage } from "../features/patient/OverviewPage";
import { ProfilePage } from "../features/patient/ProfilePage";
import { RecordsPage } from "../features/patient/RecordsPage";
import { StatusPage } from "../features/status/StatusPage";
import { AreaLayout, PublicLayout } from "./Layouts";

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

/** One kind of account: its pages in the menu, plus pages reached from them. */
function area(
  path: string,
  role: string,
  menu: [path: string, label: string, page: RouteObject["element"]][],
  inner: RouteObject[] = [],
): RouteObject {
  const settings = [...menu, ["settings", "Settings", <SettingsPage />] as (typeof menu)[number]];
  return {
    path,
    element: (
      <AreaLayout
        pages={settings.map(([p, label]) => [`${path}/${p}`.replace(/\/$/, ""), label])}
      />
    ),
    errorElement,
    children: [
      {
        element: <RequireRole role={role} />,
        children: [
          ...settings.map(([p, , element]) =>
            p ? { path: p, element } : { index: true, element },
          ),
          ...inner,
        ],
      },
    ],
  };
}

export const routes: RouteObject[] = [
  area(
    "/app",
    "patient",
    [
      ["", "Overview", <OverviewPage />],
      ["profile", "Health profile", <ProfilePage />],
      ["alerts", "Alerts", <AlertsPage />],
      ["assistant", "Assistant", <AssistantPage />],
      ["health", "Health data", <HealthPage />],
      ["lifestyle", "Lifestyle", <LifestylePage />],
      ["cycle", "Cycle log", <CyclePage />],
      ["records", "Records", <RecordsPage />],
      ["doctors", "Doctors", <FindDoctorsPage />],
      ["appointments", "Appointments", <AppointmentsPage />],
      ["sharing", "Sharing", <SharingPage />],
      ["sos", "SOS", <SosPage />],
    ],
    [{ path: "doctors/:doctorId", element: <BookPage /> }],
  ),
  area(
    "/doctor",
    "doctor",
    [
      ["", "Appointments", <DoctorHome />],
      ["profile", "Profile", <DoctorProfilePage />],
    ],
    [{ path: "patients/:patientId", element: <PatientViewPage /> }],
  ),
  area("/hospital", "hospital_admin", [["", "Hospital", <HospitalPage />]]),
  area("/admin", "platform_admin", [["", "Reviews", <AdminPage />]]),
  {
    element: <PublicLayout />,
    errorElement,
    children: [
      { index: true, element: <HomePage /> },
      { path: "login", element: <LoginPage /> },
      { path: "sos/:token", element: <HelperPage /> },
      { path: "register", element: <RegisterPage /> },
      { path: "register/doctor", element: <RegisterPage kind="doctor" /> },
      { path: "register/hospital", element: <RegisterPage kind="hospital" /> },
      { path: "privacy", element: <PrivacyPage /> },
      { path: "status", element: <StatusPage /> },
      {
        path: "*",
        element: <MessagePage title="Page not found" text="Check the address and try again." />,
      },
    ],
  },
];
