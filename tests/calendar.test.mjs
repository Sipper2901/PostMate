import test from "node:test";
import assert from "node:assert/strict";
import { overlaps } from "../custom_components/postmate/frontend/text.js";
test("Vis overlap for tidsbestemte aftaler, også hen over midnat", () => {
  const a = {day:"2026-01-01",from:"09:00",to:"10:00"};
  assert.equal(overlaps(a,[a,{...a,from:"10:00",to:"11:00"},{...a,all_day:true},{...a,day:"2026-01-02"}]),false);
  assert.equal(overlaps(a,[{...a,from:"09:15",to:"09:25"}]),true);
  assert.equal(overlaps(a,[{...a,from:"",to:"09:30"}]),true);
});
