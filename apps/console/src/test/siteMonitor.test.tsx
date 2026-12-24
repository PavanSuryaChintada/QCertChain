import { fireEvent, screen, waitFor } from "@testing-library/react";
import { SiteMonitorPage } from "../views/SiteMonitor";
import { json, renderWith } from "./fixtures";

const status = (key_kind: string) => ({
  org: { slug: "acme", name: "Acme" }, key_kind,
  stream: { mode: "live", connection: "connected", certs_per_sec: 0, names_per_sec: 0, candidates_per_min: 0, queue_depth: {}, replay_file: null, last_heartbeat: null },
  metrics: {}, ledger: { available: true, queue_depth: 0 }, components: {},
});
const ALERT = {
  id: 7, brand: "ICICI Bank", url: "https://www.icicibank.com/login", kind: "form_action_foreign",
  detail: { form_posts_to: "https://collect.evil.example", has_password: true, first_observation: false },
  status: "needs_review", created_at: "2026-12-24T10:00:00Z",
};

function stub(keyKind: string, items: unknown[] = [ALERT]) {
  const calls: { url: string; method: string; body: string | null }[] = [];
  vi.spyOn(globalThis, "fetch").mockImplementation(async (u, init) => {
    const url = String(u);
    calls.push({ url, method: init?.method ?? "GET", body: (init?.body as string) ?? null });
    if (url.includes("/status")) return json(status(keyKind));
    if (url.includes("/monitor/alerts/counts")) return json({ needs_review: items.length, dismissed: 0, escalated: 0 });
    if (url.includes("/review")) return json({ ...ALERT, status: "escalated" });
    if (url.includes("/monitor/alerts")) return json({ items, limit: 100, next_cursor: null });
    return json({}, 404);
  });
  return calls;
}
afterEach(() => vi.restoreAllMocks());

it("lists alerts by page, says what changed, and escalates without sending anything", async () => {
  const calls = stub("org");
  renderWith(<SiteMonitorPage />);
  expect(await screen.findByText("https://www.icicibank.com/login")).toBeInTheDocument();
  expect(screen.getByText("Form posts to another site")).toBeInTheDocument();
  expect(screen.getByText(/posts to https:\/\/collect\.evil\.example, asks for a password/)).toBeInTheDocument();
  const esc = await screen.findByRole("button", { name: "Escalate" });
  await waitFor(() => expect(esc).not.toBeDisabled());
  fireEvent.click(esc);
  await waitFor(() => expect(calls.some((c) => c.method === "POST" && c.url.includes("/monitor/alerts/7/review"))).toBe(true));
  expect(calls.find((c) => c.method === "POST")!.body).toBe(JSON.stringify({ status: "escalated" }));
});

it("the read-only demo key sees alerts but cannot review them", async () => {
  stub("demo");
  renderWith(<SiteMonitorPage />);
  expect(await screen.findByText("https://www.icicibank.com/login")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByRole("button", { name: "Escalate" })).toBeDisabled());
  expect(screen.getByRole("button", { name: "Dismiss" })).toBeDisabled();
});

it("says so when there is nothing to review", async () => {
  stub("org", []);
  renderWith(<SiteMonitorPage />);
  expect(await screen.findByText(/Nothing to review/)).toBeInTheDocument();
});
