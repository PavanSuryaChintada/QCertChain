import * as s from "../lib/status";
import type { SystemStatus } from "../lib/api";

it("domainSeverity never paints a candidate as confirmed", () => {
  expect(s.domainSeverity("candidate").severity).toBe("candidate");
  expect(s.domainSeverity("confirmed").severity).toBe("confirmed");
  expect(s.domainSeverity("dismissed").severity).toBe("benign");
  expect(s.domainSeverity("unreachable").severity).toBe("unknown");
});
