import { describe, expect, it } from "vitest";
import { translate, watchTranslation } from "../lib/domTranslate";
import { HI, TE } from "../lib/strings";

describe("screen-wide translation", () => {
  const d = { "Campaigns": "ప్రచారాలు", "solved exactly in # ms": "# ms లో ఖచ్చితంగా పరిష్కరించబడింది" };

  it("translates exact strings and number templates, keeping whitespace", () => {
    expect(translate("  Campaigns ", d)).toBe("  ప్రచారాలు ");
    expect(translate("solved exactly in 12 ms", d)).toBe("12 ms లో ఖచ్చితంగా పరిష్కరించబడింది");
    expect(translate("unknown", d)).toBeNull();
  });

  it("leaves mono data alone and restores English", () => {
    document.body.innerHTML = '<p title="Campaigns">Campaigns</p><span class="mono">Campaigns</span>';
    const stop = watchTranslation(document.body, d);
    expect(document.body.querySelector("p")!.textContent).toBe("ప్రచారాలు");
    expect(document.body.querySelector("p")!.title).toBe("ప్రచారాలు");
    expect(document.body.querySelector(".mono")!.textContent).toBe("Campaigns");
    stop();
    watchTranslation(document.body, null);
    expect(document.body.querySelector("p")!.textContent).toBe("Campaigns");
  });

  it("has Telugu and Hindi for every key", () => {
    expect(Object.keys(TE).length).toBeGreaterThan(800);
    expect(Object.keys(HI).sort()).toEqual(Object.keys(TE).sort());
    for (const [k, v] of Object.entries(TE)) expect((k.match(/#/g) ?? []).length, k).toBe((v.match(/#/g) ?? []).length);
  });
});
