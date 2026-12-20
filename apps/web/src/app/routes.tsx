import { Link, type RouteObject } from "react-router";

import { HomePage } from "../features/home/HomePage";
import { StatusPage } from "../features/status/StatusPage";
import { PublicLayout } from "./PublicLayout";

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

export const routes: RouteObject[] = [
  {
    element: <PublicLayout />,
    errorElement: (
      <main className="p-8">
        <MessagePage title="Something went wrong" text="Reload the page to try again." />
      </main>
    ),
    children: [
      { index: true, element: <HomePage /> },
      { path: "status", element: <StatusPage /> },
      {
        path: "*",
        element: <MessagePage title="Page not found" text="Check the address and try again." />,
      },
    ],
  },
];
