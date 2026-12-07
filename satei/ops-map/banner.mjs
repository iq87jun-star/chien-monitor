// X 投稿用の文字バナー(1600×900)を作る。毎朝の投稿づくりで使う。
// 使い方: node banner.mjs spec.json out.png
// spec: { tags: ["在庫 No.6", "原神"], title: "完凸<em>16体</em>の<br>原神アカウント",
//         stats: [["★5", "38", "体"]], chips: ["フリーナ 完凸"], foot: "お値段はDMで🌸 分割払いOK|@Meruru_Genshin",
//         theme: "pink" | "violet" | "mint" }
// 公式イラストやお客様のスクショは入れない(公開リポジトリのため)。文字と飾りだけで作る。
import { readFileSync } from "node:fs";
import { chromium } from "/opt/node-tools/node_modules/playwright/index.mjs";

const [specPath, out] = process.argv.slice(2);
if (!specPath || !out) { console.error("node banner.mjs spec.json out.png"); process.exit(1); }
const spec = JSON.parse(readFileSync(specPath, "utf8"));
const THEMES = {
  pink: { acc: "#e8568f", sub: "#7a5cff", bg: "linear-gradient(135deg,#ffe3ef,#fff6fa 55%,#e9e4ff)" },
  violet: { acc: "#7a5cff", sub: "#e8568f", bg: "linear-gradient(135deg,#ebe6ff,#f8f6ff 55%,#ffe3ef)" },
  mint: { acc: "#1f9e8a", sub: "#e8568f", bg: "linear-gradient(135deg,#dff7f1,#f6fffc 55%,#ffe9f2)" },
};
const t = THEMES[spec.theme] || THEMES.pink;
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
// title だけは <em> と <br> を許す
const title = esc(spec.title || "").replace(/&lt;(\/?em|br)&gt;/g, "<$1>");
let seed = 7;
const rnd = () => (seed = (seed * 9301 + 49297) % 233280) / 233280;
let flakes = "";
for (let i = 0; i < 26; i++) flakes += `<div class=f style="left:${rnd() * 100}%;top:${rnd() * 100}%;font-size:${18 + rnd() * 44}px;opacity:${0.25 + rnd() * 0.4}">${rnd() > 0.5 ? "❄" : "✦"}</div>`;
const html = `<!doctype html><meta charset=utf-8><style>
*{box-sizing:border-box;margin:0}body{width:1600px;height:900px;font-family:"Noto Sans CJK JP",sans-serif;color:#26203a;background:${t.bg};position:relative;overflow:hidden;padding:56px 80px}
.f{position:absolute;color:#fff}.z{position:relative}
.k{display:inline-block;background:${t.acc};color:#fff;font-weight:900;font-size:34px;padding:8px 26px;border-radius:999px;margin-right:12px}.k+.k{background:${t.sub}}
h1{font-size:${spec.titleSize || 104}px;font-weight:900;line-height:1.12;margin-top:24px}h1 em{font-style:normal;color:${t.acc}}
.st{display:flex;gap:18px;margin-top:26px;flex-wrap:wrap}.st div{background:#fff;border:4px solid ${t.acc};border-radius:20px;padding:12px 28px;font-size:40px;font-weight:900}.st b{color:${t.acc};font-size:54px}
.ch{display:flex;flex-wrap:wrap;gap:10px;margin-top:26px}.ch span{background:${t.acc};color:#fff;border-radius:12px;padding:6px 16px;font-size:30px;font-weight:800}
.p{font-size:38px;font-weight:800;margin-top:26px;color:#4a4266;line-height:1.5}
.u{position:absolute;left:80px;bottom:44px;font-size:32px;font-weight:800;color:#4a4266}
</style><body>${flakes}<div class=z>${(spec.tags || []).map((x) => `<span class=k>${esc(x)}</span>`).join("")}
<h1>${title}</h1>
${spec.stats?.length ? `<div class=st>${spec.stats.map(([a, b, c]) => `<div>${esc(a)} <b>${esc(b)}</b>${esc(c || "")}</div>`).join("")}</div>` : ""}
${spec.chips?.length ? `<div class=ch>${spec.chips.map((x) => `<span>${esc(x)}</span>`).join("")}</div>` : ""}
${spec.lines?.length ? `<div class=p>${spec.lines.map(esc).join("<br>")}</div>` : ""}
</div><div class=u>${esc(spec.foot || "@Meruru_Genshin")}</div></body>`;
const b = await chromium.launch({ executablePath: "/opt/pw-browsers/chromium" });
const p = await b.newPage({ viewport: { width: 1600, height: 900 } });
await p.setContent(html);
await p.screenshot({ path: out });
await b.close();
console.log(out);
