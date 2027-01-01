import { fireEvent, screen, waitFor, within } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { loggedIn, open, problem, serve, tidy, user } from "./testing";

afterEach(tidy);

const doctor = {
  id: "d1",
  full_name: "Dr Sample Rao",
  specialization: "Cardiology",
  qualifications: "MBBS",
  years_experience: 12,
  bio: null,
  hospital_id: "h1",
  hospital_name: "Sample Hospital",
  department_name: "Cardiology",
  city: "Chennai",
  consultation_fee: 500,
  next_free: "2027-01-05T04:00:00Z",
  is_sample: true,
};
const hospital = {
  id: "h1",
  name: "Sample Hospital",
  address: "1 Example Road",
  city: "Chennai",
  phone: "+91 44 5550 1000",
  website: null,
  latitude: 13.08,
  longitude: 80.27,
  departments: ["Cardiology"],
  doctors: 1,
  distance_km: null as number | null,
  is_sample: true,
};
const place = {
  ref: "node/1",
  kind: "hospital",
  name: "Map Hospital",
  address: null,
  phone: null,
  website: null,
  booking_url: "https://map-hospital.example/book",
  opening_hours: null,
  emergency: false,
  specializations: [],
  latitude: 13.1,
  longitude: 80.3,
  distance_km: 3.4,
  hospital_id: null as string | null,
  doctor_id: null,
};
const summary = {
  doctors: 1,
  hospitals: 1,
  cities: ["Chennai"],
  outside_search: true,
  town_search: true,
};
const directory = {
  ...loggedIn,
  "GET /directory/summary": () => Response.json(summary),
  "GET /directory/specializations": () => Response.json(["Cardiology"]),
  "GET /directory/hospitals": () => Response.json([hospital]),
  "GET /directory/doctors": () => Response.json([doctor]),
};

test("an empty directory says that nobody has registered, not that nothing matched", async () => {
  serve({
    ...directory,
    "GET /directory/summary": () => Response.json({ ...summary, doctors: 0, cities: [] }),
    "GET /directory/doctors": () => Response.json([]),
  });
  open("/app/doctors");
  expect(await screen.findByText("No doctors are registered on PulseIQ yet.")).toBeVisible();
});

test("a sample doctor is labelled, and a search from a link fills the form", async () => {
  const asked: string[] = [];
  vi.stubGlobal("fetch", (request: Request) => {
    const url = new URL(request.url);
    const path = url.pathname.replace("/api/v1", "");
    if (path === "/directory/doctors") asked.push(url.search);
    const key = `${request.method} ${path}` as keyof typeof directory;
    return Promise.resolve(directory[key]?.() ?? Response.json({}, { status: 404 }));
  });
  open("/app/doctors?q=heart");
  const card = (await screen.findByText("Dr Sample Rao")).closest("li") as HTMLElement;
  expect(card).toHaveTextContent("Sample, not a real doctor");
  expect(card).toHaveTextContent("₹500");
  expect(card).toHaveTextContent("Next free");
  expect(screen.getByLabelText(/Name, specialization/)).toHaveValue("heart");
  await screen.findByRole("option", { name: "Sample Hospital" });
  fireEvent.change(screen.getByLabelText("City"), { target: { value: "Chennai" } });
  await waitFor(() => expect(asked).toContain("?q=heart&city=Chennai"));
  // Typing asks once, after a pause, not at every letter.
  const before = asked.length;
  for (const q of ["r", "ra", "rao"]) {
    fireEvent.change(screen.getByLabelText(/Name, specialization/), { target: { value: q } });
  }
  await waitFor(() => expect(asked).toContain("?q=rao&city=Chennai"));
  expect(asked).toHaveLength(before + 1);
});

test("booking opens on the first free day and shows why a time was refused", async () => {
  serve({
    ...directory,
    "GET /directory/doctors/d1": () => Response.json(doctor),
    "GET /directory/doctors/d1/slots": () => Response.json([doctor.next_free]),
    "POST /patient/appointments": () =>
      problem(409, "You already have an appointment at this time."),
  });
  open("/app/doctors/d1");
  expect(await screen.findByLabelText("Date")).toHaveValue("2027-01-05");
  fireEvent.click(await screen.findByRole("radio"));
  fireEvent.click(screen.getByRole("button", { name: "Request appointment" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("already have an appointment");
});

const stubLocation = (
  getCurrentPosition: (yes: PositionCallback, no: PositionErrorCallback) => void,
) => vi.stubGlobal("navigator", { ...navigator, geolocation: { getCurrentPosition } });

test("hospitals outside PulseIQ are asked for separately and can't be booked", async () => {
  stubLocation((yes) =>
    yes({ coords: { latitude: 13.08, longitude: 80.27 } } as GeolocationPosition),
  );
  const calls = serve({
    ...directory,
    "POST /directory/hospitals/nearby": () => Response.json([{ ...hospital, distance_km: 1.2 }]),
    "POST /directory/outside": () =>
      Response.json({
        places: [place, { ...place, ref: "node/2", name: "Claimed Hospital", hospital_id: "h1" }],
        credit: "Map data from OpenStreetMap",
      }),
  });
  open("/app/hospitals");
  fireEvent.click(await screen.findByRole("button", { name: "Near me" }));
  expect(await screen.findByText(/1.2 km away/)).toBeVisible();
  expect(calls).not.toContain("POST /directory/outside");
  fireEvent.click(screen.getByRole("button", { name: "Look on the public map" }));
  const outside = (await screen.findByText("Map Hospital")).closest("section") as HTMLElement;
  expect(outside).toHaveTextContent("PulseIQ has not checked these places");
  const entry = screen.getByText("Map Hospital").closest("li") as HTMLElement;
  expect(entry).toHaveTextContent("Not on PulseIQ");
  expect(within(entry).getByRole("link", { name: "Their booking page" })).toHaveAttribute(
    "href",
    place.booking_url,
  );
  const claimed = screen.getByText("Claimed Hospital").closest("li") as HTMLElement;
  expect(within(claimed).getByRole("link", { name: "Open on PulseIQ" })).toHaveAttribute(
    "href",
    "/app/hospitals/h1",
  );
  expect(outside).toHaveTextContent("Map data from OpenStreetMap");
  expect(within(outside).queryByText(/Details and doctors/)).toBeNull();
  expect(within(outside).queryByText("Sample Hospital")).toBeNull();
});

test("a refused location leaves the search by city", async () => {
  stubLocation((_, no) => no({ code: 1, PERMISSION_DENIED: 1 } as GeolocationPositionError));
  serve(directory);
  open("/app/hospitals");
  fireEvent.click(await screen.findByRole("button", { name: "Near me" }));
  expect(await screen.findByRole("alert")).toHaveTextContent("or search by city");
  expect(screen.getByText("Sample Hospital")).toBeVisible();
});

test("a town can be searched instead of sharing the location", async () => {
  const calls = serve({
    ...directory,
    "POST /directory/towns": () =>
      Response.json([
        { name: "Salem, Tamil Nadu", latitude: 11.65, longitude: 78.16 },
        { name: "Salem, Kerala", latitude: 10, longitude: 76 },
      ]),
    "POST /directory/hospitals/nearby": () => Response.json([]),
  });
  open("/app/hospitals");
  const town = await screen.findByLabelText("Or a town or area in India");
  fireEvent.change(town, { target: { value: "Salem" } });
  fireEvent.submit(town);
  fireEvent.click(await screen.findByRole("button", { name: "Salem, Tamil Nadu" }));
  expect(
    await screen.findByText("Within 10 km of Salem, Tamil Nadu, nearest first."),
  ).toBeVisible();
  expect(calls).toContain("POST /directory/hospitals/nearby");
});

test("a claim is reviewed, and one from an unreviewed account says so", async () => {
  const claim = {
    id: "c1",
    place_ref: "node/1",
    place_name: "Map Hospital",
    place_address: null,
    status: "pending",
    created_at: "2027-01-01T10:00:00Z",
    proof: "Call the number on our website",
    account_name: "New Hospital",
    account_kind: "hospital",
    account_ready: false,
  };
  const calls = serve({
    ...loggedIn,
    "GET /me": () => Response.json({ ...user, role: "platform_admin" }),
    "GET /admin/hospitals": () => Response.json([]),
    "GET /admin/doctors": () => Response.json([]),
    "GET /admin/claims": () => Response.json([claim]),
    "POST /admin/claims/c1/decision": () => new Response(null, { status: 204 }),
  });
  open("/admin");
  expect(await screen.findByText(/Review the account itself first/)).toBeVisible();
  fireEvent.click(screen.getByRole("button", { name: /^Reject New Hospital/ }));
  await waitFor(() => expect(calls).toContain("POST /admin/claims/c1/decision"));
});
