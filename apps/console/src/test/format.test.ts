import * as f from "../lib/format";

it("truncateHash keeps short values and trims long ones", () => {
  expect(f.truncateHash("abc")).toBe("abc");
  expect(f.truncateHash("0123456789abcdef")).toBe("0123456789abcdef");
  expect(f.truncateHash("0123456789abcdef0123")).toBe("01234567…ef0123");
});

it("fmtInt and fmtNum render a dash for missing values", () => {
  expect(f.fmtInt(null)).toBe("–");
  expect(f.fmtInt(NaN)).toBe("–");
  expect(f.fmtInt(1234.6)).toBe("1,235");
  expect(f.fmtNum(3.14159)).toBe("3.14");
  expect(f.fmtNum(2, 0)).toBe("2");
});

it("fmtPct", () => {
  expect(f.fmtPct(undefined)).toBe("–");
  expect(f.fmtPct(12.34)).toBe("12.3%");
  expect(f.fmtPct(50, 0)).toBe("50%");
});

it("fmtMs drops decimals as values grow", () => {
  expect(f.fmtMs(1.234)).toBe("1.23 ms");
  expect(f.fmtMs(12.34)).toBe("12.3 ms");
  expect(f.fmtMs(1234)).toBe("1,234 ms");
});

it("fmtTime and fmtDateTime are UTC and survive bad input", () => {
  expect(f.fmtTime("2026-12-01T08:09:10Z")).toBe("08:09:10");
  expect(f.fmtTime("nope")).toBe("--:--:--");
  expect(f.fmtDateTime("2026-12-01T08:09:10Z")).toBe("2026-12-01 08:09:10Z");
  expect(f.fmtDateTime("")).toBe("–");
});

it("fmtDuration picks the unit", () => {
  expect(f.fmtDuration(45)).toBe("45 s");
  expect(f.fmtDuration(-30)).toBe("30 s");
  expect(f.fmtDuration(90)).toBe("1.5 min");
  expect(f.fmtDuration(7200)).toBe("2.0 h");
  expect(f.fmtDuration(172800)).toBe("2.0 days");
});

it("fmtAgo switches to minutes after two minutes", () => {
  expect(f.fmtAgo(-1)).toBe("0s");
  expect(f.fmtAgo(119_000)).toBe("119s");
  expect(f.fmtAgo(600_000)).toBe("10 min");
});

it("choose is exact and fmtBig separates thousands", () => {
  expect(f.choose(5, 2)).toBe(10n);
  expect(f.choose(5, 0)).toBe(1n);
  expect(f.choose(3, 5)).toBe(0n);
  expect(f.fmtBig(f.choose(40, 4))).toBe("91,390");
});

it("fmtLongDuration spans milliseconds to years", () => {
  expect(f.fmtLongDuration(null)).toBe("–");
  expect(f.fmtLongDuration(500)).toBe("500 ms");
  expect(f.fmtLongDuration(4200)).toBe("4.2 s");
  expect(f.fmtLongDuration(3 * 3600 * 1000)).toBe("3 hours");
  expect(f.fmtLongDuration(36_412 * 365 * 86400 * 1000)).toBe("36,000 years");
});

it("domainOfUrl, sentence and searchSpaceExponent", () => {
  expect(f.domainOfUrl("https://sbi-verify.xyz/login?x=1")).toBe("sbi-verify.xyz");
  expect(f.domainOfUrl("hdfc-kyc.top/a")).toBe("hdfc-kyc.top");
  expect(f.sentence("takedown_filed")).toBe("Takedown filed");
  expect(f.sentence("  ")).toBe("");
  expect(f.searchSpaceExponent(20)).toBe("20");
  expect(f.searchSpaceExponent(20.37)).toBe("20.4");
  expect(f.searchSpaceExponent(Infinity)).toBe("?");
});
