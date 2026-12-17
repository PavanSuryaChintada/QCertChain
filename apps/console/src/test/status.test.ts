import * as s from "../lib/status";
import type { SystemStatus } from "../lib/api";

it("domainSeverity never paints a candidate as confirmed", () => {
  expect(s.domainSeverity("candidate").severity).toBe("candidate");
  expect(s.domainSeverity("confirmed").severity).toBe("confirmed");
  expect(s.domainSeverity("dismissed").severity).toBe("benign");
  expect(s.domainSeverity("unreachable").severity).toBe("unknown");
});

it("emailSeverity keeps suspicious as unverified", () => {
  expect(s.emailSeverity("malicious").severity).toBe("confirmed");
  expect(s.emailSeverity("suspicious").label).toBe("Suspicious - not verified");
  expect(s.emailSeverity("clean").severity).toBe("benign");
});

const sys = (c: Record<string, string>) =>
  ({ components: Object.fromEntries(Object.entries(c).map(([k, v]) => [k, { status: v, detail: null }])) }) as unknown as SystemStatus;

it("worstStatus picks the worst component", () => {
  expect(s.worstStatus(undefined)).toBe("none");
  expect(s.worstStatus(sys({}))).toBe("none");
  expect(s.worstStatus(sys({ ct: "ok", triage: "degraded" }))).toBe("degraded");
  expect(s.worstStatus(sys({ ct: "failed", triage: "degraded" }))).toBe("failed");
});

it("componentStatus reports none for a missing component", () => {
  expect(s.componentStatus(undefined, "ct")).toBe("none");
  expect(s.componentStatus(sys({ ct: "ok" }), "ledger")).toBe("none");
  expect(s.componentStatus(sys({ ct: "ok" }), "ct")).toBe("ok");
});
