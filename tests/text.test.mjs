import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { curve } from "../custom_components/postmate/frontend/sick.js";
import { badge, medal } from "../custom_components/postmate/frontend/medal.js";
import { TEXT } from "../custom_components/postmate/frontend/text.js";
import { CARRIER_NAMES, trackLink, wasteIcon } from "../custom_components/postmate/frontend/read.js";

const root = new URL("../custom_components/postmate/", import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), "utf8");

test("alle tekster findes på begge sprog og bliver brugt", () => {
  const code = read("frontend/postmate.js") + read("frontend/game.js") + read("frontend/together.js") + read("frontend/proof.js") + read("frontend/school.js") + read("frontend/pills.js") + read("frontend/cases.js") + read("frontend/votes.js") + read("frontend/sitter.js") + read("frontend/lists.js") + read("frontend/gifts.js") + read("frontend/sick.js") + read("frontend/pets.js") + read("frontend/rides.js");
  for (const [key, pair] of Object.entries(TEXT)) {
    assert.equal(pair.length, 2, key);
    assert.ok(pair.every(Boolean), key);
    const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
    assert.equal(holes(pair[0]), holes(pair[1]), key);
    if (/^((e|s|t|r|l|c|h|g|pet|care)_|idea\d|(board|pin|paper|hand)(_|$))/.test(key) || key === "cardTitle") continue; // sat sammen af to dele, eller kortets opsætning
    assert.ok(code.includes(`"${key}"`), `${key} bruges ikke`);
  }
  for (const [, key] of code.matchAll(/this\.t\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/, "(case[A-Z]\w+|early\d)"\]/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/this\.t0\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/this\.amount\("\w+", "(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/this\.field\("(\w+)"/g)) assert.ok(TEXT[key], key);
  for (const [, key] of code.matchAll(/say\([\w.]+, "(\w+)"/g)) assert.ok(TEXT[key], key);
});
test("fejlkoder har en tekst", () => {
  for (const file of ["book.py", "fields.py", "game.py", "together.py", "machines.py", "school.py", "pills.py", "cases.py", "votes.py", "sitter.py", "lists.py", "gifts.py", "sick.py", "pets.py", "rides.py", "__init__.py", "coordinator.py"]) for (const [, key] of read(file).matchAll(/BookError\("(\w+)"\)/g)) assert.ok(TEXT[`e_${key}`], key);
});
test("kurven over temperaturen bliver på billedet", () => {
  const row = (at, heat) => ({ at, heat });
  assert.deepEqual(curve([row("2027-01-04T08:00", 38), row("2027-01-04T09:00", null)]), []);
  const points = curve([row("2027-01-04T08:00", 38), row("2027-01-04T20:00", 39.5), row("2027-01-05T08:00", 37.2)]);
  assert.ok(points.every((p) => p.x >= 8 && p.x <= 312 && p.y >= 16 && p.y <= 122), JSON.stringify(points));
  assert.ok(points[1].y < points[0].y && points[2].y > points[0].y);
  assert.ok(curve([row("2027-01-04T08:00", 38), row("2027-01-04T08:00", 38)]).every((p) => Number.isFinite(p.x + p.y)));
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
test("medaljerne kan tegnes uden forkerte tal, og to af samme slags er ikke ens", () => {
  const seen = new Set();
  for (const metric of ["xp", "dishes", "weekday0", "month12", "day1224"]) for (let rank = 0; rank < 8; rank += 1) for (const tier of [-1, 0, 5]) {
    const svg = medal({ metric, tier, rank, icon: "<b>" }, "1.000");
    assert.ok(!/NaN|undefined|<b>/.test(svg), svg);
    seen.add(`${metric}${tier}${svg.replace(/m\d+/g, "")}`);
  }
  assert.ok(seen.size >= 5 * 3 * 7);
  for (const level of [1, 25, 200]) assert.ok(!/NaN|undefined/.test(badge(level)));
});

test("det, alle er fælles om, bruger ikke noget, kun siden har", () => {
  const page = read("frontend/postmate.js");
  const [from, to] = [page.indexOf("class PostMatePanel"), page.indexOf("class PostMateCard")];
  const methods = (code) => new Set([...code.matchAll(/^ {2}(?:async |get |set )?(\w+)\(.*\) \{$/gm)].map((m) => m[1]));
  const mixins = ["game", "together", "proof", "school", "pills", "cases", "votes", "sitter"].map((x) => read(`frontend/${x}.js`)).join("\n");
  const shared = page.slice(0, from) + mixins;
  const have = methods(shared);
  const only = [...methods(page.slice(from, to))].filter((x) => !have.has(x) && x !== "draw");
  assert.ok(only.includes("parcelForm"));
  // Et kort på et dashboard har ikke siden, så dér ville det give en fejl
  assert.deepEqual(only.filter((x) => shared.includes(`this.${x}(`)), []);
});
