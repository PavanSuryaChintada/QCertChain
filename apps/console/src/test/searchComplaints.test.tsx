import { fireEvent, screen } from "@testing-library/react";
import type { DomainDetail } from "../lib/api";
import { ComplaintsPage } from "../views/Complaints";
import { ProofCard } from "../views/DomainDetail";
import { HeroLookup } from "../views/Landing";
import { DomainCell } from "../views/LiveQueue";
import { json, renderWith } from "./fixtures";

afterEach(() => vi.restoreAllMocks());

const DOMAIN = {
  id: 7, name: "careers.adityauniversty.in", etld1: "adityauniversty.in", status: "candidate", source: "certstream",
  first_seen: "2026-12-24T10:00:00Z", last_seen: "2026-12-24T10:00:00Z",
  triage: { score: 0.8, provenance: "rules", threshold: 0.5, reasons: [] },
  confirmation: { verdict: "candidate", confidence: 0.5, confirmed_at: null, strong_count: 1, screenshot_url: null,
    signals: [{ name: "favicon_brand_match", strength: "strong", detail: "favicon equals the real one" },
              { name: "title_impersonates_brand", strength: "moderate", detail: "title names the brand" }] },
  enrichment: null, campaign_id: null, evidence_bundle_id: null, honeytoken_drill: true,
  site_up: false, site_checked_at: "2026-12-25T09:00:00Z", site_down_since: "2026-12-25T08:00:00Z",
} as unknown as DomainDetail;

it("the proof card says the verdict in words, keeps a candidate grey, and shows the drill tag and site state", () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => json([]));
  renderWith(<ProofCard d={DOMAIN} />);
  const card = screen.getByTestId("proof");
  expect(card).toHaveTextContent("one strong proof found, a second independent one is needed. Not verified yet.");
  expect(card).toHaveTextContent("1 of 2 strong");
  expect(card).toHaveAttribute("data-status", "candidate");  // the meter is red only when confirmed (CSS)
  expect(card).toHaveTextContent("Drill site · owner verified");
  expect(card).toHaveTextContent("Uses the brand's own site icon");
  expect(card).toHaveTextContent(/Offline since/);
  expect(screen.queryByRole("button", { name: "File complaint" })).not.toBeInTheDocument();  // candidates cannot be filed
});

it("a confirmed domain with evidence can be filed with the simulated desk", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => json([]));
  renderWith(<ProofCard d={{ ...DOMAIN, status: "confirmed", evidence_bundle_id: "b-1",
                                   confirmation: { ...DOMAIN.confirmation!, strong_count: 2 } }} />);
  expect(await screen.findByRole("button", { name: "File complaint" })).toBeInTheDocument();
  expect(screen.getByText(/Nothing is sent outside/)).toBeInTheDocument();
});

it("queue rows carry words for drill and offline, never colour alone", () => {
  renderWith(<DomainCell r={{ name: "x.adityauniversty.in", drill: true, site_up: false }} />);
  expect(screen.getByText("Drill")).toHaveAttribute("title", "Your own drill site: verified by you, not by the crawler");
  expect(screen.getByText("Offline")).toBeInTheDocument();
});

it("the complaints page labels the desk as simulated and shows each step", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => json([{
    ticket_id: "SIM-ABCD1234", simulated: true, bundle_id: "b-1", domain_id: 7, name: "careers.adityauniversty.in",
    domain_status: "confirmed", recipient: "abuse@host.example", filed_at: "2026-12-25T09:00:00Z", status: "acknowledged",
    label: "Acknowledged", site_up: true, site_checked_at: "2026-12-25T09:30:00Z",
    timeline: [{ key: "received", label: "Received by the desk", at: "2026-12-25T09:00:00Z" },
               { key: "acknowledged", label: "Acknowledged", at: "2026-12-25T09:02:00Z" }] }]));
  renderWith(<ComplaintsPage />);
  expect(await screen.findByText("SIM-ABCD1234")).toBeInTheDocument();
  expect(screen.getByText(/Simulated desk\./)).toBeInTheDocument();
  expect(screen.getByText(/No email is sent/)).toBeInTheDocument();
  expect(screen.getAllByText("not yet")).toHaveLength(2);  // under review and the outcome are still ahead
});

it("the home page check never calls a name match phishing", async () => {
  vi.spyOn(globalThis, "fetch").mockImplementation(async () => json({ domain: "sbi-kyc.top", seen: true, status: "candidate",
    first_seen: "2026-12-24T10:00:00Z", brand: null, confirmed_at: null }));
  renderWith(<HeroLookup />);
  fireEvent.change(screen.getByLabelText("Check a domain or link"), { target: { value: "sbi-kyc.top" } });
  fireEvent.click(screen.getByRole("button", { name: "Check" }));
  const r = await screen.findByTestId("lookup-result");
  expect(r).toHaveTextContent("flagged by name, not verified");
  expect(r).not.toHaveTextContent(/confirmed phishing/i);
});
