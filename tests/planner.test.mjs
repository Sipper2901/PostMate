import test from "node:test";
import assert from "node:assert/strict";
import * as mod from "../custom_components/postmate/frontend/planner.js";

test("PostMate · planner", () => {
assert.equal(mod.departure("00:05",15),"-1 d · 23:50");
assert.deepEqual(mod.distribute([["a"],["b"]],[{who:["a"]},{text:"X",who:[]}]).proposals,[["X","b"]]);
assert.equal(mod.distribute([],[{who:[]}]).proposals.length,0);
});

test("PostMate · lokale forslag", () => {
const list=mod.priority([{day:"2027-01-02"},{high:true},{time:"now"},{done:true,time:"now"},{day:"2027-01-01"}],"2027-01-02");
assert.equal(list.length,4);
assert.equal(list[0].time,"now");
assert.equal(list[1].day,"2027-01-01");
});
