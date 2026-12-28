import test from "node:test";
import assert from "node:assert/strict";
import fs from "node:fs";
import { TEXT } from "../custom_components/postmate/frontend/text.js";
import { readText, trackLink, wasteIcon } from "../custom_components/postmate/frontend/read.js";

const root = new URL("../custom_components/postmate/", import.meta.url);
const read = (name) => fs.readFileSync(new URL(name, root), "utf8");

test("alle tekster findes på begge sprog og bliver brugt", () => {
  const code = read("frontend/postmate.js");
  for (const [key, pair] of Object.entries(TEXT)) {
    assert.equal(pair.length, 2, key);
    assert.ok(pair.every(Boolean), key);
    const holes = (s) => (s.match(/\{\w+\}/g) || []).sort().join();
    assert.equal(holes(pair[0]), holes(pair[1]), key);
    if (/^(e|s)_/.test(key) || key === "cardTitle") continue; // sat sammen af to dele, eller kortets opsætning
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
test("beskeder fra fragtfirmaer", () => {
  const see = (text, want) => {
    const got = readText(text);
    assert.deepEqual(Object.fromEntries(Object.keys(want).map((k) => [k, got[k]])), want, text);
  };
  see("Hej. Din pakke fra Zalando er klar til afhentning hos Rema 1000, Testvej 2. Pakkenummer: 00370712345678901234. Kode: 4821. Hilsen PostNord https://example.com/x?id=1.", { carrier: "PostNord", number: "00370712345678901234", code: "4821", url: "https://example.com/x?id=1", name: "Zalando", place: "Rema 1000", status: "at_pickup_point" });
  see("GLS: Pakke 12345678901 leveres i dag mellem 10:00 og 12:00", { carrier: "GLS", number: "12345678901", code: "", status: "out_for_delivery" });
  see("Din pakke kan nu hentes i Nærboks 1234 inden 3 dage. Afhentningskode er A7K-29. dao", { carrier: "DAO", code: "A7K-29", number: "", place: "Nærboks 1234", status: "at_pickup_point" });
  see("Your parcel from Example Shop is ready for pickup at Corner Store. Code 99123. UPS 1Z999AA10123456784", { carrier: "UPS", number: "1Z999AA10123456784", code: "99123", name: "Example Shop", place: "Corner Store", status: "at_pickup_point" });
  see("Ring på +4512345678901 eller 87654321", { number: "", code: "", carrier: "", status: "registered" });
  see("Din pakke er leveret. Bring", { carrier: "Bring", status: "delivered" });
  see("Pakken fra GLS kommer i morgen", { name: "", carrier: "GLS", status: "registered" });
  see("Se http://usikker.dk", { url: "" });
  see("", { status: "registered", number: "", place: "" });
});
test("links og ikoner", () => {
  assert.equal(trackLink({ url: "https://a.dk", number: "1" }), "https://a.dk");
  assert.equal(trackLink({ number: "A&1" }), "https://t.17track.net/en#nums=A%261");
  assert.equal(trackLink({}), "");
  assert.deepEqual(["Restaffald", "Madaffald", "Papir", "Plast, mad- og drikkekarton", "Haveaffald"].map(wasteIcon), ["🗑️", "🥕", "📦", "🧴", "🌿"]);
});
