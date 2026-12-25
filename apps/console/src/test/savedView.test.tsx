// Owner decision 2026-12-26: with the live system off, the site shows the last real answers, labelled as saved.
import { act, screen } from "@testing-library/react";
import { json, renderWith } from "./fixtures";

const SNAP = {
  taken_at: "2026-12-26T02:45:00+00:00", org: null,
  responses: { "/orgs/public": { s: 200, t: "application/json", b: JSON.stringify([{ slug: "aitam" }]) } },
};

function offline(snapshot: unknown | null) {
  vi.spyOn(globalThis, "fetch").mockImplementation(async (input) => {
    const url = String(input);
    if (url.startsWith("/snapshot/")) return snapshot && url.endsWith("/public.json") ? json(snapshot) : json({}, 404);
    throw new TypeError("Failed to fetch"); // the laptop behind the tunnel is off
  });
}

beforeEach(() => { vi.resetModules(); window.localStorage.clear(); });
afterEach(() => vi.restoreAllMocks());

it("with the live system off, answers come from the saved view, writes are refused, and the banner says when", async () => {
  offline(SNAP);
  const { apiFetch } = await import("../lib/api");
  const { SavedViewBanner } = await import("../components/SavedViewBanner");
  const r = await apiFetch("/orgs/public", undefined, null);
  expect(await r.json()).toEqual([{ slug: "aitam" }]);
  const w = await apiFetch("/evidence/b1/complaint", { method: "POST" }, null);
  expect(w.status).toBe(503);
  expect((await w.json()).detail).toMatch(/needs the live system/);
  expect((await apiFetch("/not-saved", undefined, null)).status).toBe(503);
  await act(async () => { renderWith(<SavedViewBanner />); });
  expect(screen.getByTestId("saved-view")).toHaveTextContent(/Saved view.*last updated/);
});

it("without a saved view the failure is reported as before, and no banner shows", async () => {
  offline(null);
  const { apiFetch } = await import("../lib/api");
  const { SavedViewBanner } = await import("../components/SavedViewBanner");
  await expect(apiFetch("/orgs/public", undefined, null)).rejects.toThrow("Failed to fetch");
  renderWith(<SavedViewBanner />);
  expect(screen.queryByTestId("saved-view")).toBeNull();
});
