import test from "node:test";
import assert from "node:assert/strict";
import * as mod from "../custom_components/postmate/frontend/planner.js";

test("PostMate · planner", () => {
assert.equal(mod.departure("00:05",15),"-1 d · 23:50");
assert.deepEqual(mod.distribute([["a"],["b"]],[{who:["a"]},{text:"X",who:[]}]).proposals,[["X","b"]]);
assert.equal(mod.distribute([],[{who:[]}]).proposals.length,0);
});
