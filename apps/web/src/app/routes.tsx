import {
  BadgeCheck,
  Bell,
  Building2,
  CalendarDays,
  CalendarHeart,
  CircleUserRound,
  ClipboardList,
  FileText,
  GlassWater,
  HeartPulse,
  House,
  MessageCircleQuestion,
  Settings,
  Siren,
  Stethoscope,
  TriangleAlert,
  UserRoundCheck,
  type LucideIcon,
} from "lucide-react";
import { Link, Navigate, type RouteObject } from "react-router";

import { AdminPage } from "../features/admin/AdminPage";
import { LoginPage, RegisterPage } from "../features/auth/AuthPages";
import { ForgotPasswordPage } from "../features/auth/CodePages";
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
import { NotificationsPage } from "../features/notices/NotificationsPage";
import { OverviewPage } from "../features/patient/OverviewPage";
import { ProfilePage } from "../features/patient/ProfilePage";
import { RecordsPage } from "../features/patient/RecordsPage";
import { StatusPage } from "../features/status/StatusPage";
import { linkClass } from "../components/styles";
import { AreaLayout, PublicLayout } from "./Layouts";

type Page = [
  path: string,
  label: string,
  element: RouteObject["element"],
  Icon: LucideIcon,
  group?: string,
];

function MessagePage({ title, text }: { title: string; text: string }) {
  return (
    <>
      <h1 className="page-title">{title}</h1>
      <p className="mt-2 text-muted">{text}</p>
      <Link to="/" className={`mt-4 inline-block ${linkClass}`}>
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
function area(path: string, role: string, menu: Page[], inner: RouteObject[] = []): RouteObject {
  const everyone: Page[] = [
    ["notifications", "Notifications", <NotificationsPage />, Bell, "Account"],
    ["settings", "Settings", <SettingsPage />, Settings, "Account"],
  ];
  const settings = [...menu, ...everyone];
  return {
    path,
    element: (
      <AreaLayout
        pages={settings.map(([p, label, , Icon, group]) => ({
          to: `${path}/${p}`.replace(/\/$/, ""),
          label,
          Icon,
          group,
        }))}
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
      ["", "Overview", <OverviewPage />, House],
      ["health", "Health data", <HealthPage />, HeartPulse, "My health"],
      ["alerts", "Alerts", <AlertsPage />, TriangleAlert, "My health"],
      ["lifestyle", "Lifestyle", <LifestylePage />, GlassWater, "My health"],
      ["cycle", "Cycle log", <CyclePage />, CalendarHeart, "My health"],
      ["profile", "Health profile", <ProfilePage />, ClipboardList, "My health"],
      ["records", "Records", <RecordsPage />, FileText, "My health"],
      ["doctors", "Doctors", <FindDoctorsPage />, Stethoscope, "Care"],
      ["appointments", "Appointments", <AppointmentsPage />, CalendarDays, "Care"],
      ["sharing", "Sharing", <SharingPage />, UserRoundCheck, "Care"],
      ["assistant", "Assistant", <AssistantPage />, MessageCircleQuestion, "Help"],
      ["sos", "SOS", <SosPage />, Siren, "Help"],
    ],
    [{ path: "doctors/:doctorId", element: <BookPage /> }],
  ),
  area(
    "/doctor",
    "doctor",
    [
      ["", "Appointments", <DoctorHome />, CalendarDays],
      ["profile", "Profile", <DoctorProfilePage />, CircleUserRound],
    ],
    [{ path: "patients/:patientId", element: <PatientViewPage /> }],
  ),
  area("/hospital", "hospital_admin", [["", "Hospital", <HospitalPage />, Building2]]),
  area("/admin", "platform_admin", [["", "Reviews", <AdminPage />, BadgeCheck]]),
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
      { path: "forgot-password", element: <ForgotPasswordPage /> },
      // Where emailed links led before codes replaced them.
      { path: "reset-password", element: <Navigate to="/forgot-password" replace /> },
      {
        path: "account-deleted",
        element: (
          <MessagePage
            title="Your account was deleted"
            text="What it held was deleted from PulseIQ. Thank you for trying it."
          />
        ),
      },
      { path: "privacy", element: <PrivacyPage /> },
      { path: "status", element: <StatusPage /> },
      {
        path: "*",
        element: <MessagePage title="Page not found" text="Check the address and try again." />,
      },
    ],
  },
];
