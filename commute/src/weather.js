// 予報の取得。Open-Meteo を使い、つながらない・回数制限の時はノルウェー気象局(MET Norway)を使う。
// どちらも Open-Meteo の hourly と同じ形({ time: ["YYYY-MM-DDTHH:00"(日本時間)], temperature_2m: [...], ... })で返す。
// Node(GitHub Actions)と Cloudflare Worker の両方で動く(fetch だけを使う)
export const UA = "chien-monitor-commute/0.1 (+https://github.com/iq87jun-star/chien-monitor)";
const FIELDS = ["temperature_2m", "apparent_temperature", "precipitation_probability", "precipitation",
  "snowfall", "weather_code", "wind_speed_10m", "wind_gusts_10m"];

async function getJSON(url, { attempts = 3, wait = 5000, log = console.error } = {}) {
  for (let attempt = 1; ; attempt++) {
    try {
      const res = await fetch(url, { headers: { "User-Agent": UA }, signal: AbortSignal.timeout(30000) });
      const text = await res.text();
      if (!res.ok) throw new Error(`${new URL(url).host} ${res.status}: ${text.slice(0, 200)}`);
      return JSON.parse(text);
    } catch (e) {
      // 回数制限は待っても直らない
      if (attempt >= attempts || /limit exceeded/i.test(e.message)) throw e;
      log(`失敗(${attempt} 回目): ${e.cause?.message ?? e.message}`);
      await new Promise((r) => setTimeout(r, wait * attempt));
    }
  }
}

export async function openMeteo({ lat, lon }, days, opts) {
  const url = new URL("https://api.open-meteo.com/v1/forecast");
  url.search = new URLSearchParams({
    latitude: lat, longitude: lon, timezone: "Asia/Tokyo", forecast_days: String(days),
    wind_speed_unit: "ms", hourly: FIELDS.join(","),
  });
  const json = await getJSON(url.toString(), opts);
  if (!json.hourly) throw new Error(`Open-Meteo: ${JSON.stringify(json).slice(0, 200)}`);
  return json.hourly;
}

// MET Norway の天気記号 → WMO の天気コード
export function symbolToCode(symbol = "") {
  const s = symbol.replace(/_(day|night|polartwilight)$/, "");
  const thunder = s.includes("thunder");
  const map = {
    clearsky: 0, fair: 1, partlycloudy: 2, cloudy: 3, fog: 45,
    lightrain: 61, rain: 63, heavyrain: 65,
    lightrainshowers: 80, rainshowers: 81, heavyrainshowers: 82,
    lightsleet: 66, sleet: 67, heavysleet: 67, lightsleetshowers: 66, sleetshowers: 67, heavysleetshowers: 67,
    lightsnow: 71, snow: 73, heavysnow: 75, lightsnowshowers: 85, snowshowers: 86, heavysnowshowers: 86,
  };
  if (thunder) return 95;
  return map[s] ?? 3;
}

// MET Norway の timeseries → Open-Meteo の hourly の形(1 時間ごと。6 時間ごとの区間は各時刻に広げる)
export function fromMetNo(json) {
  const out = Object.fromEntries([["time", []], ...FIELDS.map((f) => [f, []])]);
  const seen = new Set();
  const series = json.properties.timeseries;
  series.forEach((e, idx) => {
    const d = e.data, inst = d.instant.details;
    const next1 = d.next_1_hours, next6 = d.next_6_hours;
    const span = next1 ? 1 : Math.min(6, idx + 1 < series.length
      ? (new Date(series[idx + 1].time) - new Date(e.time)) / 3600e3 : 6);
    const next = next1 ?? next6;
    if (!next) return;
    const precip = (next.details?.precipitation_amount ?? 0) / (next1 ? 1 : 6);
    const code = symbolToCode(next.summary?.symbol_code);
    const snowy = (code >= 71 && code <= 77) || code === 85 || code === 86;
    for (let k = 0; k < span; k++) {
      const jst = new Date(new Date(e.time).getTime() + (9 + k) * 3600e3).toISOString().slice(0, 13) + ":00";
      if (seen.has(jst)) continue;
      seen.add(jst);
      out.time.push(jst);
      out.temperature_2m.push(inst.air_temperature);
      out.apparent_temperature.push(inst.apparent_air_temperature ?? inst.air_temperature);
      // 降水確率は出ないので、降る量から目安を作る
      out.precipitation_probability.push(
        next.details?.probability_of_precipitation ?? (precip >= 0.5 ? 90 : precip > 0 ? 60 : 0));
      out.precipitation.push(Math.round(precip * 10) / 10);
      out.snowfall.push(snowy ? Math.round(precip * 0.7 * 10) / 10 : 0); // 雨量 1mm ≒ 雪 0.7cm
      out.weather_code.push(code);
      out.wind_speed_10m.push(inst.wind_speed);
      out.wind_gusts_10m.push(inst.wind_speed_of_gust ?? Math.round(inst.wind_speed * 1.6 * 10) / 10);
    }
  });
  return out;
}

export async function metNo({ lat, lon }, opts) {
  const url = `https://api.met.no/weatherapi/locationforecast/2.0/complete?lat=${lat.toFixed(4)}&lon=${lon.toFixed(4)}`;
  return fromMetNo(await getJSON(url, opts));
}

export async function forecast(loc, days = 3, opts = {}) {
  const log = opts.log ?? console.error;
  try {
    return await openMeteo(loc, days, opts);
  } catch (e) {
    log(`Open-Meteo が使えないのでノルウェー気象局の予報を使います: ${e.cause?.message ?? e.message}`);
    return await metNo(loc, opts);
  }
}
