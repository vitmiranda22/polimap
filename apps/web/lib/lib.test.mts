// Run with: npm test (Node's own test runner; Node 23+ reads TypeScript directly)
import assert from "node:assert/strict";
import { test } from "node:test";
import { quadrantColor, signed } from "./format.ts";
import { formatNumber, isLang, LANGS, translate } from "./i18n.ts";

test("signed shows the sign and two decimals", () => {
  assert.equal(signed(0.4), "+0.40");
  assert.equal(signed(-0.554), "−0.55");
  assert.equal(signed(0), "0.00");
});

test("quadrantColor: one colour per quarter, ink when unplaced", () => {
  const corners = [quadrantColor(-0.5, 0.5), quadrantColor(0.5, 0.5), quadrantColor(-0.5, -0.5), quadrantColor(0.5, -0.5)];
  assert.equal(new Set(corners).size, 4);
  assert.equal(quadrantColor(null, null), quadrantColor(null, 0.3));
  assert.ok(!corners.includes(quadrantColor(null, null)));
});

test("formatNumber follows the language", () => {
  assert.equal(formatNumber("en", 1234567), "1,234,567");
  assert.equal(formatNumber("pt", 1234567), "1.234.567");
});

test("translate fills variables; every language has the new strings", () => {
  assert.equal(translate("en", "footer.privacy"), "Privacy");
  assert.equal(translate("pt", "footer.privacy"), "Privacidade");
  assert.match(translate("en", "compare.vs", { a: "Ana", b: "Bo" }), /Ana.*Bo/);
  for (const lang of Object.keys(LANGS) as (keyof typeof LANGS)[]) {
    assert.notEqual(translate(lang, "suggest.title"), "", lang);
  }
});

test("isLang accepts only the site's languages", () => {
  assert.ok(isLang("fr"));
  assert.ok(!isLang("de"));
  assert.ok(!isLang(undefined));
});
