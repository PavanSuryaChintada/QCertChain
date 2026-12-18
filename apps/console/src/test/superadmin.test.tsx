import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { KeyGate } from "../layout/KeyGate";
import { getKey, setKey } from "../lib/auth";
import { json } from "./fixtures";

const ORGS = [
  { slug: "org1", name: "Bank One SOC", category: "banking", active: true, created_at: null, live_keys: 3, campaigns: 1, chain: "registered" },
  { slug: "telco-watch", name: "Telco Watch", category: "telecom", active: true, created_at: "2026-10-09T12:00:00Z", live_keys: 2, campaigns: 0, chain: "pending" },
];

function mockApi() {
  return vi.spyOn(globalThis, "fetch").mockImplementation(async (u, init) => {
    const url = String(u);
    const method = (init as RequestInit | undefined)?.method ?? "GET";
    if (url.endsWith("/superadmin/orgs") && method === "POST")
      return json({ slug: "shopsafe-soc", name: "ShopSafe SOC", category: "ecommerce", org_key: "qcc_org_new", demo_key: "qcc_demo_new" }, 201);
    if (url.endsWith("/superadmin/orgs")) return json(ORGS);
    if (url.endsWith("/superadmin/orgs/telco-watch/keys")) return json({ org_key: "qcc_org_telco", demo_key: "qcc_demo_telco" });
    if (url.endsWith("/auth/logout")) return new Response(null, { status: 204 });
    if (url.endsWith("/audit")) return json([
      { id: 1, at: "2026-12-19T10:00:00Z", actor: "org", action: "confirm_domain", target: "42", context: null, org_name: "Bank One SOC", org_slug: "org1" },
    ]);
    return json({}, 404);
  });
}

function gate() {
  return render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter><KeyGate><p>console body</p></KeyGate></MemoryRouter>
    </QueryClientProvider>,
  );
}

beforeEach(() => setKey("qcc_superadmin_session"));
afterEach(() => { setKey(null); vi.restoreAllMocks(); });

it("a super admin session opens the platform panel, not an organisation's console", async () => {
  mockApi();
  gate();
  expect(await screen.findByText("Telco Watch")).toBeInTheDocument();
  expect(screen.getByRole("heading", { name: "Organisations", level: 1 })).toBeInTheDocument();
  expect(screen.queryByText("console body")).toBeNull();
  expect(screen.getByText("Telecom")).toBeInTheDocument();
  // the audit log (R4) is on the panel, and the analyst action it records is shown
  expect(screen.getByRole("heading", { name: "Audit log" })).toBeInTheDocument();
  expect(await screen.findByText("Confirmed a domain")).toBeInTheDocument();
});

it("creating an organisation by category shows its two keys", async () => {
  const f = mockApi();
  gate();
  await screen.findByText("Telco Watch");
  fireEvent.change(screen.getByLabelText("Organisation name"), { target: { value: "ShopSafe SOC" } });
  fireEvent.click(screen.getByRole("button", { name: /^Category/ }));
  fireEvent.click(await screen.findByRole("option", { name: "E-commerce" }));
  fireEvent.click(screen.getByRole("button", { name: "Create organisation" }));
  expect(await screen.findByText("qcc_org_new")).toBeInTheDocument();
  expect(screen.getByText("qcc_demo_new")).toBeInTheDocument();
  const post = f.mock.calls.find(([u, i]) => String(u).endsWith("/superadmin/orgs") && (i as RequestInit)?.method === "POST")!;
  expect(JSON.parse(String((post[1] as RequestInit).body))).toEqual({ name: "ShopSafe SOC", category: "ecommerce" });
});

it("Open console as this organisation switches to its organisation key", async () => {
  mockApi();
  gate();
  fireEvent.click(await screen.findByRole("button", { name: "Open console as Telco Watch" }));
  await waitFor(() => expect(getKey()).toBe("qcc_org_telco"));
});

it("Sign out ends the session on the server too", async () => {
  const f = mockApi();
  gate();
  await screen.findByText("Telco Watch");
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await waitFor(() => expect(getKey()).toBeNull());
  expect(f.mock.calls.some(([u, i]) => String(u).endsWith("/auth/logout") && (i as RequestInit)?.method === "POST")).toBe(true);
});

it("an organisation still being set up says so, with its chain status", async () => {
  mockApi();
  gate();
  expect(await screen.findByText(/Setting up: seeding its demo campaign/)).toBeInTheDocument();
  expect(screen.getByText(/chain pending/)).toBeInTheDocument();
  expect(screen.getByText(/1 campaign/)).toBeInTheDocument(); // Bank One
});

it("category Other needs a brand for its demo campaign to imitate", async () => {
  const f = mockApi();
  gate();
  await screen.findByText("Telco Watch");
  fireEvent.change(screen.getByLabelText("Organisation name"), { target: { value: "Misc SOC" } });
  fireEvent.click(screen.getByRole("button", { name: /^Category/ }));
  fireEvent.click(await screen.findByRole("option", { name: "Other" }));
  expect(screen.getByRole("button", { name: "Create organisation" })).toBeDisabled();
  fireEvent.change(screen.getByLabelText("Brand to imitate"), { target: { value: "Swiggy" } });
  fireEvent.click(screen.getByRole("button", { name: "Create organisation" }));
  await waitFor(() => expect(f.mock.calls.some(([u, i]) => String(u).endsWith("/superadmin/orgs") && (i as RequestInit)?.method === "POST")).toBe(true));
  const post = f.mock.calls.find(([u, i]) => String(u).endsWith("/superadmin/orgs") && (i as RequestInit)?.method === "POST")!;
  expect(JSON.parse(String((post[1] as RequestInit).body))).toEqual({ name: "Misc SOC", category: "other", demo_brand: "Swiggy" });
});
