import { screen, waitFor } from "@testing-library/react";
import { DashboardPage } from "../views/Dashboard";
import { json, renderWith } from "./fixtures";

const STATUS = {
  org: { slug: "acme", name: "Acme" }, key_kind: "org",
  stream: { mode: "live", connection: "connected", certs_per_sec: 310, names_per_sec: 0, candidates_per_min: 0, queue_depth: {}, replay_file: null, last_heartbeat: null },
  metrics: { campaigns_active: 4, domains_confirmed: 42, domains_candidate: 5212, certs_per_sec: 310, plans_today: 0, bundles_today: 0, anchor_queue_depth: 0, candidates_last_hour: 9, confirmations_last_hour: 3 },
  ledger: { available: true, queue_depth: 0 },
  components: { ct: { status: "ok", detail: null }, triage: { status: "ok", detail: null }, confirm: { status: "degraded", detail: "slow" } },
  health: { status: "ok", service: "api", regions: { api: null, api_city: null, database: null, database_city: null, colocated: null }, database_round_trip_ms: null, endpoints: {}, window_s: 60 },
};

const CONFIRMED = {
  items: [{ id: 101, name: "sbi-verify.xyz", etld1: "sbi-verify.xyz", status: "confirmed", triage_score: 0.9, brand_matched: "SBI", confidence: 0.9, campaign_id: "abcd1234", first_seen: "2026-12-20T05:00:00Z", source: "certstream", triage_reasons: null }],
  limit: 8, next_cursor: null,
};

const COUNTS = { all: 5260, candidate: 5212, confirmed: 42, dismissed: 6, unreachable: 0, candidates_last_hour: 9,
                 confirmed_last_hour: 3, site_down: 2, rechecked_today: 40, drill: 0, brands: ["SBI"] };

beforeEach(() => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (u) => {
    const url = String(u);
    if (url.includes("/status")) return json(STATUS);
    if (url.includes("/candidates/counts")) return json(COUNTS);
    if (url.includes("/candidates")) return json(CONFIRMED);
    if (url.includes("/complaints")) return json([]);
    return json({}, 404);
  });
});
afterEach(() => vi.restoreAllMocks());

it("shows the live KPIs, the most recent confirmed domain, and pipeline health", async () => {
  renderWith(<DashboardPage />);
  // KPI tiles: verdict counts within the organisation's own brands, the stream rate from the status poll
  expect(await screen.findByText("5,212")).toBeInTheDocument(); // candidates
  expect(screen.getByText("42")).toBeInTheDocument();           // confirmed
  expect(screen.getByText("310")).toBeInTheDocument();          // certs/sec
  expect(screen.getByText(/Watching SBI/)).toBeInTheDocument();  // scoped to the org's brand
  expect(screen.queryByText("Drill sites")).not.toBeInTheDocument();
  // recent confirmed list, from the candidates request
  await waitFor(() => expect(screen.getAllByRole("link", { name: /sbi-verify\.xyz/ }).map((l) => l.getAttribute("href")))
    .toContain("/?domain=101"));
  // pipeline health reuses the component list
  const health = screen.getByRole("table", { name: "Pipeline health" });
  expect(health).toHaveTextContent("Triage");
});
