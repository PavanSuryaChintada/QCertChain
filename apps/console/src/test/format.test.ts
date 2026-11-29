import * as f from "../lib/format";

it("truncateHash keeps short values and trims long ones", () => {
  expect(f.truncateHash("abc")).toBe("abc");
  expect(f.truncateHash("0123456789abcdef")).toBe("0123456789abcdef");
  expect(f.truncateHash("0123456789abcdef0123")).toBe("01234567…ef0123");
});
