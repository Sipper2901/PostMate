import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { TEXT } from "../custom_components/postmate/frontend/text.js";
import { CARRIER_NAMES, trackLink, wasteIcon } from "../custom_components/postmate/frontend/read.js";

const root = new URL("../custom_components/postmate/", import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), "utf8");

test("alle tekster findes på begge sprog og bliver brugt", () => {
  const code = read("frontend/postmate.js");
  for (const [key, pair] of Object.entries(TEXT)) {
    assert.equal(pair.length, 2, key);
    assert.ok(pair.every(Boolean), key);
    const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
    assert.equal(holes(pair[0]), holes(pair[1]), key);
    if (/^((e|s|t|r|l|c|h)_|idea\d|(board|pin|paper|hand)(_|$))/.test(key) || key === "cardTitle") continue; // sat sammen af to dele, eller kortets opsætning
    assert.ok(code.includes(`"${key}"`), `${key} bruges ikke`);
  }
  for (const [, key] of code.matchAll(/this\.t\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/this\.field\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/say\([\w.]+, "(\w+)"/g)) assert.ok(TEXT[key], key);
});
test("fejlkoder har en tekst", () => {
  for (const file of ["book.py", "__init__.py", "coordinator.py"]) for (const [, key] of read(file).matchAll(/BookError\("(\w+)"\)/g)) assert.ok(TEXT[`e_${key}`], key);
});
test("tilstande har en tekst", () => {
  for (const [, key] of read("sources.py").split("STATUSES = (")[1].split(")")[0].matchAll(/"(\w+)"/g)) assert.ok(TEXT[`s_${key}`], key);
});
test("fragtfirmaer er de samme som i Python", () => {
  const rows = [...read("message.py").split("CARRIERS = (")[1].split("  # fmt")[0].matchAll(/", "([^"]+)"\)/g)].map((m) => m[1]);
  assert.deepEqual(rows, CARRIER_NAMES);
});
test("links og ikoner", () => {
  assert.equal(trackLink({ url: "https://a.dk", number: "1" }), "https://a.dk");
  assert.equal(trackLink({ number: "A&1" }), "https://t.17track.net/en#nums=A%261");
  assert.equal(trackLink({}), "");
  assert.deepEqual(["Restaffald", "Madaffald", "Papir", "Plast, mad- og drikkekarton", "Haveaffald"].map(wasteIcon), ["🗑️", "🥕", "📦", "🧴", "🌿"]);
});
