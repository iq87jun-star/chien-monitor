import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { dueItems, nowJST, renderItems } from "../src/forecast.js";

const config = JSON.parse(readFileSync(new URL("../config.json", import.meta.url)));
const due = (date, hhmm, opts) => {
  const [h, m] = hhmm.split(":").map(Number);
  return dueItems(config, { date, minutes: h * 60 + m }, opts).map((it) => `${it.kind}:${it.date}`);
};

test("日本時間の今", () => {
  assert.deepEqual(nowJST(new Date("2026-12-02T22:44:00Z")), { date: "2026-12-03", minutes: 7 * 60 + 44 });
});

test("火曜の夕方: 今夜の帰りと、水曜(休み)の 1 日", () => {
  assert.deepEqual(due("2026-12-01", "18:00"), ["back:2026-12-01", "day:2026-12-02"]);
});

test("火曜の 23 時: 帰りは過ぎたので水曜の 1 日だけ", () => {
  assert.deepEqual(due("2026-12-01", "23:30"), ["day:2026-12-02"]);
});

test("水曜の朝(遅れた実行): 今日の 1 日はまだ送る。木曜の行きはまだ早い", () => {
  assert.deepEqual(due("2026-12-02", "03:00"), ["day:2026-12-02"]);
  assert.deepEqual(due("2026-12-02", "11:00"), []);
});

test("水曜の夜: 木曜の行き", () => {
  assert.deepEqual(due("2026-12-02", "20:00"), ["go:2026-12-03"]);
});

test("木曜の朝: 出発(8:15)前なら今朝の行き、過ぎたら何もなし", () => {
  assert.deepEqual(due("2026-12-03", "07:44"), ["go:2026-12-03"]);
  assert.deepEqual(due("2026-12-03", "08:30"), []);
  assert.deepEqual(due("2026-12-03", "12:30"), ["back:2026-12-03"]);
});

test("早番の朝: 5:15 出発の前なら行き", () => {
  assert.deepEqual(due("2026-12-10", "04:00"), ["go:2026-12-10"]);
  assert.deepEqual(due("2026-12-10", "05:20"), []);
});

test("手動実行は始まりの時刻を見ない", () => {
  assert.deepEqual(due("2026-12-03", "09:00", { force: true }), ["back:2026-12-03", "go:2026-12-04"]);
});

test("今朝・今夜・明日の言い方", () => {
  const h = { time: [], temperature_2m: [], apparent_temperature: [], precipitation_probability: [],
    precipitation: [], snowfall: [], weather_code: [], wind_speed_10m: [], wind_gusts_10m: [] };
  for (const d of ["2026-12-03", "2026-12-04"]) for (let i = 0; i < 24; i++) {
    h.time.push(`${d}T${String(i).padStart(2, "0")}:00`);
    for (const k of Object.keys(h).filter((k) => k !== "time")) h[k].push(k === "weather_code" ? 1 : 5);
  }
  const msg = renderItems(config, [{ kind: "back", date: "2026-12-03" }, { kind: "go", date: "2026-12-04" }], "2026-12-03", h, h);
  assert.match(msg, /今夜の帰り 12\/3\(木\)/);
  assert.match(msg, /明日の行き 12\/4\(金\)/);
  const morning = renderItems(config, [{ kind: "go", date: "2026-12-03" }], "2026-12-03", h, h);
  assert.match(morning, /今朝の行き 12\/3\(木\)/);
  assert.equal(renderItems(config, [], "2026-12-03", h, h), null);
});
