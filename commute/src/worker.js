// Cloudflare Worker「通勤の天気」。GitHub の定期実行は何時間も遅れたり抜けたりするので、
// Cloudflare の時刻指定の実行(wrangler.toml の crons)で決まった時刻に Discord に送る。
//   4:30 早番の日の今朝の行き / 7:30 通常の日の今朝の行き・お休みの日の 1 日 / 21:30 今夜の帰りと明日の行き
// Secret: COMMUTE_DISCORD_WEBHOOK(デプロイの時に GitHub の Secret から登録する)
import config from "../config.json";
import { SLOTS, slotItems, renderItems, nowJST } from "./forecast.js";
import { forecast } from "./weather.js";

export async function run(env, slot, now = nowJST()) {
  const items = slotItems(config, now.date, slot);
  if (!items.length) return `${now.date} ${slot}: 送るものなし`;
  const log = (m) => console.log(m);
  const [home, work] = await Promise.all([forecast(config.home, 3, { log }), forecast(config.work, 3, { log })]);
  const message = renderItems(config, items, now.date, home, work);
  const res = await fetch(env.COMMUTE_DISCORD_WEBHOOK, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ content: message, allowed_mentions: { parse: [] } }),
  });
  if (!res.ok) throw new Error(`Discord ${res.status}: ${await res.text()}`);
  return message;
}

export default {
  async scheduled(event, env, ctx) {
    const slot = SLOTS[event.cron];
    if (!slot) throw new Error(`wrangler.toml の crons と SLOTS が合っていません: ${event.cron}`);
    console.log(await run(env, slot));
  },
  async fetch() {
    return new Response("commute: 通勤の天気(時刻指定の実行だけで動きます)\n", {
      headers: { "Content-Type": "text/plain; charset=utf-8" },
    });
  },
};
