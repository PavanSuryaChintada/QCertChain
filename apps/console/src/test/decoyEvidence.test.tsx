import { screen } from "@testing-library/react";
import { api, type DomainDetail, type Signal } from "../lib/api";
import { DomainBody } from "../views/DomainDetail";
import { renderWith } from "./fixtures";

afterEach(() => vi.restoreAllMocks());

const D = (signals: Signal[], extra: Partial<DomainDetail> = {}): DomainDetail => ({
  id: 7, name: "sbi-kyc.top", etld1: "sbi-kyc.top", status: "candidate", source: "certstream",
  first_seen: "2026-12-14T10:00:00Z", last_seen: "2026-12-14T10:00:00Z",
  triage: { score: 0.9, provenance: "rules", threshold: 0.5, reasons: [] },
  confirmation: { verdict: "candidate", confidence: 0.5, confirmed_at: null, signals, strong_count: 1, screenshot_url: null },
  enrichment: null, campaign_id: null, evidence_bundle_id: null, ...extra,
});

it("shows decoy events only when a deception signal is cited, and the case token as plain text", async () => {
  const spy = vi.spyOn(api, "decoyEvents").mockResolvedValue({ limit: 50, next_cursor: null, items: [
    { id: 1, source: "decoy_router", kind: "probe", occurred_at: "2026-12-14T10:01:00Z", source_ip: "203.0.113.7",
      user_agent: "curl/8", method: "GET", path: "/.env", token_id: null }] });
  renderWith(<DomainBody d={D([{ name: "decoy_hit_linked_infra", strength: "strong", detail: "x", detector: "decoy_probe" }],
                              { case_token_id: 3, case_token_tx: null })} />);
  expect(await screen.findByText(/203\.0\.113\.7 GET \/\.env/)).toBeInTheDocument();
  expect(spy).toHaveBeenCalledWith(7, expect.anything());
  expect(screen.getByTestId("case-token")).toHaveTextContent("Case token #3");
});

it("a page-only verdict has no decoy panel and no case token", () => {
  const spy = vi.spyOn(api, "decoyEvents");
  renderWith(<DomainBody d={D([{ name: "credential_post_foreign", strength: "strong", detail: "x" }])} />);
  expect(screen.queryByText("Decoy evidence")).toBeNull();
  expect(screen.queryByTestId("case-token")).toBeNull();
  expect(spy).not.toHaveBeenCalled();
});
