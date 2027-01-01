import {
  BadgeCheck,
  Bell,
  Building2,
  CalendarDays,
  CalendarHeart,
  ChartLine,
  CircleUserRound,
  ClipboardList,
  Contact,
  FileText,
  Footprints,
  GlassWater,
  HeartPulse,
  History,
  Hospital,
  House,
  Lightbulb,
  MessageCircleQuestion,
  Moon,
  Pill,
  Settings,
  Siren,
  Stethoscope,
  TriangleAlert,
  UserRoundCheck,
  Utensils,
  Watch,
  type LucideIcon,
} from "lucide-react";
import type { ComponentType } from "react";
import { Link, Navigate, type RouteObject } from "react-router";

import { RequireRole } from "../features/auth/session";
// Not fetched on demand like the others: in an emergency the page must already be here.
import { HelperPage, SosPage } from "../features/safety/SosPage";
import { linkClass } from "../components/styles";
import { Skeleton } from "../components/ui";
import { AreaLayout, PublicLayout } from "./Layouts";

type Load = () => Promise<{ Component: ComponentType }>;
type Page = [path: string, label: string, load: Load, Icon: LucideIcon, group?: string];

/** A page's code is fetched when it is first opened. */
const page =
  <Name extends string>(load: () => Promise<Record<Name, ComponentType>>, name: Name): Load =>
  async () => ({ Component: (await load())[name] });
const registerAs = (kind: "doctor" | "hospital") => async () => {
  const { RegisterPage } = await import("../features/auth/AuthPages");
  return { element: <RegisterPage kind={kind} /> };
};

const Opening = () => <Skeleton lines={5} className="mx-auto max-w-3xl p-8" />;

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

const notifications: Page = [
  "notifications",
  "Notifications",
  page(() => import("../features/notices/NotificationsPage"), "NotificationsPage"),
  Bell,
  "Account",
];
const settings: Page = [
  "settings",
  "Settings",
  page(() => import("../features/auth/SettingsPage"), "SettingsPage"),
  Settings,
  "Account",
];

/** One kind of account: its pages in the menu, plus pages reached from them. */
function area(path: string, role: string, menu: Page[], inner: RouteObject[] = []): RouteObject {
  return {
    path,
    element: (
      <AreaLayout
        pages={menu.map(([p, label, , Icon, group]) => ({
          to: `${path}/${p}`.replace(/\/$/, ""),
          label,
          Icon,
          group,
        }))}
      />
    ),
    errorElement,
    HydrateFallback: Opening,
    children: [
      {
        element: <RequireRole role={role} />,
        children: [
          ...menu.map(([p, , lazy]) => (p ? { path: p, lazy } : { index: true, lazy })),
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
      [
        "",
        "Overview",
        page(() => import("../features/patient/OverviewPage"), "OverviewPage"),
        House,
      ],
      [
        "live",
        "Live Health Monitor",
        page(() => import("../features/live/LivePage"), "LivePage"),
        HeartPulse,
        "Monitoring",
      ],
      [
        "devices",
        "Connected Devices",
        page(() => import("../features/devices/DevicesPage"), "DevicesPage"),
        Watch,
        "Monitoring",
      ],
      [
        "health",
        "Health Analytics",
        page(() => import("../features/health/HealthPage"), "HealthPage"),
        ChartLine,
        "Monitoring",
      ],
      [
        "insights",
        "PulseIQ Intelligence",
        page(() => import("../features/insights/InsightsPage"), "InsightsPage"),
        Lightbulb,
        "Monitoring",
      ],
      [
        "alerts",
        "Health Alerts",
        page(() => import("../features/safety/AlertsPage"), "AlertsPage"),
        TriangleAlert,
        "Monitoring",
      ],
      [
        "profile",
        "Health Profile",
        page(() => import("../features/patient/ProfilePage"), "ProfilePage"),
        ClipboardList,
        "My record",
      ],
      [
        "records",
        "Medical Records",
        page(() => import("../features/patient/RecordsPage"), "RecordsPage"),
        FileText,
        "My record",
      ],
      [
        "medications",
        "Medications",
        page(() => import("../features/patient/ListPages"), "MedicationsPage"),
        Pill,
        "My record",
      ],
      [
        "timeline",
        "Health Timeline",
        page(() => import("../features/insights/TimelinePage"), "TimelinePage"),
        History,
        "My record",
      ],
      [
        "food",
        "Food and Nutrition",
        page(() => import("../features/health/LogPages"), "FoodPage"),
        Utensils,
        "Daily life",
      ],
      [
        "exercise",
        "Exercise and Activity",
        page(() => import("../features/health/LogPages"), "ExercisePage"),
        Footprints,
        "Daily life",
      ],
      [
        "sleep",
        "Sleep Tracker",
        page(() => import("../features/health/LogPages"), "SleepPage"),
        Moon,
        "Daily life",
      ],
      [
        "water",
        "Water Intake",
        page(() => import("../features/health/LogPages"), "WaterPage"),
        GlassWater,
        "Daily life",
      ],
      [
        "cycle",
        "Women's Health",
        page(() => import("../features/personal/CyclePage"), "CyclePage"),
        CalendarHeart,
        "Daily life",
      ],
      [
        "doctors",
        "Find Doctors",
        page(() => import("../features/care/FindDoctorsPage"), "FindDoctorsPage"),
        Stethoscope,
        "Care",
      ],
      [
        "hospitals",
        "Find Hospitals",
        page(() => import("../features/care/FindHospitalsPage"), "FindHospitalsPage"),
        Hospital,
        "Care",
      ],
      [
        "appointments",
        "Appointments",
        page(() => import("../features/care/AppointmentsPage"), "AppointmentsPage"),
        CalendarDays,
        "Care",
      ],
      [
        "assistant",
        "AI Health Assistant",
        page(() => import("../features/personal/AssistantPage"), "AssistantPage"),
        MessageCircleQuestion,
        "Help",
      ],
      ["sos", "Emergency SOS", () => Promise.resolve({ Component: SosPage }), Siren, "Help"],
      [
        "contacts",
        "Emergency Contacts",
        page(() => import("../features/patient/ListPages"), "ContactsPage"),
        Contact,
        "Help",
      ],
      notifications,
      [
        "sharing",
        "Privacy and Sharing",
        page(() => import("../features/care/SharingPage"), "SharingPage"),
        UserRoundCheck,
        "Account",
      ],
      settings,
    ],
    [
      {
        path: "health/:group",
        lazy: page(() => import("../features/health/MetricPage"), "MetricPage"),
      },
      {
        path: "doctors/:doctorId",
        lazy: page(() => import("../features/care/BookPage"), "BookPage"),
      },
      {
        path: "hospitals/:hospitalId",
        lazy: page(() => import("../features/care/HospitalDetailPage"), "HospitalDetailPage"),
      },
      // One page until food, exercise, sleep and water got their own.
      { path: "lifestyle", element: <Navigate to="/app/food" replace /> },
    ],
  ),
  area(
    "/doctor",
    "doctor",
    [
      [
        "",
        "Appointments",
        page(() => import("../features/doctor/DoctorHome"), "DoctorHome"),
        CalendarDays,
      ],
      [
        "profile",
        "Profile",
        page(() => import("../features/doctor/DoctorProfilePage"), "DoctorProfilePage"),
        CircleUserRound,
      ],
      notifications,
      settings,
    ],
    [
      {
        path: "patients/:patientId",
        lazy: page(() => import("../features/doctor/PatientViewPage"), "PatientViewPage"),
      },
    ],
  ),
  area("/hospital", "hospital_admin", [
    [
      "",
      "Hospital",
      page(() => import("../features/hospital/HospitalPage"), "HospitalPage"),
      Building2,
    ],
    notifications,
    settings,
  ]),
  area("/admin", "platform_admin", [
    ["", "Reviews", page(() => import("../features/admin/AdminPage"), "AdminPage"), BadgeCheck],
    notifications,
    settings,
  ]),
  {
    element: <PublicLayout />,
    errorElement,
    HydrateFallback: Opening,
    children: [
      { index: true, lazy: page(() => import("../features/home/HomePage"), "HomePage") },
      { path: "login", lazy: page(() => import("../features/auth/AuthPages"), "LoginPage") },
      { path: "sos/:token", element: <HelperPage /> },
      { path: "register", lazy: page(() => import("../features/auth/AuthPages"), "RegisterPage") },
      { path: "register/doctor", lazy: registerAs("doctor") },
      { path: "register/hospital", lazy: registerAs("hospital") },
      {
        path: "forgot-password",
        lazy: page(() => import("../features/auth/CodePages"), "ForgotPasswordPage"),
      },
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
      { path: "privacy", lazy: page(() => import("../features/auth/PrivacyPage"), "PrivacyPage") },
      { path: "status", lazy: page(() => import("../features/status/StatusPage"), "StatusPage") },
      {
        path: "*",
        element: <MessagePage title="Page not found" text="Check the address and try again." />,
      },
    ],
  },
];
