import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { SLOTS, slotItems } from "../src/forecast.js";
import { symbolToCode, fromMetNo } from "../src/weather.js";

const config = JSON.parse(readFileSync(new URL("../config.json", import.meta.url)));
const toml = readFileSync(new URL("../wrangler.toml", import.meta.url), "utf8");
const keys = (items) => items.map((it) => `${it.kind}:${it.date}`);

test("wrangler.toml の crons と SLOTS が合っている", () => {
  const crons = JSON.parse(toml.match(/^crons = (\[.*\])$/m)[1]);
  assert.deepEqual(crons.sort(), Object.keys(SLOTS).sort());
});

test("通常の日: 7:30 に今朝の行き、21:30 に今夜の帰りと明日の行き。4:30 は何もなし", () => {
  assert.deepEqual(keys(slotItems(config, "2026-12-04", "early")), []);
  assert.deepEqual(keys(slotItems(config, "2026-12-04", "morning")), ["go:2026-12-04"]);
  assert.deepEqual(keys(slotItems(config, "2026-12-04", "evening")), ["back:2026-12-04", "go:2026-12-05"]);
});

test("早番の日: 4:30 に今朝の行き、7:30 は何もなし", () => {
  assert.deepEqual(keys(slotItems(config, "2026-12-10", "early")), ["go:2026-12-10"]);
  assert.deepEqual(keys(slotItems(config, "2026-12-10", "morning")), []);
});

test("火曜の夜は水曜の 1 日、水曜は朝に 1 日・夜に木曜の行き", () => {
  assert.deepEqual(keys(slotItems(config, "2026-12-08", "evening")), ["back:2026-12-08", "day:2026-12-09"]);
  assert.deepEqual(keys(slotItems(config, "2026-12-09", "early")), []);
  assert.deepEqual(keys(slotItems(config, "2026-12-09", "morning")), ["day:2026-12-09"]);
  assert.deepEqual(keys(slotItems(config, "2026-12-09", "evening")), ["go:2026-12-10"]);
});

test("MET Norway の天気記号", () => {
  assert.equal(symbolToCode("clearsky_night"), 0);
  assert.equal(symbolToCode("lightrain"), 61);
  assert.equal(symbolToCode("heavysnowshowers_day"), 86);
  assert.equal(symbolToCode("rainandthunder"), 95);
  assert.equal(symbolToCode("fog"), 45);
});

test("MET Norway の予報を 1 時間ごとの日本時間に直す(6 時間の区間は広げる)", () => {
  const inst = (t) => ({ instant: { details: { air_temperature: t, apparent_air_temperature: t - 3, wind_speed: 2 } } });
  const h = fromMetNo({ properties: { timeseries: [
    { time: "2026-12-04T13:00:00Z", data: { ...inst(3), next_1_hours: { summary: { symbol_code: "lightrain" }, details: { precipitation_amount: 1.2 } } } },
    { time: "2026-12-04T14:00:00Z", data: { ...inst(2), next_6_hours: { summary: { symbol_code: "snow" }, details: { precipitation_amount: 6 } } } },
    { time: "2026-12-04T20:00:00Z", data: { ...inst(1) } },
  ] } });
  assert.deepEqual(h.time, ["2026-12-04T22:00", "2026-12-04T23:00", "2026-12-05T00:00", "2026-12-05T01:00",
    "2026-12-05T02:00", "2026-12-05T03:00", "2026-12-05T04:00"]);
  assert.equal(h.weather_code[0], 61);
  assert.equal(h.precipitation[0], 1.2);
  assert.equal(h.precipitation_probability[0], 90);
  assert.equal(h.apparent_temperature[0], 0);
  assert.equal(h.weather_code[1], 73);
  assert.equal(h.precipitation[1], 1);
  assert.equal(h.snowfall[1], 0.7);
  assert.equal(h.wind_gusts_10m[0], 3.2);
});
