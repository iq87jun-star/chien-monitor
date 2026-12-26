//+------------------------------------------------------------------+
//| ★FN Stellar Instant 20k 口座11988011 G構成(docs/298・docs/299)      |
//|  2026-09-26 ユーザー決定「Instant G で作成」— Instant v1.02 を置換  |
//|  構成 G: Mon2(GBPJPY/AUDJPY)×4 + Mon NAS100/US500 ×1(E-Mon移設) |
//|  ⚠装着条件(規約): FN100k #14074882 を季節RG3 からギャンブル版へ     |
//|    切り替えた後にのみ装着(切替前は RG3 の E-Mon と同一取引=禁止)  |
//|  ⚠FN Instant のニュース規則(docs/182 の通知)は未確認。確認まで     |
//|    InpMonSkipDates に高インパクト日(FOMC/CPI/NFP の月曜)を入れる   |
//|  ⚠装着前に必須: 旧EA(Magic 761230系)を外し、旧建玉(v7/EMon/E5)を   |
//|    全て手動クローズしてフラット化を確認すること(E5は月間保有あり)   |
//|  ⚠InpHwmOverride: FNダッシュボードのMLLフロア/balance最高値を確認し |
//|    $20,000超の高値がPD稼働期にある場合はその値を入力(甘いガード防止)|
//|   Chien_RecentFit_2026H2_Instant — 直近特化トラック Instant版 v1.0 |
//|      (docs/174-175 設計 / docs/176 §7.8.2 Instant適応の決定)       |
//|                                                                   |
//|  ★FN Stellar Instant 20k 専用。Prop版(Chien_RecentFit_2026H2_Prop)|
//|    との差分:                                                      |
//|    1) Holdレッグ(JP225)を除外 — FN100kチャレンジの季節(指数)との   |
//|       Instant↔チャレンジ同一取引禁止(docs/161 §4③)に接触するため。|
//|       残り3レッグを再正規化(0.348/0.299/0.283 → 0.374/0.322/0.304)|
//|    2) 倍率 4.8x → 4.0x(安全側) — InstantのトレーリングMLL−6%に    |
//|       対し月中DD生−4.62%(4.8x)は余白1.4%のみ。4.0xで余白≈2.15%。  |
//|    3) ガード: 静的フロア(−10%系)を廃し、トレーリングDDガードへ     |
//|       (FNフロア=min(HWM−6%×初期, 建値)。docs/154/161で建値ロック  |
//|       公式確認済み。EAはequity-HWM追跡=FNのbalance-HWMより保守側)。|
//|    4) 利益ロック無効(Instantは目標なし)。+10%到達で通知のみ        |
//|       (スケールアップ=累計出金10%+出金1回, docs/154)。            |
//|                                                                   |
//|  構成(recentfit_screen.py 2026-07-30凍結値の再正規化):            |
//|    Mon  GBPJPY 37.4% / AUDJPY 32.2%  (月曜o2o LONG・24h)          |
//|    v4   USDJPY 30.4%                 (日足k≥4合議・SL/TP付き)     |
//|    倍率: 標準4.0x(グロス≈4.0x)                                    |
//|                                                                   |
//|  停止規則(docs/174事前登録+docs/176 §7.8.2):                      |
//|    ・有効期限2026-10-31: 期限後は新規停止=再スクリーニング必須     |
//|    ・トレーリングフロア+1%で全決済・恒久停止(口座保全)            |
//|  ⚠ 本EAは既存Instant 20kのPD_noV4(Magic 761230系)を置き換える。   |
//|    移行手順はdocs/177。旧EAの残存建玉は手動クローズしてから装着。  |
//|  ⚠ FN側の実フロアは口座開設来のbalance-HWM基準。PD稼働期に高値が   |
//|    ある場合は InpHwmOverride にFNダッシュボードのHWM値を入力する   |
//|    こと(EA初期化のHWMが実態より低いとガードが甘くなる)。          |
//+------------------------------------------------------------------+
#property copyright "chien-monitor research"
#property version   "1.25"   // v1.25(2026-12-17 docs/241 §1cm ユーザー「切替」): 休む規則 R4 を適用する(InpPauseEnforce false → true)。「休む」の判定の週は月曜の円クロスを建てない。計算は v1.24 と同一(v1.24 のログの週ごとの数字は試算と 51 週すべて一致: 差の最大 0.0001・200 日線と VIX の不一致 0)。ほかは v1.24 と同一。 | v1.24(2026-12-16 docs/241 §1cm・docs/574 Q333・docs/575 Q334 ユーザー「切替」): 休む規則 R4 を追加(観察モード = 計算してログに出すだけ・取引は v1.23 と同一)。月曜の円クロスごとに、直近 52 週の「建てていたら」の成績(月曜 4・6・8・10 UTC の始値で買い・損切り 3.0 × 直前 24 本の値幅の平均・前金曜の VIX ≤ 25 なら同日 20 UTC / 超なら 24 時間後に決済・往復 3 pips・200 日線以上の週は 0.5 倍)の合計が 0 以下なら「休む」。InpPauseEnforce = false の間は判定をログに出すだけ。試算との一致を確かめてから true の版に替える。倍率・決済・損切り・上限・ガード・Magic は v1.23 と同一。 | v1.23(2026-12-16 docs/241 §1cl・docs/569 Q328 ユーザー「だけで4倍で」= GBPJPY だけ・4 倍): (1) 月曜レグを GBPJPY だけにする(AUDJPY・US30・JP225 をやめる)。GBPJPY の大きさはいまの 4 倍(0.537 × 1.5 = 0.8055 → 3.222)。(2) 有効期限 2026-12-31 → 2027-03-31。決済(VIX 切り替え)・損切り 3.0×ATR・SL リスク合計の上限 2.4%・200 日線の縮小・余裕比例の縮小・ガード・Magic は v1.22 と同一。Q328 の事前の判定では「出せる倍率 1.0」で 4 倍は基準外(① 止まる 8.2%・② 62.5%)、ユーザーの判断で採用。 | v1.22(2026-11-16 docs/241 §1bf・docs/471〜473 ユーザー「切替 InstantとFintokei3口座」): (1) 月曜の円クロスの決済を前金曜の VIX で切り替える(25 以下の週は同日 20:12 UTC・超の週と取得不可は従来どおり 24 時間後)。(2) 指数レグを NAS100・US500 から US30・JP225 に差し替え、200 日線以上なら数量 0.5 倍・同日 20:12 UTC に決済、線より下なら 1.0 倍・24 時間後(解決できない銘柄は従来の指数で代用)。倍率・円クロスの数量・損切り・ガード・Magic は v1.21 と同一。許可 URL に https://cdn-api.cboe.com が必要(未登録でも取引は従来どおり) | v1.21(2026-11-15 docs/241 §1ba・docs/449 Q210 ユーザー「おすすめで」): 倍率 2.0 → 1.5(円クロス 1.5 倍 + 指数 0.375 倍 = 合計 1.875 倍)。他は v1.20 と同一。 | v1.20(2026-11-15 docs/241 §1az・docs/448 Q209 ユーザー「切替」): (1) 倍率 4.0 → 2.0(円クロス 2.0 倍 + 指数 0.5 倍 = 合計 2.5 倍)。(2) 月曜レグの数量に 2 つの縮小を追加: 直近の確定日足の終値が 200 日線以上の円クロスは × InpSma200StrongFactor(0.5)、全レグ × clamp(FN フロアまでの余裕 ÷ トレーリング幅, InpBufShrinkMin(0.5), 1)。ガード・時刻・SL・Magic は v1.19 と同一。 | 旧: v1.19(2026-11-11 docs/241 §1ao): FN Risk Limit(同時保有の SL リスク合計 3%)対策。新規の Mon ショットは「口座内の全建玉の SL までの損失合計」が InpTotalMaxOpenRiskPct に収まるロットへ縮小し、最小ロットでも超えるなら見送る。他の取引ロジックは v1.18 と同一。   // v1.17(2026-10-21 docs/328 §9m): 未接続・equity 0 ではガード(床・日次・残高)を判定しない。取引ロジックは v1.16 と同一。   // v1.16(2026-10-07・Q111 docs/327): VPS ログ送信(InpLogUrl・Apps Script)を追加。取引ロジックは v1.15 と同一   // v1.15(2026-09-27): 災害SL 3.0×ATR(docs/313)・指数レッグの NYSE 休場月曜 2027 年分を InpMonSkipDates に既定(docs/304 Q56)
#property strict
//| v1.01(Prop版から移植): v4のデータ未同期/発注失敗のバー内再試行・  |
//|   合議不成立の可視化・Monショット枠の発注前消費修正               |
//| v1.02: 日次ガード基準の再起動復元(同日中の再アタッチで基準が      |
//|   現在残高に再アンカーされ緩むのを防ぐ)・Mon時刻数の範囲保護      |
//| v1.10(docs/299): G構成。指数 Mon レッグ対応(1pip=1pt・bps スプレッド|
//|   上限)・SPX500/NDX100 等の銘柄別名・Mon スキップ日(ニュース日)   |
//|   ・v4 レッグ既定空(旧 v4 建玉は Magic ベースで従来通り時間決済)  |
#property description "[RecentFit INSTANT G v1.25] FN Stellar Instant 20k. Mon GBPJPY only x3.222 with pause rule R4 enforced (skip Monday entries when the trailing 52-week paper result is <= 0; docs/574, docs/575)."

#include <Trade/Trade.mqh>
#include <Trade/PositionInfo.mqh>

//==================================================================
// Q111(docs/327・2026-10-07): VPS ログ送信。EA の Print/PrintFormat は ChienLog 経由(端末ログはそのまま)で
// 送信キューに積まれ、InpLogUrl(Google Apps Script の /exec)へ HTTPS POST される。送信失敗は取引に影響させない。
// 送る物: LOG(ログ行)・SNAP(毎時: 残高/有効証拠金/証拠金/建玉)・DEAL(約定: 理由 SL/TP/EXPERT 等)・INIT/DEINIT。
// 事前準備: ツール→オプション→エキスパート「WebRequest を許可する URL」に https://script.google.com と
//           https://script.googleusercontent.com を追加してから VPS へ移行(設定は移行時に写る)。InpLogUrl 空 = 送信しない。
//==================================================================
#define CHIEN_EA_VERSION "1.16"
#define CHIEN_LOG_MAXQ   200
input string InpLogUrl         = "";    // Q111 ログ送信先 URL(Apps Script /exec・空=送信しない)
input int    InpLogSnapshotMin = 60;    // Q111 スナップショット間隔(分)
input int    InpLogTimeoutMs   = 2000;  // Q111 WebRequest タイムアウト(ms)
string   g_clQ[];
int      g_clN=0, g_clFail=0;
datetime g_clLastSend=0, g_clLastSnap=0, g_clLastWarn=0;
ulong    g_clLastDealTk=0;
string   g_clTag="";

string ChienCsv(string s){ StringReplace(s,"\"","\"\""); StringReplace(s,"\r"," "); StringReplace(s,"\n"," "); return "\""+s+"\""; }
void ChienPush(string kind,string text){
   if(InpLogUrl=="") return;
   string line=IntegerToString((long)AccountInfoInteger(ACCOUNT_LOGIN))+","+TimeToString(TimeGMT(),TIME_DATE|TIME_SECONDS)+","+TimeToString(TimeCurrent(),TIME_DATE|TIME_SECONDS)+","+kind+","+ChienCsv(g_clTag)+","+ChienCsv(text);
   if(g_clN>=CHIEN_LOG_MAXQ){ for(int i=1;i<g_clN;i++) g_clQ[i-1]=g_clQ[i]; g_clN--; }
   if(ArraySize(g_clQ)<g_clN+1) ArrayResize(g_clQ,g_clN+1,64);
   g_clQ[g_clN]=line; g_clN++;
}
void ChienLog(string s){ Print(s); ChienPush("LOG",StringSubstr(s,0,400)); }
void ChienLog(string a,string b){ ChienLog(a+b); }
bool ChienSend(string body){
   char data[]; char res[]; string rh;
   int n=StringToCharArray(body,data,0,WHOLE_ARRAY,CP_UTF8);
   if(n>0 && data[n-1]==0) ArrayResize(data,n-1);
   ResetLastError();
   int code=WebRequest("POST",InpLogUrl,"Content-Type: text/plain; charset=utf-8\r\n",InpLogTimeoutMs,data,res,rh);
   if(code==200 || code==201 || code==302) return true;
   int err=GetLastError();
   if(TimeCurrent()-g_clLastWarn>3600){ g_clLastWarn=TimeCurrent();
      if(err==4014) Print("[LOG SEND] WebRequest 不許可(err 4014): オプション→エキスパートの許可 URL に https://script.google.com と https://script.googleusercontent.com を追加して再移行");
      else PrintFormat("[LOG SEND] 失敗 code=%d err=%d(取引には影響しない)",code,err); }
   return false;
}
void ChienFlush(bool force){
   if(InpLogUrl=="" || g_clN==0) return;
   datetime now=TimeCurrent();
   if(!force && now-g_clLastSend<60 && g_clN<20) return;
   if(!force && g_clFail>=3 && now-g_clLastSend<600) return;
   string body=""; int k=0;
   for(;k<g_clN && k<100;k++) body+=g_clQ[k]+"\n";
   g_clLastSend=now;
   if(ChienSend(body)){ int rest=g_clN-k; for(int i=0;i<rest;i++) g_clQ[i]=g_clQ[i+k]; g_clN=rest; g_clFail=0; }
   else g_clFail++;
}
void ChienSnapshot(){
   if(InpLogUrl=="") return;
   datetime now=TimeCurrent();
   if(g_clLastSnap!=0 && now-g_clLastSnap<InpLogSnapshotMin*60) return;
   g_clLastSnap=now;
   string pos=""; int n=PositionsTotal();
   for(int i=0;i<n;i++){ ulong tk=PositionGetTicket(i); if(tk==0 || !PositionSelectByTicket(tk)) continue;
      pos+=StringFormat("%s|%s|%.2f|%.5f|%.2f|%I64d|%s;",PositionGetString(POSITION_SYMBOL),(PositionGetInteger(POSITION_TYPE)==POSITION_TYPE_BUY?"buy":"sell"),
           PositionGetDouble(POSITION_VOLUME),PositionGetDouble(POSITION_PRICE_OPEN),PositionGetDouble(POSITION_PROFIT)+PositionGetDouble(POSITION_SWAP),
           PositionGetInteger(POSITION_MAGIC),PositionGetString(POSITION_COMMENT)); }
   ChienPush("SNAP",StringFormat("balance=%.2f equity=%.2f margin=%.2f free=%.2f positions=%d %s",
      AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY),AccountInfoDouble(ACCOUNT_MARGIN),AccountInfoDouble(ACCOUNT_MARGIN_FREE),n,pos));
}
void ChienDeals(){
   if(InpLogUrl=="") return;
   datetime now=TimeCurrent();
   if(!HistorySelect(now-7*86400,now+3600)) return;
   int n=HistoryDealsTotal(); ulong mx=g_clLastDealTk;
   for(int i=0;i<n;i++){ ulong d=HistoryDealGetTicket(i); if(d==0) continue;
      if(g_clLastDealTk==0){ if(d>mx) mx=d; continue; }
      if(d<=g_clLastDealTk) continue;
      if(d>mx) mx=d;
      long type=HistoryDealGetInteger(d,DEAL_TYPE); if(type!=DEAL_TYPE_BUY && type!=DEAL_TYPE_SELL) continue;
      long entry=HistoryDealGetInteger(d,DEAL_ENTRY); long reason=HistoryDealGetInteger(d,DEAL_REASON);
      string rs=(reason==DEAL_REASON_SL?"SL":reason==DEAL_REASON_TP?"TP":reason==DEAL_REASON_SO?"STOPOUT":reason==DEAL_REASON_EXPERT?"EXPERT":
                 reason==DEAL_REASON_CLIENT?"CLIENT":reason==DEAL_REASON_MOBILE?"MOBILE":reason==DEAL_REASON_WEB?"WEB":"OTHER");
      string en=(entry==DEAL_ENTRY_IN?"IN":entry==DEAL_ENTRY_OUT?"OUT":entry==DEAL_ENTRY_INOUT?"INOUT":"OUTBY");
      ChienPush("DEAL",StringFormat("deal=%I64u pos=%I64d %s %s %s vol=%.2f price=%.5f profit=%.2f comm=%.2f swap=%.2f magic=%I64d reason=%s time=%s comment=%s",
         d,HistoryDealGetInteger(d,DEAL_POSITION_ID),en,HistoryDealGetString(d,DEAL_SYMBOL),(type==DEAL_TYPE_BUY?"buy":"sell"),
         HistoryDealGetDouble(d,DEAL_VOLUME),HistoryDealGetDouble(d,DEAL_PRICE),HistoryDealGetDouble(d,DEAL_PROFIT),HistoryDealGetDouble(d,DEAL_COMMISSION),
         HistoryDealGetDouble(d,DEAL_SWAP),HistoryDealGetInteger(d,DEAL_MAGIC),rs,TimeToString((datetime)HistoryDealGetInteger(d,DEAL_TIME),TIME_DATE|TIME_SECONDS),
         HistoryDealGetString(d,DEAL_COMMENT)));
   }
   if(g_clLastDealTk==0) g_clLastDealTk=(mx==0?1:mx); else g_clLastDealTk=mx;
}
void ChienLogTimer(){ if(InpLogUrl=="") return; ChienDeals(); ChienSnapshot(); ChienFlush(false); }
void ChienLogInit(){
   g_clTag=MQLInfoString(MQL_PROGRAM_NAME)+" v"+CHIEN_EA_VERSION;
   if(InpLogUrl==""){ Print("[LOG] InpLogUrl が空 → VPS ログ送信なし(Q111)"); return; }
   ChienDeals();
   ChienPush("INIT",StringFormat("server=%s currency=%s balance=%.2f equity=%.2f build=%d",AccountInfoString(ACCOUNT_SERVER),AccountInfoString(ACCOUNT_CURRENCY),
      AccountInfoDouble(ACCOUNT_BALANCE),AccountInfoDouble(ACCOUNT_EQUITY),(int)TerminalInfoInteger(TERMINAL_BUILD)));
   g_clLastSnap=0; ChienSnapshot(); ChienFlush(true);
   Print("[LOG] VPS ログ送信 有効(Q111) → ",InpLogUrl);
}
void ChienLogDeinit(){ if(InpLogUrl=="") return; ChienPush("DEINIT",StringFormat("reason=%d",UninitializeReason())); ChienFlush(true); }
//================================================================== Q111 ここまで


input bool   InpAcknowledgeBet  = true;   // 本トラック=直近過剰適合の明示ベット(docs/174)を承認

input group "=== 構成(銘柄:重み CSV。既定=凍結値のJP225除外・再正規化) ==="
input string InpMonLegs  = "GBPJPY:1.0"; // v1.23: GBPJPY だけ(× InpMult 3.222 = いまの GBPJPY 0.8055 の 4 倍・docs/569)。v1.22 まで = "GBPJPY:0.537,AUDJPY:0.463,US30:0.125,JP225:0.125"。 Mon: 月曜o2o LONG(FX=Mon2 / 指数=US30・JP225。v1.22: NAS100・US500 から差し替え・docs/470。解決できない指数は InpIdxFallback で代用)
input string InpV4Legs   = "";                          // v4: G構成では空(5年−0.7%・docs/290)
input string InpHoldLegs = "";                          // Hold: Instant版は空(JP225除外, docs/176 §7.8.2)
input double InpMult     = 3.222;  // v1.23: GBPJPY だけ × 3.222(v1.22 の GBPJPY 0.537 × 1.5 の 4 倍)。 | v1.22 まで: リスク倍率(v1.21: 2.0 → 1.5。Σw=1.25 → グロス 1.875x = 円クロス 1.5 + 指数 0.375。docs/241 §1ba: 停止線込みで 10 年存続 22 → 72%(+10% を残す場合)。 | v1.20: 4.0 → 2.0。Σw=1.25 → グロス 2.5x = 円クロス 2.0 + 指数 0.5。docs/448: 5.0x・縮小なしは 1 年存続 24%)

input group "=== 有効期限(直近特化=賞味期限つき。docs/174停止規則) ==="
input datetime InpExpiry = D'2027.03.31 23:59';   // v1.23: 2026.12.31 → 2027.03.31  // 期限後は新規停止(四半期レビューで更新・docs/299)

input group "=== 口座/基準残高 ==="
input double InpInitialBalance   = 20000.0; // 固定(docs/241 §1d: 自動取得は誤基準の事故あり)
input bool   InpBaselineReset    = false; // 基準残高とHWMを取り直す時のみtrue(1回だけ・戻すこと)

input group "=== トレーリングDDガード(FN Instant: フロア=min(HWM-6%x初期,建値)) ==="
input double InpTrailWidthPct    = 6.0;   // FN InstantトレーリングMLL幅%(docs/154/161)
input double InpTrailArmBufPct   = 2.0;   // FNフロア+この%で新規停止(回復で自動再開)
input double InpTrailHaltBufPct  = 1.0;   // FNフロア+この%で全決済+恒久停止
input double InpHwmOverride      = 0.0;   // 0=自動 / FNダッシュボードの実HWM(balance)を入力(PD稼働期の高値引継ぎ)

input group "=== v1.44 balance基準日次ガード(規則は無いが搭載=内部規律) ==="
input double InpBalGuardPct      = 4.0;   // equity≤日開始balance−この%で全決済+当日停止(0=無効)
input int    InpBalGuardMaxMonth = 2;     // 月内発動上限(超過は月末まで新規停止)
input double InpDailyStopPct     = 4.0;   // 日次equity−この%で当日新規停止(内部規律)

input group "=== 利益ロック(Instantは目標なし=既定OFF) ==="
input bool   InpProfitLockEnable = false; // Instantでは使わない(残す: 任意の利確ラインとして)
input double InpLockArmPct    = 9.9;
input double InpLockClosePct  = 10.05;
input double InpProfitStopPct = 0.0;      // 0=無効
input double InpNotifyStepPct = 10.0;     // +この%到達で通知(スケールアップ=累計出金10%+出金1回)

input group "=== プッシュ通知(docs/112) ==="
input bool   InpNotifyEnable     = true;
input bool   InpNotifyEntries    = true;
input double InpNotifyDayWarnPct = 3.0;   // 日次−この%で警告

input group "=== Mon レッグ設定(月曜マルチショット・docs/09系パリティ) ==="
input string InpMonHoursUTC   = "4,6,8,10";
input int    InpMonEntryMinute = 12;     // 各ショットを hh:12 に建てる(24h 後の決済も hh:12)。FN の指標窓(毎正時・30 分 ±5 分)を避ける(docs/310)
input int    InpMonHoldHours  = 24;
input int    InpAtrPeriodH1   = 24;
input double InpCatastropheATR= 3.0;    // 災害SL=3.0×ATR(H1)。2026-09-27 ユーザー決定 docs/313 §5 B 案(2.5 → 3.0: 発動 34→27%・5 年 +0.5pt・最悪日 −0.3pt)
input double InpMinStopPips   = 10.0;
input double InpMaxSpreadPips = 3.0;
input string InpMonSpreadCaps = "GBPJPY:2.9,AUDJPY:2.9"; // FXペア別上限(edge20 §3)
input double InpIdxMaxSpreadBps = 3.0;   // 指数レッグのスプレッド上限(bps。NAS100≈1, US500≈1)
input int    InpIdxEntryOffsetMin = 8;    // 指数レッグ: 米国現物寄り(13:30夏/14:30冬 UTC)からの遅延分。8 = 13:30 と 13:45 の指標窓(±5 分・FN News Profit Split)を避ける
input int    InpIdxEntryWindowMin = 60;   // 指数レッグ: 建て試行の窓(分)。窓内で30秒毎に再試行
input string InpMonSkipDates  = "2027.01.18,2027.02.15,2027.05.31,2027.07.05,2027.09.06"; // Mon を建てない日(UTC)。既定=NYSE 休場の月曜 2027 年分(指数レッグのみ・docs/304 Q56: 研究は休場日に建てない)。2026 年の残りに該当日なし。2028 年分は要追記
input bool   InpMonSkipIdxOnly = true;   // true=スキップ日は指数レッグのみ見送り / false=Mon 全レッグ見送り

input group "=== v4 レッグ設定(日足k≥4合議) ==="
input int    InpV4_RSI       = 14;
input double InpV4_RSIlo     = 35.0;
input double InpV4_RSIhi     = 65.0;
input int    InpV4_BBwin     = 20;
input double InpV4_BBz       = 1.5;
input int    InpV4_streak    = 3;
input double InpV4_dayMovePct= 0.5;
input int    InpV4_ATR       = 14;
input double InpV4_SLatr     = 1.5;
input double InpV4_RR        = 1.2;
input int    InpV4_MaxHoldDays= 8;
input bool   InpV4AllowShort = true;

input group "=== Hold レッグ設定(Instant版は既定OFF) ==="
input bool   InpHoldEnable    = false;  // ⚠trueにする前にdocs/176 §7.8.2(FN100k季節との接触)を確認
input double InpHoldCatSLPct  = 15.0;
input double InpHoldMaxSpreadPts = 3000.0;

input group "=== 防御フィルタ(docs/148) ==="
input bool   InpHolidayFilterEnable = true; // 12/20〜1/3は新規停止
input string InpJpHolidayMondays = "2026.10.12,2026.11.02,2026.11.23,2027.01.11,2027.02.22,2027.03.22,2027.05.03,2027.07.19,2027.09.20,2027.10.11,2027.11.22"; // 日本の祝日月曜 + 翌火曜が祝日の月曜(UTC 日付)。JPY を含む Mon を建てない(docs/303 Q53・docs/304 Q56)。2028 年分は要追記
input string InpBojTuesdays = "";   // 日銀 金融政策決定会合の結果公表日のうち火曜のもの(UTC 日付・"2028.xx.xx,..." 形式)。前日(月曜)の円クロス Mon ショットを同日 InpBojExitHourUtc 時 UTC に手仕舞い(docs/412 Q175・2026-11-09 切替)。日銀公表の 2026-12〜2027-12 の決定日に火曜は無いため空 = 無効。2028 年日程の公表時(2027 年 6 月頃)に追記
input int    InpBojExitHourUtc = 20;  // 同上の手仕舞い時刻(UTC)。0 以下で無効
input bool   InpJpHolidayJpyOnly = true;   // true=JPY を含む Mon レッグのみ見送り / false=Mon 全レッグ
input string InpAuNzHolidayMondays = "2026.10.05,2026.10.26,2026.12.28,2027.01.04,2027.02.08,2027.03.29,2027.04.26,2027.06.07,2027.06.14,2027.10.04,2027.10.25,2027.12.27"; // 豪(NSW)・NZ の祝日月曜(UTC 日付)。AUD/NZD を含む Mon レッグを建てない(docs/304 Q56: 該当日は平均 −2.7 bps)。2028 年分は要追記

input group "=== SL リスク合計上限(FN Risk Limit 3%・docs/241 §1ao) ==="
input double InpTotalMaxOpenRiskPct = 2.4;    // 口座内の全建玉(他 EA・手動も含む)の SL までの損失合計が初期残高のこの%に収まるよう新規ロットを縮小。最小ロットでも超えるなら見送り(0=無効)
input bool   InpRiskCountFloatProfit = false; // false=建値→SL で数える(FN の算定と一致: 11/9 ダッシュボード 5.29% / 建値→SL 実測 5.24%・docs/241 §1ao)。true=含み益のある玉を「現在値→SL」で数える保守側

input group "=== v1.20 月曜レグの 2 つの縮小(docs/436・437・448) ==="
input double InpSma200StrongFactor = 0.5;   // 月曜の円クロスで、直近の確定日足の終値が 200 日単純移動平均以上の通貨は数量 × この値(下にいる通貨は 1.0)。1.0 = 無効。日足が 200 本取れない時は 1.0
input double InpBufShrinkMin = 0.5;         // 月曜レグ(円クロス・指数)の数量 × clamp(余裕 ÷ トレーリング幅, この下限, 1)。余裕 = (有効証拠金 − FN フロア)÷ 基準残高。その日の最初の判定時に 1 回決める。0 = 無効

input group "=== 共通 ==="
input double InpMinLot = 0.01;
input double InpMaxLot = 50.0;
input long   InpMagicBase = 943200;  // Mon=+1/v4=+2/Hold=+3 (Prop版943100/旧PD 761230と区別)
input int    InpSlippagePoints = 30;
input bool   InpVerboseLog = true;

//==================================================================
CTrade        trade;
CPositionInfo posinfo;

#define MAXLEG 8
string  g_monSym[MAXLEG];  double g_monW[MAXLEG];  int g_nMon=0;
datetime g_bufDay=0; double g_bufF=1.0;            // v1.20 余裕比例の縮小: 日付(UTC)と当日の倍率
datetime g_smaDay[MAXLEG]; double g_smaF[MAXLEG];  // v1.20 200 日線による縮小: 通貨ごとの日付(UTC)と当日の倍率
string  g_v4Sym[MAXLEG];   double g_v4W[MAXLEG];   int g_nV4=0;
string  g_holdSym[MAXLEG]; double g_holdW[MAXLEG]; int g_nHold=0;
int     g_monHours[]; int g_atrH1[MAXLEG]; int g_atrD1[MAXLEG]; int g_rsiD1[MAXLEG];
datetime g_lastShotMon[MAXLEG*8];
datetime g_lastV4Bar[MAXLEG];
datetime g_lastHoldTry[MAXLEG];
double   g_initBal=0.0;
double   g_hwm=0.0;            // equity最高値(トレーリングDD基準・端末保存・FNのbalance-HWMより保守側)
bool     g_trailArmed=false;   // トレーリングDD: 新規停止中
string   g_gvHwm="";
double   g_dayStartEq=0.0, g_dayStartBal=0.0;
datetime g_curDay=0, g_balBlockDay=0;
int      g_balFireMonth=-1, g_balFires=0;
bool     g_balMonthHalt=false;
bool     g_halted=false, g_dayBlocked=false, g_passLocked=false, g_expired=false;
bool     g_ntfStep=false;
string   g_ntfBuf=""; bool g_ntfArm=false; datetime g_ntfWarnDay=0;
string   g_gvName="";
long     g_mMon=0, g_mV4=0, g_mHold=0;
string   g_sizeWarned="";

//==================================================================
string ResolveSymbol(string want)
{
   string suf[]={"",".pi",".raw",".ecn",".stp",".pro",".cash",".r",".c",".m","m",".spot","-cash",".sd","+",".i","_SB","_raw",".a",".z"};
   string bases[]; ArrayResize(bases,40); int nb=0;
   bases[nb++]=want;
   string U=want; StringToUpper(U);
   if(StringFind(U,"SPX")>=0 || StringFind(U,"US500")>=0 || StringFind(U,"500")==0){
      bases[nb++]="US500"; bases[nb++]="SPX500"; bases[nb++]="SP500"; bases[nb++]="USA500"; bases[nb++]="US500Cash"; bases[nb++]="SPX"; }
   else if(StringFind(U,"NAS")>=0 || StringFind(U,"USTEC")>=0 || StringFind(U,"NDX")>=0 || StringFind(U,"US100")>=0){
      bases[nb++]="NAS100"; bases[nb++]="USTEC"; bases[nb++]="US100"; bases[nb++]="NDX100"; bases[nb++]="USTECH"; bases[nb++]="NDX"; }
   else if(StringFind(U,"US30")>=0 || StringFind(U,"DJ30")>=0 || StringFind(U,"WS30")>=0 || StringFind(U,"DJI")>=0 || StringFind(U,"DOW30")>=0){   // v1.22(「DJ」だけの判定は AUDJPY に当たるので使わない)
      bases[nb++]="US30"; bases[nb++]="DJ30"; bases[nb++]="WS30"; bases[nb++]="DJI30"; bases[nb++]="USA30"; bases[nb++]="US30Cash"; bases[nb++]="DOW30"; bases[nb++]="DJIA"; }
   else if(StringFind(U,"JP225")>=0 || StringFind(U,"JPN")>=0 || StringFind(U,"NIK")>=0){
      bases[nb++]="JP225"; bases[nb++]="JPN225"; bases[nb++]="NIKKEI225"; bases[nb++]="JP225Cash"; bases[nb++]="NI225"; bases[nb++]="JPN225.cash"; }
   ArrayResize(bases,nb);
   for(int b=0;b<nb;b++)
      for(int s=0;s<ArraySize(suf);s++){
         string cand=bases[b]+suf[s];
         if(SymbolSelect(cand,true)) return cand;
      }
   // v1.45(docs/173): 全銘柄走査フォールバック(接尾辞/接頭辞の自動吸収)
   {
      int total=SymbolsTotal(false);
      string bestName="";
      for(int i=0;i<total;i++){
         string nm=SymbolName(i,false);
         string UN=nm; StringToUpper(UN);
         for(int b=0;b<nb;b++){
            string UB=bases[b]; StringToUpper(UB);
            int pos=StringFind(UN,UB);
            if(pos<0) continue;
            if(pos>0){
               ushort c=StringGetCharacter(UN,pos-1);
               if(!(c=='.'||c=='_'||c=='-'||c=='#'||c=='@')) continue;
            }
            if(bestName=="" || StringLen(nm)<StringLen(bestName)) bestName=nm;
         }
      }
      if(bestName!="" && SymbolSelect(bestName,true)){
         ChienLog(StringFormat("[SYM] '%s' → '%s' (全銘柄走査で解決)",want,bestName));
         return bestName;
      }
   }
   return "";
}

// "SYM:w,SYM:w" をパースし銘柄解決
int ParseLegs(string csv, string &syms[], double &ws[], string label)
{
   string parts[]; int n=StringSplit(csv,',',parts); int k=0;
   for(int i=0;i<n && k<MAXLEG;i++){
      string kv[]; if(StringSplit(parts[i],':',kv)!=2) continue;
      string s=kv[0]; StringTrimLeft(s); StringTrimRight(s);
      double w=StringToDouble(kv[1]);
      if(StringLen(s)==0 || w<=0) continue;
      string r=ResolveSymbol(s);
      if(r==""){ ChienLog(StringFormat("⚠ %s: 銘柄'%s'を解決できず→スキップ(重みは配分から欠落=サイズ縮小側)",label,s)); continue; }
      if(r!=s) ChienLog(StringFormat("[銘柄解決] %s %s → %s",label,s,r));
      syms[k]=r; ws[k]=w; k++;
   }
   return k;
}
int SplitHours(string csv, int &arr[])
{
   string p[]; int k=StringSplit(csv,',',p); int m=0; ArrayResize(arr,k);
   for(int i=0;i<k;i++){ string s=p[i]; StringTrimLeft(s); StringTrimRight(s);
      if(StringLen(s)==0) continue; int h=(int)StringToInteger(s);
      if(h>=0&&h<=23){ arr[m]=h; m++; } }
   ArrayResize(arr,m); return m;
}
// v1.10: 指数CFD(桁数≤3・非JPY)は 1pip=1ポイント。FXは従来通り。
double PipOf(string s){
   if(StringFind(s,"JPY")>=0) return 0.01;
   int dg=(int)SymbolInfoInteger(s,SYMBOL_DIGITS);
   if(dg>=4) return 0.0001;
   return 1.0;
}
bool IsIdx(string s){ return (PipOf(s)>=1.0); }
double SpreadBps(string s){
   double a=SymbolInfoDouble(s,SYMBOL_ASK), b=SymbolInfoDouble(s,SYMBOL_BID);
   if(a<=0||b<=0) return 1e9;
   return (a-b)/((a+b)/2.0)*1e4;
}
bool MonSkipDate(datetime utc, bool idx){
   if(StringLen(InpMonSkipDates)==0) return false;
   if(InpMonSkipIdxOnly && !idx) return false;
   MqlDateTime u; TimeToStruct(utc,u);
   string today=StringFormat("%04d.%02d.%02d",u.year,u.mon,u.day);
   return (StringFind(InpMonSkipDates,today)>=0);
}
// v1.10: 米国夏時間(3月第2日曜〜11月第1日曜)。指数 Mon の研究定義(docs/298 mon_cell)は
//   米国現物の寄り(9:30 ET)→翌日寄り o2o のため、指数レッグは 13:30(夏)/14:30(冬) UTC から建てる。
bool UsDst(datetime utc){
   MqlDateTime u; TimeToStruct(utc,u);
   if(u.mon>=4 && u.mon<=10) return true;
   if(u.mon==3)  return (u.day-u.day_of_week>=8);   // 直近の日曜が 8 日以降=第2日曜を過ぎた
   if(u.mon==11) return (u.day-u.day_of_week<1);    // 11月の日曜をまだ跨いでいない
   return false;
}
bool IdxEntryWindow(datetime utc){
   int mod=(int)(utc%86400)/60;                     // UTC 分
   int openMin=(UsDst(utc)? 13*60+30 : 14*60+30)+InpIdxEntryOffsetMin;
   return (mod>=openMin && mod<openMin+InpIdxEntryWindowMin);
}

//--- v1.32(docs/153): サイズ二重チェック(tick値経路 vs 損益計算経路の保守側)
double MoneyPerUnit(string sym)
{
   double tv=SymbolInfoDouble(sym,SYMBOL_TRADE_TICK_VALUE);
   double ts=SymbolInfoDouble(sym,SYMBOL_TRADE_TICK_SIZE);
   double a=(tv>0&&ts>0)? tv/ts : 0.0;
   double p=SymbolInfoDouble(sym,SYMBOL_ASK);
   double b=0.0, prof=0.0, d=p*0.001;
   if(p>0 && d>0 && OrderCalcProfit(ORDER_TYPE_BUY,sym,1.0,p,p+d,prof) && prof>0) b=prof/d;
   double m=MathMax(a,b);
   if(a>0&&b>0){ double r=(a>b? a/b:b/a);
      if(r>1.5 && StringFind(g_sizeWarned,sym)<0){ g_sizeWarned+=sym+";";
         ChienLog(StringFormat("⚠[SIZE SANITY %s] tick値経路 $%.2f vs 損益経路 $%.2f (乖離%.1f倍) → 保守側を採用しロット縮小",sym,a,b,r)); } }
   return m;
}

// 想定元本ベースのロット(研究セルとのパリティ: 研究のリターン=価格変化率×重み×倍率)
double LotsForNotional(string sym, double notionalMoney)
{
   if(notionalMoney<=0) return 0.0;
   double mpu=MoneyPerUnit(sym); if(mpu<=0) return 0.0;
   double px=SymbolInfoDouble(sym,SYMBOL_ASK); if(px<=0) return 0.0;
   double perLot=mpu*px; if(perLot<=0) return 0.0;
   double lots=notionalMoney/perLot;
   double step=SymbolInfoDouble(sym,SYMBOL_VOLUME_STEP);
   double vmin=SymbolInfoDouble(sym,SYMBOL_VOLUME_MIN);
   double vmax=SymbolInfoDouble(sym,SYMBOL_VOLUME_MAX);
   if(step>0) lots=MathFloor(lots/step)*step;
   lots=MathMin(lots,MathMin(InpMaxLot,vmax));
   if(lots<MathMax(InpMinLot,vmin)) return 0.0;
   return lots;
}

int CountPos(string sym, long magic){
   int n=0;
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Symbol()==sym && posinfo.Magic()==magic) n++; }
   return n;
}
bool IsMine(long m){ return (m==g_mMon||m==g_mV4||m==g_mHold); }
void CloseAllMine(string why){
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(IsMine(posinfo.Magic())) trade.PositionClose(tk); }
   if(InpVerboseLog) ChienLog(StringFormat("[CLOSE ALL %s]",why));
}

void Notify(string s){ if(!InpNotifyEnable) return; if(g_ntfBuf!="") g_ntfBuf+=" | "; g_ntfBuf+=s; }
void FlushNotify(){
   if(g_ntfBuf=="") return;
   string msg="[RFI] "+g_ntfBuf;
   if(StringLen(msg)>250) msg=StringSubstr(msg,0,247)+"...";
   if(!MQLInfoInteger(MQL_TESTER)){
      if(!SendNotification(msg))
         ChienLog(StringFormat("[NOTIFY失敗 err=%d] %s",GetLastError(),msg)); }
   ChienLog("[NOTIFY] ",msg); g_ntfBuf="";
}
bool HolidayBlocked(datetime utc){
   if(!InpHolidayFilterEnable) return false;
   MqlDateTime t; TimeToStruct(utc,t);
   return ((t.mon==12 && t.day>=20) || (t.mon==1 && t.day<=3));
}
bool JpHolidayMonday(datetime utc, string sym){   // docs/303 Q53: 東京休場の月曜は建てない
   if(StringLen(InpJpHolidayMondays)==0) return false;
   MqlDateTime u; TimeToStruct(utc,u);
   string today=StringFormat("%04d.%02d.%02d",u.year,u.mon,u.day);
   if((StringFind(sym,"AUD")>=0||StringFind(sym,"NZD")>=0) && StringLen(InpAuNzHolidayMondays)>0 && StringFind(InpAuNzHolidayMondays,today)>=0) return true;   // docs/304 Q56
   if(InpJpHolidayJpyOnly && StringFind(sym,"JPY")<0) return false;
   return (StringFind(InpJpHolidayMondays,today)>=0);
}
double SpreadCapFor(string sym){
   if(StringLen(InpMonSpreadCaps)==0) return InpMaxSpreadPips;
   string S=sym; StringToUpper(S);
   string parts[]; int n=StringSplit(InpMonSpreadCaps,',',parts);
   for(int i=0;i<n;i++){
      string kv[]; if(StringSplit(parts[i],':',kv)!=2) continue;
      string k=kv[0]; StringTrimLeft(k); StringTrimRight(k); StringToUpper(k);
      if(StringLen(k)>0 && StringFind(S,k)>=0) return StringToDouble(kv[1]); }
   return InpMaxSpreadPips;
}

//==================================================================
//==================================================================
// v1.22(docs/471 Q232・docs/472 Q233・docs/473 Q234・2026-11-16 ユーザー「切替 InstantとFintokei3口座」): 月曜の円クロスの決済を前金曜の VIX で切り替える。
// 前金曜の VIX(CBOE の日次 CSV: DATE,OPEN,HIGH,LOW,CLOSE・MM/DD/YYYY)の終値が InpVixExitThreshold 以下の週は、月曜に建てた円クロスを同日 InpVixExitHourUtc:InpVixExitMinute(UTC)に決済する。
// 超の週と、取得できない週(許可 URL 未登録 err 4014・通信失敗・古いデータ)は従来どおり InpMonHoldHours 時間後に決済する。数量・損切り・ガードは変えない。
// 事前準備: ツール→オプション→エキスパート「WebRequest を許可する URL」に https://cdn-api.cboe.com を追加(未登録でも取引は従来どおり続く)。
//==================================================================
input group "=== v1.22 月曜の円クロスの決済を VIX で切り替える(docs/471・472・473) ==="
input bool   InpVixExitEnable    = true;    // true = 前金曜の VIX が下の値以下の週は、月曜の円クロスを同日の下の時刻(UTC)に決済。false = 常に従来どおり
input string InpVixUrl           = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"; // 許可 URL に https://cdn-api.cboe.com を追加
input double InpVixExitThreshold = 25.0;    // この値「以下」の週は早く決済(超の週は従来どおり)
input int    InpVixExitHourUtc   = 20;      // 早く決済する時刻(UTC・時)。0 以下で無効
input int    InpVixExitMinute    = 12;      // 同(分)
input int    InpVixExitWindowMin = 40;      // 上の時刻からこの分数の間だけ決済を試みる(過ぎたら従来どおり)。日付の切り替わり前後のスプレッド拡大を避ける
input int    InpVixMaxAgeDays    = 4;       // 最新行の日付が当該月曜から何日以内なら有効か(前金曜 = 3 日)
input int    InpVixTimeoutMs     = 8000;    // WebRequest タイムアウト(ms)
datetime g_vixWeek=0; int g_vixState=0; int g_vixTries=0; datetime g_vixLastTry=0; double g_vixVal=0.0;   // 週キー(月曜 00:00 UTC)・状態 0=未取得 1=以下(早く決済) 2=超または無効(従来どおり)
//--- 戻り値: 1 = VIX がしきい値以下(早く決済)/ 2 = 超、または古い・不足(従来どおり)/ 0 = まだ取得できていない(従来どおり扱い)
int VixWeekState(datetime monday, datetime utc)
{
   if(!InpVixExitEnable || StringLen(InpVixUrl)==0 || InpVixExitHourUtc<=0) return 0;
   if(g_vixWeek!=monday){ g_vixWeek=monday; g_vixState=0; g_vixTries=0; g_vixLastTry=0; g_vixVal=0.0; }
   if(g_vixState!=0) return g_vixState;
   datetime due=monday+InpVixExitHourUtc*3600+InpVixExitMinute*60;
   int cap=(utc>=due-1800 ? 8 : 4);                        // 朝に 4 回まで、決済時刻の 30 分前からさらに 4 回まで(10 分間隔)
   if(g_vixTries>=cap || (g_vixLastTry>0 && utc-g_vixLastTry<600)) return 0;
   g_vixTries++; g_vixLastTry=utc;
   char data[]; char res[]; string rh;
   ResetLastError();
   int code=WebRequest("GET",InpVixUrl,"",InpVixTimeoutMs,data,res,rh);
   if(code!=200){ int err=GetLastError();
      ChienLog(StringFormat("[VIX EXIT] 取得失敗 code=%d err=%d(%s)→ 取得できるまでは従来どおり %d 時間後に決済(試行 %d)",code,err,(err==4014?"WebRequest 不許可: 許可 URL に https://cdn-api.cboe.com を追加":"通信/応答"),InpMonHoldHours,g_vixTries));
      return 0; }
   string body=CharArrayToString(res,0,WHOLE_ARRAY,CP_UTF8); string lines[]; int n=StringSplit(body,'\n',lines);
   datetime bestD=0; double bestV=0.0;
   for(int i=n-1;i>=1;i--){ string ln=lines[i]; StringTrimRight(ln); StringTrimLeft(ln); if(StringLen(ln)<10) continue;
      string parts[]; if(StringSplit(ln,',',parts)<5) continue; string dp[]; if(StringSplit(parts[0],'/',dp)!=3) continue;
      datetime d=StringToTime(StringFormat("%s.%s.%s",dp[2],dp[0],dp[1])); double v=StringToDouble(parts[4]); if(d<=0||v<=0) continue;
      if(d<monday){ bestD=d; bestV=v; break; } }                // 当該月曜より前の最新行(前金曜)
   if(bestD==0 || (monday-bestD)>(datetime)(InpVixMaxAgeDays*86400)){
      ChienLog(StringFormat("[VIX EXIT] 最新行 %s が古い/無い(行数 %d)→ 今週は従来どおり %d 時間後に決済",(bestD>0?TimeToString(bestD,TIME_DATE):"-"),n,InpMonHoldHours)); g_vixState=2; return 2; }
   g_vixVal=bestV; g_vixState=(bestV<=InpVixExitThreshold ? 1 : 2);
   if(g_vixState==1) ChienLog(StringFormat("[VIX EXIT] %s VIX=%.2f ≤ %.1f → 今週の月曜の円クロスは同日 %02d:%02d UTC に決済(docs/472)",TimeToString(bestD,TIME_DATE),bestV,InpVixExitThreshold,InpVixExitHourUtc,InpVixExitMinute));
   else              ChienLog(StringFormat("[VIX EXIT] %s VIX=%.2f > %.1f → 今週は従来どおり %d 時間後に決済(docs/472)",TimeToString(bestD,TIME_DATE),bestV,InpVixExitThreshold,InpMonHoldHours));
   return g_vixState;
}
//--- 月曜(UTC)に建てた円クロスの Mon 玉が、VIX による早い決済の時刻に達したか
bool VixExitDue(datetime openedSrv, string sym)
{
   if(!InpVixExitEnable || InpVixExitHourUtc<=0) return false;
   if(StringFind(sym,"JPY")<0) return false;
   int off=(int)(TimeCurrent()-TimeGMT()); datetime openedUtc=openedSrv-off;
   MqlDateTime o; TimeToStruct(openedUtc,o); if(o.day_of_week!=1) return false;
   datetime day0=openedUtc-(openedUtc%86400); datetime now=TimeGMT();
   datetime due=day0+InpVixExitHourUtc*3600+InpVixExitMinute*60;
   if(now<due || now>=due+InpVixExitWindowMin*60) return false;
   return (VixWeekState(day0,now)==1);
}
//==================================================================
// v1.22(docs/470 Q231・docs/473 Q234): 月曜の指数レグを US30・JP225 に差し替え、200 日線で数量と決済を切り替える。
// InpIdxStateLegs の名前で解決した指数レグは、直近の確定日足の終値が 200 日線以上なら 数量 × InpIdxSma200StrongFactor・同日 InpIdxStateExitHourUtc 時(UTC)に決済。線より下なら 1.0 倍・従来どおり 24 時間後。
// 銘柄を解決できないときは InpIdxFallback の従来の指数(常時 1.0 倍・24 時間)で代用する。
//==================================================================
input group "=== v1.22 月曜の指数レグ: 200 日線で数量と決済を切り替える(docs/470) ==="
input string InpIdxStateLegs          = "US30,JP225";               // この名前で解決した指数レグに適用(空 = 無効)
input double InpIdxSma200StrongFactor = 0.5;                        // 200 日線以上のとき数量 × この値(1.0 = 数量は変えない)
input int    InpIdxStateExitHourUtc   = 20;                         // 200 日線以上のとき同日この時刻(UTC)に決済(分・窓は InpVixExitMinute / InpVixExitWindowMin を共用)。0 以下で無効
input string InpIdxFallback           = "US30:NAS100,JP225:US500";  // 左の銘柄を解決できないとき右で代用(代用したレグは常時 1.0 倍・24 時間 = v1.21 と同じ)
input string InpIdxSpreadCaps         = "JP225:4.0,JPN225:4.0,NI225:4.0,NIKKEI:4.0"; // 指数の銘柄別スプレッド上限(bps)。無い銘柄は InpIdxMaxSpreadBps
bool g_monIdxState[MAXLEG]; int g_smaSt[MAXLEG];   // 指数レグのうち状態で切り替える対象か / その日の 200 日線の状態(1 = 線以上・0 = 下・-1 = 不明)
double IdxSpreadCapFor(string sym){
   if(StringLen(InpIdxSpreadCaps)==0) return InpIdxMaxSpreadBps;
   string S=sym; StringToUpper(S);
   string parts[]; int n=StringSplit(InpIdxSpreadCaps,',',parts);
   for(int i=0;i<n;i++){
      string kv[]; if(StringSplit(parts[i],':',kv)!=2) continue;
      string k=kv[0]; StringTrimLeft(k); StringTrimRight(k); StringToUpper(k);
      if(StringLen(k)>0 && StringFind(S,k)>=0) return StringToDouble(kv[1]); }
   return InpIdxMaxSpreadBps;
}
//--- InpMonLegs のうち解決できない指数を InpIdxFallback の銘柄に置き換えた CSV を返す
string ApplyIdxFallback(string csv)
{
   if(StringLen(InpIdxFallback)==0) return csv;
   string parts[]; int n=StringSplit(csv,',',parts); string out="";
   string fb[]; int m=StringSplit(InpIdxFallback,',',fb);
   for(int i=0;i<n;i++){
      string item=parts[i]; string kv[];
      if(StringSplit(parts[i],':',kv)==2){
         string s=kv[0]; StringTrimLeft(s); StringTrimRight(s);
         for(int j=0;j<m;j++){ string ab[]; if(StringSplit(fb[j],':',ab)!=2) continue;
            string a=ab[0]; StringTrimLeft(a); StringTrimRight(a); string b=ab[1]; StringTrimLeft(b); StringTrimRight(b);
            if(a==s && ResolveSymbol(s)==""){
               ChienLog(StringFormat("⚠[IDX FALLBACK] '%s' を解決できず → 従来の '%s'(常時 1.0 倍・24 時間)で代用。FN の銘柄名を確認して InpMonLegs を直すこと(docs/470)",s,b));
               item=b+":"+kv[1]; break; } }
      }
      if(i>0) out+=",";
      out+=item;
   }
   return out;
}
//--- その日(UTC)の 200 日線の状態。1 = 線以上 / 0 = 線より下 / -1 = 日足不足。銘柄ごとに当日 1 回だけ判定して固定(数量の倍率 g_smaF も同時に決める)。
int Sma200Above(int s, string sym, datetime utc)
{
   if(s<0 || s>=MAXLEG) return -1;
   datetime day=utc-(utc%86400);
   if(g_smaDay[s]==day) return g_smaSt[s];
   double last=0.0, sma=0.0;
   if(!Sma200State(sym,last,sma)){ ChienLog(StringFormat("⚠[SMA200] %s 日足が 200 本取れず → 今回は x1.00・決済も従来どおり",sym)); return -1; }
   int st=(last<sma ? 0 : 1); bool jpy=(StringFind(sym,"JPY")>=0);
   double f=(st==0 ? 1.0 : (jpy ? InpSma200StrongFactor : InpIdxSma200StrongFactor));
   if(f>=1.0 || f<0.0) f=1.0;
   g_smaDay[s]=day; g_smaSt[s]=st; g_smaF[s]=f;
   ChienLog(StringFormat("[SMA200] %s 前日終値=%.3f SMA200=%.3f → 200 日線の%s・月曜の数量 x%.2f%s(docs/436・470)",sym,last,sma,(st==0?"下":"上"),f,((!jpy && st==1 && InpIdxStateExitHourUtc>0)?StringFormat("・同日 %02d:%02d UTC に決済",InpIdxStateExitHourUtc,InpVixExitMinute):"")));
   return st;
}
//--- 月曜(UTC)に建てた指数の Mon 玉(状態で切り替える対象)が、200 日線以上のときの早い決済の時刻に達したか
bool IdxStateExitDue(datetime openedSrv, string sym)
{
   if(InpIdxStateExitHourUtc<=0) return false;
   int s=-1; for(int i=0;i<g_nMon;i++) if(g_monSym[i]==sym && g_monIdxState[i]){ s=i; break; }
   if(s<0) return false;
   int off=(int)(TimeCurrent()-TimeGMT()); datetime openedUtc=openedSrv-off;
   MqlDateTime o; TimeToStruct(openedUtc,o); if(o.day_of_week!=1) return false;
   datetime day0=openedUtc-(openedUtc%86400); datetime now=TimeGMT();
   datetime due=day0+InpIdxStateExitHourUtc*3600+InpVixExitMinute*60;
   if(now<due || now>=due+InpVixExitWindowMin*60) return false;
   return (Sma200Above(s,sym,now)==1);
}

//==================================================================
// v1.24(docs/574 Q333・docs/575 Q334): 休む規則 R4。
// 月曜の円クロスごとに、対象の月曜より前の直近 InpPauseWeeks 週の「建てていたら」の成績(紙の成績)を 1 時間足から数え、合計が 0 以下なら休む。
// 紙の成績の作り(試算 research/queue/q331_fx_hist15.py の shots と同じ): 月曜 InpMonHoursUTC の各時刻(UTC・hh:00)の足の始値で買い、
//   損切り = InpCatastropheATR × 直前 24 本の(高値 − 安値)の平均(下限 InpMinStopPips)、決済 = 前金曜の VIX ≤ InpVixExitThreshold なら同日 InpVixExitHourUtc 時・超なら InpMonHoldHours 時間後の足の始値、
//   コスト = 往復 InpPauseCostPips、週の値 = 4 本の合計 ÷ 本数の設定、× 200 日線の係数(月曜より前の最後の確定日足の終値 ≥ 200 日平均なら InpSma200StrongFactor)。
// 取得できない・履歴が足りない間は「建てる」(従来どおり)。InpPauseEnforce = false は観察だけ(ログのみ)。
input group "=== v1.24 休む規則 R4(直近 52 週の紙の成績が 0 以下なら月曜の円クロスを休む・docs/574・575) ==="
input bool   InpPauseEnable    = true;    // true = 計算して [INIT Pause] のログに出す
input bool   InpPauseEnforce   = true;    // v1.25: false → true(適用)。 true = 「休む」の判定のとき月曜の円クロスを建てない / false = 観察だけ(取引は従来どおり)
input int    InpPauseWeeks     = 52;      // 数える週数
input int    InpPauseMinWeeks  = 13;      // これより少ない週数しか数えられない間は建てる
input double InpPauseCostPips  = 3.0;     // 紙の成績のコスト(往復 pips)
input int    InpPauseMaxTries  = 6;       // 取得・計算の試行回数(週ごと)
input int    InpPauseRetrySec  = 600;     // 再試行の間隔(秒)
datetime g_pzWeek=0; bool g_pzDone=false; int g_pzTries=0; datetime g_pzLastTry=0; int g_pzState[MAXLEG];   // 対象の月曜(UTC)・状態 0=未計算(建てる) 1=建てる 2=休む
datetime g_pzVixD[]; double g_pzVixV[]; int g_pzVixN=0; datetime g_pzVixAt=0;
int g_pzOffNow=0; int g_pzSrvDst=1; bool g_pzOffDone=false;   // サーバー時刻 − UTC(秒・いま)/ 1 = 米国の夏時間に合わせて 1 時間動く 0 = 動かない
bool PauseLoadVix(datetime utc)
{
   if(g_pzVixN>=200 && utc-g_pzVixAt<6*3600) return true;
   char data[]; char res[]; string rh; ResetLastError();
   int code=WebRequest("GET",InpVixUrl,"",InpVixTimeoutMs,data,res,rh);
   if(code!=200){ ChienLog(StringFormat("[INIT Pause v1.25] VIX の取得失敗 code=%d err=%d → 取得できるまでは従来どおり建てる(試行 %d)",code,GetLastError(),g_pzTries)); return false; }
   string body=CharArrayToString(res,0,WHOLE_ARRAY,CP_UTF8); string lines[]; int n=StringSplit(body,'\n',lines);
   datetime cut=utc-(datetime)(500*86400); int m=0; ArrayResize(g_pzVixD,0); ArrayResize(g_pzVixV,0);
   for(int i=1;i<n;i++){ string ln=lines[i]; StringTrimRight(ln); StringTrimLeft(ln); if(StringLen(ln)<10) continue;
      string parts[]; if(StringSplit(ln,',',parts)<5) continue; string dp[]; if(StringSplit(parts[0],'/',dp)!=3) continue;
      datetime d=StringToTime(StringFormat("%s.%s.%s",dp[2],dp[0],dp[1])); double v=StringToDouble(parts[4]); if(d<=0||v<=0||d<cut) continue;
      ArrayResize(g_pzVixD,m+1,512); ArrayResize(g_pzVixV,m+1,512); g_pzVixD[m]=d; g_pzVixV[m]=v; m++; }
   g_pzVixN=m; g_pzVixAt=utc;
   if(m<200){ ChienLog(StringFormat("[INIT Pause v1.25] VIX の行数が足りない(%d)→ 従来どおり建てる",m)); return false; }
   return true;
}
int PauseVixHot(datetime monUtc)   // 1 = 月曜 − 3 日以前の最新の VIX がしきい値を超える
{
   datetime lim=monUtc-(datetime)(3*86400); double v=0.0;
   for(int i=g_pzVixN-1;i>=0;i--){ if(g_pzVixD[i]<=lim){ v=g_pzVixV[i]; break; } }
   return (v>InpVixExitThreshold ? 1 : 0);
}
//--- サーバー時刻と UTC の差が、米国の夏時間に合わせて動くかを、反対の季節の週の最初の足(日曜 21 / 22 時 UTC に開く)から確かめる
void PauseDetectOffset(string sym, datetime utc)
{
   g_pzOffNow=(int)MathRound((double)(TimeTradeServer()-TimeGMT())/3600.0)*3600;
   int dNow=(UsDst(utc)?1:0); datetime day0=utc-(utc%86400); MqlDateTime u; TimeToStruct(day0,u);
   datetime mon=day0-(datetime)(((u.day_of_week+6)%7)*86400); int got=0; int offMin=0; int dOpp=1-dNow;
   for(int k=1;k<=60 && got<3;k++){ datetime m=mon-(datetime)(k*7*86400); int d=(UsDst(m+12*3600)?1:0); if(d==dNow) continue;
      datetime sunOpenUtc=m-(datetime)((d==1?3:2)*3600);
      int sh=iBarShift(sym,PERIOD_H1,m-(datetime)(30*3600)+g_pzOffNow,false); if(sh<1) continue;
      datetime tFirst=iTime(sym,PERIOD_H1,sh-1); if(tFirst<=0) continue;
      int offEmp=(int)MathRound((double)(tFirst-sunOpenUtc)/3600.0)*3600;
      if(got==0 || offEmp<offMin) offMin=offEmp;
      got++; }
   string how="確かめられず(既定 = 動く)"; g_pzSrvDst=1;
   if(got>0){ if(offMin==g_pzOffNow+(dOpp-dNow)*3600){ g_pzSrvDst=1; how="動く"; } else if(offMin==g_pzOffNow){ g_pzSrvDst=0; how="動かない"; } else how=StringFormat("どちらとも合わない(実測 %+d 時間・既定 = 動く)",offMin/3600); }
   g_pzOffDone=(got>0);
   ChienLog(StringFormat("[INIT Pause v1.25] サーバー時刻 − UTC = %+d 時間(いま・米国夏時間 %s)。反対の季節は %s(確かめた週 %d)",g_pzOffNow/3600,(dNow==1?"中":"外"),how,got));
}
int PauseSrvOffset(datetime monUtc)
{
   if(g_pzSrvDst==0) return g_pzOffNow;
   int dNow=(UsDst(TimeGMT())?1:0); int dThen=(UsDst(monUtc+12*3600)?1:0);
   return g_pzOffNow+(dThen-dNow)*3600;
}
//--- 1 週ぶんの紙の成績。戻り値 false = その月曜は数えない(足が無い・日足が足りない)
bool PausePaperWeek(string sym, datetime monUtc, double &rw, double &fac, int &nshots, int &hot)
{
   int off=PauseSrvOffset(monUtc); double pip=PipOf(sym); int nh=ArraySize(g_monHours); rw=0.0; fac=1.0; nshots=0; hot=0;
   if(nh<=0 || pip<=0.0) return false;
   datetime monSrv=monUtc+off; datetime monSrvDay=monSrv-(monSrv%86400);
   int dsh=iBarShift(sym,PERIOD_D1,monSrvDay-1,false); if(dsh<0) return false;
   double c[]; ArraySetAsSeries(c,false); int n=CopyClose(sym,PERIOD_D1,dsh,200,c); if(n<200) return false;
   double sum=0.0; for(int i=0;i<200;i++) sum+=c[i];
   double sma=sum/200.0, last=c[199]; if(sma<=0.0 || last<=0.0) return false;
   fac=(last>=sma ? InpSma200StrongFactor : 1.0);
   hot=PauseVixHot(monUtc);
   double sumr=0.0;
   for(int h=0;h<nh;h++){
      datetime tU=monUtc+(datetime)(g_monHours[h]*3600); datetime tS=tU+off;
      int sh=iBarShift(sym,PERIOD_H1,tS,true); if(sh<0) continue;
      double hi[]; double lo[]; ArraySetAsSeries(hi,false); ArraySetAsSeries(lo,false);
      if(CopyHigh(sym,PERIOD_H1,sh+1,24,hi)<24 || CopyLow(sym,PERIOD_H1,sh+1,24,lo)<24) continue;
      double atr=0.0; for(int k=0;k<24;k++) atr+=hi[k]-lo[k]; atr/=24.0;
      double e=iOpen(sym,PERIOD_H1,sh); if(e<=0.0) continue;
      double sl=MathMax(InpCatastropheATR*atr, InpMinStopPips*pip);
      datetime teU=((hot==1 || InpVixExitHourUtc<=0) ? tU+(datetime)(InpMonHoldHours*3600) : monUtc+(datetime)(InpVixExitHourUtc*3600));
      if(teU<=tU) teU=tU+(datetime)(InpMonHoldHours*3600);
      datetime teS=teU+off;
      int shE=iBarShift(sym,PERIOD_H1,teS,false); if(shE<0 || shE>sh) continue;
      datetime tE=iTime(sym,PERIOD_H1,shE);
      int lastB=(tE>=teS ? shE+1 : shE);                       // 決済の時刻より前の足まで損切りを見る
      bool stopped=false; for(int b=sh;b>=lastB;b--){ if(iLow(sym,PERIOD_H1,b)<=e-sl){ stopped=true; break; } }
      double x=(stopped ? e-sl : (tE==teS ? iOpen(sym,PERIOD_H1,shE) : iClose(sym,PERIOD_H1,shE)));
      if(x<=0.0) continue;
      sumr+=x/e-1.0-InpPauseCostPips*pip/e; nshots++; }
   if(nshots==0) return false;
   rw=sumr/(double)nh; return true;
}
bool PauseCompute(int s, string sym, datetime target)
{
   int found=0; double sum=0.0; string det=""; int inLine=0;
   for(int k=1;k<=InpPauseWeeks+20 && found<InpPauseWeeks;k++){
      datetime mon=target-(datetime)(k*7*86400); double rw=0.0, fac=1.0; int ns=0, hot=0;
      if(!PausePaperWeek(sym,mon,rw,fac,ns,hot)) continue;
      found++; sum+=rw*fac;
      det+=StringFormat("%s:f%.1f:h%d:n%d:%+.5f ",TimeToString(mon,TIME_DATE),fac,hot,ns,rw); inLine++;
      if(inLine>=6){ ChienLog("[INIT PauseWk] "+sym+" "+det); det=""; inLine=0; } }
   if(inLine>0) ChienLog("[INIT PauseWk] "+sym+" "+det);
   if(found<InpPauseWeeks && g_pzTries<InpPauseMaxTries){
      ChienLog(StringFormat("[INIT Pause v1.25] %s 数えられた週 %d / %d(履歴の読み込み待ち)→ 再試行(試行 %d / %d)",sym,found,InpPauseWeeks,g_pzTries,InpPauseMaxTries)); return false; }
   int st=((found<InpPauseMinWeeks || sum>0.0) ? 1 : 2); g_pzState[s]=st;
   ChienLog(StringFormat("[INIT Pause v1.25] %s 対象の月曜=%s 週数=%d 合計=%+.5f → %s(%s)",sym,TimeToString(target,TIME_DATE),found,sum,(st==2?"休む":"建てる"),(InpPauseEnforce?"適用する":"観察だけ・取引は従来どおり")));
   return true;
}
void PauseUpdate(datetime utc)
{
   if(!InpPauseEnable || g_nMon==0) return;
   MqlDateTime u; TimeToStruct(utc,u); datetime day0=utc-(utc%86400);
   datetime target=day0+(datetime)(((8-u.day_of_week)%7)*86400);                 // 月曜なら今日・それ以外は次の月曜
   if(g_pzWeek!=target){ g_pzWeek=target; g_pzDone=false; g_pzTries=0; g_pzLastTry=0; for(int i=0;i<MAXLEG;i++) g_pzState[i]=0; }
   if(g_pzDone) return;
   if(utc<target-(datetime)(7*86400)+(datetime)(35*3600)) return;                // 直前の月曜の 24 時間の決済が済むまで待つ
   if(g_pzTries>=InpPauseMaxTries || (g_pzLastTry>0 && utc-g_pzLastTry<InpPauseRetrySec)) return;
   g_pzTries++; g_pzLastTry=utc;
   if(!PauseLoadVix(utc)) return;
   bool all=true; bool offDone=false;
   for(int s=0;s<g_nMon;s++){ string sym=g_monSym[s]; if(StringFind(sym,"JPY")<0) continue;
      if(!offDone){ PauseDetectOffset(sym,utc); offDone=true; }
      if(!PauseCompute(s,sym,target)) all=false; }
   if(all) g_pzDone=true;
}
int OnInit()
{
   ChienLog(StringFormat("[INIT BojExit/DupGuard v1.19] tuesdays='%s' exitUtc=%d dupGuard=50min",InpBojTuesdays,InpBojExitHourUtc));
   ChienLog(StringFormat("[INIT VixExit v1.22] enable=%s しきい値=%.1f 決済=%02d:%02d UTC 窓=%d 分 maxAge=%d url=%s(取得不可・VIX 超の週は従来どおり %d 時間後・docs/472)",(InpVixExitEnable?"true":"false"),InpVixExitThreshold,InpVixExitHourUtc,InpVixExitMinute,InpVixExitWindowMin,InpVixMaxAgeDays,InpVixUrl,InpMonHoldHours));
   ChienLog(StringFormat("[INIT Pause v1.25] 休む規則 R4 enable=%s 適用=%s 週数=%d(下限 %d)コスト=%.1f pips(判定は接続後の最初のタイマーと毎週の月曜の前に計算)",(InpPauseEnable?"true":"false"),(InpPauseEnforce?"true":"false(観察だけ)"),InpPauseWeeks,InpPauseMinWeeks,InpPauseCostPips));
   ChienLog(StringFormat("[INIT RiskCap v1.19] SL リスク合計上限=%.2f%%(初期残高比・0=無効) 含み益算入=%s",InpTotalMaxOpenRiskPct,(InpRiskCountFloatProfit?"true":"false")));
   if(!InpAcknowledgeBet){ ChienLog("[STOP] 本EAは直近過剰適合の明示ベット(docs/174)。InpAcknowledgeBet=trueで承認。"); return INIT_FAILED; }
   g_nMon =ParseLegs(ApplyIdxFallback(InpMonLegs), g_monSym, g_monW, "Mon");   // v1.22: 解決できない指数は従来の指数で代用
   for(int z=0;z<MAXLEG;z++){ g_monIdxState[z]=false; g_smaSt[z]=-1; }
   { string nmz[]; int mz=StringSplit(InpIdxStateLegs,',',nmz);
     for(int j=0;j<mz;j++){ string az=nmz[j]; StringTrimLeft(az); StringTrimRight(az); if(StringLen(az)==0) continue;
        string rz=ResolveSymbol(az); if(rz=="") continue;
        for(int z=0;z<g_nMon;z++) if(g_monSym[z]==rz) g_monIdxState[z]=true; } }
   g_nV4  =ParseLegs(InpV4Legs,  g_v4Sym,  g_v4W,  "v4");
   g_nHold=(InpHoldEnable? ParseLegs(InpHoldLegs,g_holdSym,g_holdW,"Hold") : 0);
   int nh=SplitHours(InpMonHoursUTC,g_monHours);
   if(nh>8){ ArrayResize(g_monHours,8); nh=8;                       // v1.02: g_lastShotMon[MAXLEG*8]の範囲保護
      ChienLog("⚠ Mon時刻は最大8個まで→先頭8個のみ使用"); }
   if(g_nMon==0 && g_nV4==0 && g_nHold==0){ ChienLog("レッグが1つも解決できず"); return INIT_FAILED; }
   if(g_nMon>0 && nh==0){ ChienLog("Mon時刻のパース失敗"); return INIT_FAILED; }
   g_mMon=InpMagicBase+1; g_mV4=InpMagicBase+2; g_mHold=InpMagicBase+3;

   g_gvName=StringFormat("ChienRFI_base_%I64d_%I64d",
                         (long)AccountInfoInteger(ACCOUNT_LOGIN),(long)InpMagicBase);
   if(InpInitialBalance>0.0){
      g_initBal=InpInitialBalance; GlobalVariableSet(g_gvName,g_initBal);
   }else if(!InpBaselineReset && GlobalVariableCheck(g_gvName)){
      g_initBal=GlobalVariableGet(g_gvName);
      ChienLog(StringFormat("[基準残高] 端末保存値を復元: %.2f",g_initBal));
   }else{
      g_initBal=AccountInfoDouble(ACCOUNT_BALANCE);
      if(g_initBal<=0.0) g_initBal=AccountInfoDouble(ACCOUNT_EQUITY);
      GlobalVariableSet(g_gvName,g_initBal);
      ChienLog(StringFormat("[基準残高] 新規記録: %.2f",g_initBal));
   }

   // HWM(トレーリングDD基準)の永続化: 再起動/再アタッチで引き継ぐ。
   // ⚠FNの実フロアは口座開設来のbalance-HWM基準。PD稼働期の高値がある場合は
   //   InpHwmOverrideにダッシュボードの値を入れる(入れないとガードが実態より甘くなる)。
   g_gvHwm=StringFormat("ChienRFI_hwm_%I64d_%I64d",
                        (long)AccountInfoInteger(ACCOUNT_LOGIN),(long)InpMagicBase);
   {
      double eq0=AccountInfoDouble(ACCOUNT_EQUITY);
      if(InpHwmOverride>0.0)
           g_hwm=MathMax(InpHwmOverride,eq0);
      else if(!InpBaselineReset && GlobalVariableCheck(g_gvHwm))
           g_hwm=MathMax(GlobalVariableGet(g_gvHwm),eq0);
      else g_hwm=MathMax(g_initBal,eq0);
      GlobalVariableSet(g_gvHwm,g_hwm);
      ChienLog(StringFormat("[HWM] %.2f (FNフロア=min(HWM-%.1f%%x初期, 建値)=%.2f)",
                  g_hwm,InpTrailWidthPct,MathMin(g_hwm-g_initBal*InpTrailWidthPct/100.0,g_initBal)));
   }

   for(int i=0;i<g_nMon;i++) g_atrH1[i]=iATR(g_monSym[i],PERIOD_H1,InpAtrPeriodH1);
   for(int i=0;i<g_nV4;i++){
      g_atrD1[i]=iATR(g_v4Sym[i],PERIOD_D1,InpV4_ATR);
      g_rsiD1[i]=iRSI(g_v4Sym[i],PERIOD_D1,InpV4_RSI,PRICE_CLOSE); }
   ArrayInitialize(g_lastShotMon,0); ArrayInitialize(g_lastV4Bar,0); ArrayInitialize(g_lastHoldTry,0);
   trade.SetDeviationInPoints(InpSlippagePoints);
   RestoreOrResetDay();
   double wsum=0; for(int i=0;i<g_nMon;i++) wsum+=g_monW[i];
   for(int i=0;i<g_nV4;i++) wsum+=g_v4W[i];
   for(int i=0;i<g_nHold;i++) wsum+=g_holdW[i];
   ChienLog(StringFormat("[INIT RecentFit INSTANT] initBal=%.0f mult=%.1f Σw=%.3f (グロス想定≈%.1fx) trail=%.1f%% expiry=%s Magic=%I64d/%I64d/%I64d",
      g_initBal,InpMult,wsum,wsum*InpMult,InpTrailWidthPct,TimeToString(InpExpiry,TIME_DATE),g_mMon,g_mV4,g_mHold));
   for(int i=0;i<g_nMon;i++){
      double nt=g_initBal*g_monW[i]*InpMult/(IsIdx(g_monSym[i])?1:MathMax(nh,1));
      ChienLog(StringFormat("[INIT G v1.10] Mon %s w=%.3f %s 1ショット想定元本=%.0f → 推定lots=%.2f (min=%.2f step=%.2f)",
         g_monSym[i],g_monW[i],(IsIdx(g_monSym[i])?"指数(1pip=1pt,bps上限)":"FX"),nt,LotsForNotional(g_monSym[i],nt),
         SymbolInfoDouble(g_monSym[i],SYMBOL_VOLUME_MIN),SymbolInfoDouble(g_monSym[i],SYMBOL_VOLUME_STEP)));
   }
   ChienLog(StringFormat("[INIT G v1.10] 指数レッグ=米国現物寄り+%d分から%d分窓の単発(現在%s) 24h保有",InpIdxEntryOffsetMin,InpIdxEntryWindowMin,(UsDst(TimeGMT())?"夏時間13:30UTC":"冬時間14:30UTC")));
   ChienLog(StringFormat("[INIT G v1.14] FXショット分=%d 指数オフセット=%d分(FN 指標窓 ±5 分回避・docs/310)",InpMonEntryMinute,InpIdxEntryOffsetMin));
   ChienLog(StringFormat("[INIT G v1.10] skipDates='%s' idxOnly=%s idxSpreadCap=%.1fbps",InpMonSkipDates,(InpMonSkipIdxOnly?"true":"false"),InpIdxMaxSpreadBps));
   ChienLog(StringFormat("[INIT BufShrink v1.20] min=%.2f 幅=%.1f%%(月曜レグ・FN フロアまでの余裕で判定・0 = 無効)",InpBufShrinkMin,InpTrailWidthPct));
   ChienLog(StringFormat("[INIT Sma200 v1.20] 200 日線以上の円クロスは月曜の数量 x%.2f(1.0 = 無効・日足不足時は x1.00・指数は対象外)",InpSma200StrongFactor));
   ChienLog(StringFormat("[INIT IdxState v1.22] 対象='%s' 200 日線以上は数量 x%.2f・同日 %02d:%02d UTC に決済 / 線より下は x1.00・%d 時間後(代用='%s'・docs/470)",InpIdxStateLegs,InpIdxSma200StrongFactor,InpIdxStateExitHourUtc,InpVixExitMinute,InpMonHoldHours,InpIdxFallback));
   for(int q=0;q<g_nMon;q++){
      if(StringFind(g_monSym[q],"JPY")<0 && !g_monIdxState[q]){ if(IsIdx(g_monSym[q])) ChienLog(StringFormat("[INIT IdxState] %s は対象外(常時 x1.00・24 時間後)",g_monSym[q])); continue; }   // v1.22: 指数も対象なら状態を出す
      double l0=0.0, m0=0.0;
      if(Sma200State(g_monSym[q],l0,m0)) ChienLog(StringFormat("[INIT Sma200] %s 前日終値=%.3f SMA200=%.3f → いまは 200 日線の%s",g_monSym[q],l0,m0,(l0<m0?"下":"上")));
      else ChienLog(StringFormat("[INIT Sma200] %s 日足の読み込み待ち(月曜の判定時に取り直す)",g_monSym[q]));
   }
   ChienLog("[NOTE] G構成(docs/298/299)。装着は FN100k #14074882 のギャンブル版切替後のみ(RG3 E-Mon と同一取引回避)。旧 Instant v1.02 の建玉は同 Magic のため引き継いで時間決済。");
   ChienLog(StringFormat("[INIT JpHoliday v%s] 祝日月曜スキップ='%s' jpyOnly=%s 豪NZ='%s'(docs/303/304)","1.15",InpJpHolidayMondays,(InpJpHolidayJpyOnly?"true":"false"),InpAuNzHolidayMondays));
   EventSetTimer(30);
   ChienLogInit();   // Q111
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason){
   ChienLogDeinit();   // Q111
   EventKillTimer();
   for(int i=0;i<g_nMon;i++) if(g_atrH1[i]!=INVALID_HANDLE) IndicatorRelease(g_atrH1[i]);
   for(int i=0;i<g_nV4;i++){ if(g_atrD1[i]!=INVALID_HANDLE) IndicatorRelease(g_atrD1[i]);
      if(g_rsiD1[i]!=INVALID_HANDLE) IndicatorRelease(g_rsiD1[i]); }
}

datetime DayStart(datetime t){ MqlDateTime s; TimeToStruct(t,s); s.hour=0;s.min=0;s.sec=0; return StructToTime(s); }
void ResetDay(datetime t){ g_curDay=DayStart(t); g_dayStartEq=AccountInfoDouble(ACCOUNT_EQUITY); g_dayBlocked=false;
   g_dayStartBal=AccountInfoDouble(ACCOUNT_BALANCE);
   if(g_gvName!=""){ GlobalVariableSet(g_gvName+"_dk",(double)(long)g_curDay);   // v1.02: 日次基準を永続化
      GlobalVariableSet(g_gvName+"_db",g_dayStartBal);
      GlobalVariableSet(g_gvName+"_de",g_dayStartEq); }
   if(g_gvName!="" && g_initBal>0) GlobalVariableSet(g_gvName,g_initBal);
   if(g_gvHwm!="" && g_hwm>0) GlobalVariableSet(g_gvHwm,g_hwm); }
// v1.02: 日次基準の復元(同日中の再起動で日次ガード基準が現在残高に
// 再アンカーされ、実質の日次許容損失が広がるのを防ぐ)。日付が変わって
// いれば通常のResetDayにフォールバック。
void RestoreOrResetDay()
{
   datetime today=DayStart(TimeCurrent());
   double dk=(g_gvName!="" && GlobalVariableCheck(g_gvName+"_dk"))? GlobalVariableGet(g_gvName+"_dk") : 0.0;
   double db=(g_gvName!="" && GlobalVariableCheck(g_gvName+"_db"))? GlobalVariableGet(g_gvName+"_db") : 0.0;
   if((datetime)(long)dk==today && db>0.0){
      g_curDay=today; g_dayStartBal=db;
      g_dayStartEq=(GlobalVariableCheck(g_gvName+"_de")? GlobalVariableGet(g_gvName+"_de") : 0.0);
      if(g_dayStartEq<=0.0) g_dayStartEq=AccountInfoDouble(ACCOUNT_EQUITY);
      if(GlobalVariableCheck(g_gvName+"_bd") && (datetime)(long)GlobalVariableGet(g_gvName+"_bd")==today) g_balBlockDay=today;
      if(GlobalVariableCheck(g_gvName+"_ds") && (datetime)(long)GlobalVariableGet(g_gvName+"_ds")==today) g_dayBlocked=true;
      ChienLog(StringFormat("[日次基準復元] 日開始bal=%.2f eq=%.2f%s%s",g_dayStartBal,g_dayStartEq,
                  (g_balBlockDay==today?" BAL_GUARD継続":""),(g_dayBlocked?" DAILY_STOP継続":"")));
   }else ResetDay(TimeCurrent());
}
double AtrAt(int handle){ double a[1]; if(handle==INVALID_HANDLE||CopyBuffer(handle,0,1,1,a)<1) return 0.0; return a[0]; }

//--- v1.44: balance基準日次ガード(ティック評価・翌日再開・月内上限)
bool BalGuardActive(){
   if(g_balMonthHalt) return true;
   return (g_balBlockDay!=0 && g_balBlockDay==g_curDay);
}
void BalGuardCheck()
{
   if(AccountInfoDouble(ACCOUNT_EQUITY)<=0.0 || !TerminalInfoInteger(TERMINAL_CONNECTED)) return;   // docs/328 §9m: 未接続時は判定しない
   if(InpBalGuardPct<=0.0 || g_halted || g_passLocked) return;
   datetime now=TimeCurrent();
   if(DayStart(now)!=g_curDay) ResetDay(now);
   MqlDateTime bt; TimeToStruct(now,bt); int bmk=bt.year*100+bt.mon;
   if(bmk!=g_balFireMonth){
      g_balFireMonth=bmk; g_balFires=0; g_balMonthHalt=false;
      string bgv=g_gvName+"_bg";
      if(g_gvName!="" && GlobalVariableCheck(bgv)){
         long v=(long)GlobalVariableGet(bgv);
         if((int)(v/100)==bmk){ g_balFires=(int)(v%100); g_balMonthHalt=(g_balFires>InpBalGuardMaxMonth); }
      }
   }
   if(BalGuardActive() || g_dayStartBal<=0.0) return;
   double beq=AccountInfoDouble(ACCOUNT_EQUITY);
   if(beq>g_dayStartBal*(1.0-InpBalGuardPct/100.0)) return;
   g_balBlockDay=g_curDay; g_balFires++;
   if(g_balFires>InpBalGuardMaxMonth) g_balMonthHalt=true;
   if(g_gvName!=""){ GlobalVariableSet(g_gvName+"_bg",(double)((long)bmk*100+g_balFires));
                     GlobalVariableSet(g_gvName+"_bd",(double)(long)g_balBlockDay); }   // v1.02: 当日停止も永続化
   CloseAllMine("BAL_GUARD");
   ChienLog(StringFormat("[BAL GUARD] eq %.2f <= 日開始bal %.2f -%.1f%% → 全決済・当日停止(月内%d回目%s)",
               beq,g_dayStartBal,InpBalGuardPct,g_balFires,(g_balMonthHalt?"・月末まで停止":"")));
   Notify(StringFormat("BAL_GUARD -%.1f%% 全決済・当日停止(%d/月)",InpBalGuardPct,g_balFires));
   FlushNotify();
}
void OnTick(){ BalGuardCheck(); }

//==================================================================
void OnTimer()
{
   ChienLogTimer();   // Q111: 約定・スナップショット・送信(30 秒ごと・失敗は無視)
   FlushNotify();
   datetime now=TimeCurrent(); datetime utc=TimeGMT();
   if(DayStart(now)!=g_curDay) ResetDay(now);
   double equity=AccountInfoDouble(ACCOUNT_EQUITY);
   if(equity<=0.0 || !TerminalInfoInteger(TERMINAL_CONNECTED)){            // docs/328 §9m: 接続前(equity 0)に床ガードが誤発火した事故の再発防止 → 未接続・equity 0 なら判定しない
      static int s_waitLog=0; if(s_waitLog<3){ s_waitLog++; ChienLog(StringFormat("[WAIT] 未接続または equity %.2f → ガード判定を見送り",equity)); }
      return; }
   PauseUpdate(utc);   // v1.24: 休む規則の判定(週に 1 回・観察モードではログだけ)

   // 有効期限(docs/174停止規則): 期限後は新規停止。建玉は通常管理(時間切れ決済のみ)。
   if(!g_expired && now>=InpExpiry){
      g_expired=true;
      ChienLog("[EXPIRY] 有効期限到達 → 新規停止。recentfit_screen.py を再実行し構成を更新すること(docs/174)。");
      Notify("EXPIRY 新規停止(再スクリーニング必須)"); FlushNotify();
   }

   // トレーリングDDガード(FN Instant: フロア=min(HWM−幅%×初期, 建値), docs/154/161)
   if(equity>g_hwm){ g_hwm=equity; if(g_gvHwm!="") GlobalVariableSet(g_gvHwm,g_hwm); }
   double fnFloor=MathMin(g_hwm-g_initBal*InpTrailWidthPct/100.0, g_initBal);
   double haltLvl=fnFloor+g_initBal*InpTrailHaltBufPct/100.0;
   double armLvl =fnFloor+g_initBal*InpTrailArmBufPct/100.0;
   if(equity<=haltLvl && !g_halted){ g_halted=true; CloseAllMine("TRAIL_FLOOR");
      ChienLog(StringFormat("[HALT] equity %.2f <= trail停止線 %.2f (FNフロア %.2f)",equity,haltLvl,fnFloor));
      Notify(StringFormat("TRAIL_FLOOR %.2f 全決済・恒久停止 (FNフロア=%.0f)",equity,fnFloor)); FlushNotify(); }
   if(g_halted){ CloseAllMine("HALTED"); return; }
   bool tArm=(equity<=armLvl);
   if(tArm!=g_trailArmed){ g_trailArmed=tArm;
      ChienLog(StringFormat("[TRAIL %s] eq=%.2f FNフロア=%.2f (+%.1f%%線)",(tArm?"ARMED=新規停止":"DISARM=新規再開"),equity,fnFloor,InpTrailArmBufPct));
      Notify(StringFormat("TRAIL %s eq=%.0f (FNフロア=%.0f)",(tArm?"新規停止":"新規再開"),equity,fnFloor)); FlushNotify(); }

   // 利益ロック(既定OFF・任意の利確ラインとして残置)
   double gainPct=(g_initBal>0? (equity-g_initBal)/g_initBal*100.0 : 0.0);
   if(InpProfitLockEnable && !g_passLocked && gainPct>=InpLockClosePct){
      g_passLocked=true; CloseAllMine("PROFIT_LOCK");
      ChienLog(StringFormat("[PROFIT LOCK] equity %+.2f%% >= +%.2f%% → 全決済・恒久ロック",gainPct,InpLockClosePct));
      Notify(StringFormat("LOCK %+.2f%% 全決済",gainPct)); FlushNotify();
   }
   if(InpProfitLockEnable && !g_passLocked){
      bool armNow=(gainPct>=InpLockArmPct);
      if(armNow && !g_ntfArm){ g_ntfArm=true;
         Notify(StringFormat("ARM %+.2f%% 新規停止(LOCK=+%.2f%%)",gainPct,InpLockClosePct)); }
      else if(!armNow) g_ntfArm=false;
   }
   // スケールアップ通知(+10%目安: 累計出金10%+出金1回で規模加算, docs/154)
   if(InpNotifyStepPct>0){
      if(!g_ntfStep && gainPct>=InpNotifyStepPct){ g_ntfStep=true;
         Notify(StringFormat("STEP %+.2f%% 到達(出金でスケールアップ検討, docs/154)",gainPct)); FlushNotify(); }
      else if(g_ntfStep && gainPct<InpNotifyStepPct-1.0) g_ntfStep=false;
   }
   Comment(StringFormat("Chien_RecentFit_2026H2_INSTANT | gain %+.2f%% | HWM %+.2f%% | FNフロアまで%.2f%% | mult %.1f | %s",gainPct,
          (g_initBal>0?(g_hwm-g_initBal)/g_initBal*100.0:0.0),
          (g_initBal>0?(equity-fnFloor)/g_initBal*100.0:0.0),InpMult,
          (g_passLocked?"LOCKED":
           (g_halted?"HALTED":
            (g_expired?"EXPIRED(新規停止)":
             (g_trailArmed?"TRAIL_ARMED(新規停止)":
              (InpProfitLockEnable&&gainPct>=InpLockArmPct?"ARMED":
               (g_dayBlocked?"DAY_BLOCKED":
                (BalGuardActive()?"BAL_GUARD":"active")))))))));
   if(g_passLocked){ CloseAllMine("PROFIT_LOCK"); return; }

   BalGuardCheck();

   if(InpDailyStopPct>0){
      double dpnl=equity-g_dayStartEq;
      if(InpNotifyDayWarnPct>0 && g_ntfWarnDay!=g_curDay
         && dpnl<=-g_initBal*InpNotifyDayWarnPct/100.0){
         g_ntfWarnDay=g_curDay;
         Notify(StringFormat("日次-%.1f%%警告 eq=%.0f",InpNotifyDayWarnPct,equity)); FlushNotify(); }
      if(dpnl<=-g_initBal*InpDailyStopPct/100.0 && !g_dayBlocked){ g_dayBlocked=true;
         if(g_gvName!="") GlobalVariableSet(g_gvName+"_ds",(double)(long)g_curDay);   // v1.02: 当日停止も永続化
         ChienLog(StringFormat("[DAILY STOP] %.2f",dpnl));
         Notify(StringFormat("DAILY_STOP -%.1f%% 当日新規停止",InpDailyStopPct)); FlushNotify(); }
   }

   ManageMonExit();
   ManageV4Exit();

   bool blockNew = (InpProfitStopPct>0 && equity>=g_initBal*(1.0+InpProfitStopPct/100.0))
                   || g_dayBlocked || g_expired || g_trailArmed
                   || (InpProfitLockEnable && gainPct>=InpLockArmPct)
                   || BalGuardActive();
   if(blockNew) return;

   EntriesMon(utc);
   EntriesV4();
   EntriesHold();
}

//===== Mon (月曜o2oマルチショット・想定元本=重み×倍率×基準残高) =====
bool BojExitDue(datetime openedSrv, string sym){   // docs/412 Q175: 翌火曜が日銀決定日の月曜に建てた円クロス Mon は同日 InpBojExitHourUtc 時 UTC で手仕舞い
   if(InpBojExitHourUtc<=0||StringLen(InpBojTuesdays)==0) return false;
   if(StringFind(sym,"JPY")<0) return false;
   int off=(int)(TimeCurrent()-TimeGMT()); datetime openedUtc=openedSrv-off;
   MqlDateTime o; TimeToStruct(openedUtc,o); if(o.day_of_week!=1) return false;
   datetime day0=openedUtc-(openedUtc%86400); MqlDateTime t; TimeToStruct(day0+86400,t);
   string tue=StringFormat("%04d.%02d.%02d",t.year,t.mon,t.day);
   if(StringFind(InpBojTuesdays,tue)<0) return false;
   return (TimeGMT()>=day0+InpBojExitHourUtc*3600);
}
bool HasOpenMonShot(string sym){   // 2026-11-09 切替: 端末再起動で g_lastShotMon が消えた直後に同じ時間帯のショットを重ねない(同銘柄・同 Magic で 50 分以内に建てた玉があれば建てない)
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0||!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=g_mMon||posinfo.Symbol()!=sym) continue;
      if((TimeCurrent()-(datetime)posinfo.Time())<50*60) return true; }
   return false;
}
double OpenSlRiskMoney(bool &noSl){   // v1.19: 口座内の全建玉(Magic 問わず)の SL までの損失額合計。SL なしの玉があれば noSl=true(FN は SL なし=リスク 100% 扱い)
   double tot=0.0; noSl=false;
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0||!posinfo.SelectByTicket(tk)) continue;
      double slp=posinfo.StopLoss(), op=posinfo.PriceOpen(), cur=posinfo.PriceCurrent(), vol=posinfo.Volume();
      if(slp<=0.0){ noSl=true; continue; }
      bool isBuy=(posinfo.PositionType()==POSITION_TYPE_BUY);
      double d=(isBuy? op-slp : slp-op);
      if(InpRiskCountFloatProfit){ double dc=(isBuy? cur-slp : slp-cur); if(dc>d) d=dc; }
      if(d<=0.0) continue;                               // SL が有利側=損失なし
      tot+=d*vol*MoneyPerUnit(posinfo.Symbol()); }
   return tot;
}
void ManageMonExit()
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=g_mMon) continue;
      int held=(int)(TimeCurrent()-(datetime)posinfo.Time());
      if(BojExitDue((datetime)posinfo.Time(),posinfo.Symbol())){ if(trade.PositionClose(tk)) ChienLog(StringFormat("[Mon BOJ EXIT] %s 日銀前夜 %d UTC 手仕舞い(docs/412)",posinfo.Symbol(),InpBojExitHourUtc)); continue; }
      if(IdxStateExitDue((datetime)posinfo.Time(),posinfo.Symbol())){ if(trade.PositionClose(tk)) ChienLog(StringFormat("[Mon IDX EXIT] %s 200 日線以上 → 同日 %02d:%02d UTC に決済(docs/470)",posinfo.Symbol(),InpIdxStateExitHourUtc,InpVixExitMinute)); continue; }   // v1.22
      if(VixExitDue((datetime)posinfo.Time(),posinfo.Symbol())){ if(trade.PositionClose(tk)) ChienLog(StringFormat("[Mon VIX EXIT] %s 前金曜 VIX=%.2f ≤ %.1f → 同日 %02d:%02d UTC に決済(docs/472)",posinfo.Symbol(),g_vixVal,InpVixExitThreshold,InpVixExitHourUtc,InpVixExitMinute)); continue; }   // v1.22
      if(held>=InpMonHoldHours*3600){ if(trade.PositionClose(tk)&&InpVerboseLog)
         ChienLog(StringFormat("[Mon TIME EXIT] %s",posinfo.Symbol())); }
   }
}
//--- v1.20(docs/448 Q209): 月曜レグの数量 × clamp(余裕 ÷ トレーリング幅, 下限, 1)。余裕 = 有効証拠金 − FN フロア(= min(HWM − 幅, 建値))。その日(UTC)の最初の判定時に 1 回決めて当日は固定。
double BufShrink(datetime utc)
{
   if(InpBufShrinkMin<=0.0 || g_initBal<=0.0) return 1.0;
   datetime day=utc-(utc%86400);
   if(g_bufDay==day) return g_bufF;
   double w=InpTrailWidthPct/100.0; if(w<=0.0) return 1.0;
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   double hw=MathMax(g_hwm,eq);
   double fnFloor=MathMin(hw-g_initBal*w, g_initBal);
   double buf=(eq-fnFloor)/g_initBal;
   double f=MathMin(MathMax(buf/w,InpBufShrinkMin),1.0);
   g_bufDay=day; g_bufF=f;
   ChienLog(StringFormat("[BUF SHRINK] %s equity=%.2f FNフロア=%.2f 余裕=%.2f%% 幅=%.1f%% → 月曜の数量 x%.2f(下限 %.2f・docs/448)",TimeToString(day,TIME_DATE),eq,fnFloor,buf*100.0,w*100.0,f,InpBufShrinkMin));
   return f;
}
//--- v1.20(docs/436 Q197): 円クロスの月曜レグ。直近の確定日足(シフト 1 = 通常は金曜)の終値が 200 日単純移動平均以上なら数量 × InpSma200StrongFactor、下なら 1.0。
//    日足が 200 本取れない時は 1.0(従来どおり建てる)で、その回は記憶しない(次の判定で取り直す)。指数レグには掛けない。
bool Sma200State(string sym, double &last, double &sma)
{
   double c[]; ArraySetAsSeries(c,true);
   int n=CopyClose(sym,PERIOD_D1,1,200,c);
   if(n<200) return false;
   double sum=0.0; for(int i=0;i<200;i++) sum+=c[i];
   sma=sum/200.0; last=c[0];
   return (sma>0.0 && last>0.0);
}
double Sma200Factor(int s, string sym, datetime utc)
{
   bool jpy=(StringFind(sym,"JPY")>=0); bool ist=(s>=0 && s<MAXLEG && g_monIdxState[s]);   // v1.22: 円クロスに加えて、状態で切り替える指数レグも対象
   if(!jpy && !ist) return 1.0;
   double strong=(jpy ? InpSma200StrongFactor : InpIdxSma200StrongFactor);
   if(strong>=1.0 || strong<0.0) return 1.0;
   if(Sma200Above(s,sym,utc)<0) return 1.0;
   return g_smaF[s];
}
void EntriesMon(datetime utc)
{
   if(g_nMon==0) return;
   MqlDateTime u; TimeToStruct(utc,u);
   if(u.day_of_week!=1) return;
   VixWeekState(utc-(utc%86400),utc);   // v1.22: 月曜のうちに前金曜の VIX を取得してログに出す(失敗時は 10 分間隔で再試行)
   if(HolidayBlocked(utc)) return;
   int slot=-1; for(int h=0;h<ArraySize(g_monHours);h++) if(u.hour==g_monHours[h]){ slot=h; break; }
   bool idxWin=IdxEntryWindow(utc);               // v1.10: 指数レッグは米国現物寄り(13:30/14:30 UTC)から60分の単発
   if(slot>=0 && u.min<InpMonEntryMinute) slot=-1;   // v1.14: FX ショットは hh:InpMonEntryMinute 以降に建てる(FN 指標窓回避・docs/310)
   if(slot<0 && !idxWin) return;
   datetime hourBar=utc-(utc%3600); int nh=ArraySize(g_monHours);
   datetime dayBar=utc-(utc%86400);
   trade.SetExpertMagicNumber(g_mMon);
   bool riskNoSl=false; double riskUsed=(InpTotalMaxOpenRiskPct>0.0? OpenSlRiskMoney(riskNoSl) : 0.0);   // v1.19: この回の開始時点の SL リスク合計(この回に建てた分は下で加算)
   for(int s=0;s<g_nMon;s++){
      if(g_atrH1[s]==INVALID_HANDLE) continue;
      string sym=g_monSym[s]; double pip=PipOf(sym);
      bool idx=IsIdx(sym);
      int key=0; datetime stamp=0; int shots=1; int hourTag=0;
      if(idx){ if(!idxWin) continue; key=s*nh+0; stamp=dayBar; shots=1; hourTag=u.hour; }
      else   { if(slot<0)  continue; key=s*nh+slot; stamp=hourBar; shots=nh; hourTag=g_monHours[slot]; }
      if(g_lastShotMon[key]==stamp) continue;
      if(JpHolidayMonday(utc,sym)){ g_lastShotMon[key]=stamp; if(InpVerboseLog) ChienLog(StringFormat("[Mon SKIP] %s 祝日月曜(日本 docs/303 / 豪NZ docs/304)",sym)); continue; }
      if(!idx && InpPauseEnable && InpPauseEnforce && g_pzState[s]==2){ g_lastShotMon[key]=stamp; ChienLog(StringFormat("[Mon SKIP] %s h%d 休む規則 R4(直近 %d 週の紙の成績が 0 以下・docs/574)",sym,hourTag,InpPauseWeeks)); continue; }   // v1.24
      double atr=AtrAt(g_atrH1[s]); if(atr<=0) continue;
      double sd=InpCatastropheATR*atr; double sp=sd/pip;
      if(sp<InpMinStopPips){ sp=InpMinStopPips; sd=sp*pip; }
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID);
      if(ask<=0||bid<=0) continue;
      if(MonSkipDate(utc,idx)){ g_lastShotMon[key]=stamp;
         if(InpVerboseLog) ChienLog(StringFormat("[Mon SKIP] %s h%d 指定スキップ日(InpMonSkipDates)",sym,hourTag)); continue; }
      // v1.01修正: スプレッド超過・発注失敗ではショット枠を消費しない(同時間帯内で30秒毎に再試行)
      if(idx){ if(SpreadBps(sym)>IdxSpreadCapFor(sym)) continue; }   // v1.22: 銘柄別の上限(JP225 4.0 bps)
      else if((ask-bid)/pip>SpreadCapFor(sym)) continue;
      double notional=g_initBal*g_monW[s]*InpMult*BufShrink(utc)*Sma200Factor(s,sym,utc)/shots;   // 1ショット=重み×倍率÷ショット数(指数は単発)。v1.20: 余裕比例(全レグ)× 200 日線(円クロスのみ)
      double lots=LotsForNotional(sym,notional); if(lots<InpMinLot){ g_lastShotMon[key]=stamp; continue; }
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      double sl=NormalizeDouble(ask-sd,dg);
      if(HasOpenMonShot(sym)){ g_lastShotMon[key]=stamp; ChienLog(StringFormat("[Mon SKIP] %s 同時間帯の建玉あり(再起動後の二重建て防止)",sym)); continue; }
      double riskPerLot=sd*MoneyPerUnit(sym);            // v1.19: 1 lot の建値→SL 損失額
      if(InpTotalMaxOpenRiskPct>0.0 && riskPerLot>0.0){
         double cap=g_initBal*InpTotalMaxOpenRiskPct/100.0, room=cap-riskUsed;
         if(riskNoSl || lots*riskPerLot>room){
            double step=SymbolInfoDouble(sym,SYMBOL_VOLUME_STEP), vmin=MathMax(InpMinLot,SymbolInfoDouble(sym,SYMBOL_VOLUME_MIN));
            double fit=((!riskNoSl && room>0.0 && step>0.0)? MathFloor(room/riskPerLot/step+1e-9)*step : 0.0);
            if(fit<vmin){ g_lastShotMon[key]=stamp;
               ChienLog(StringFormat("[Mon SKIP] %s h%d SL リスク合計 %.2f%%%s → 最小ロットでも上限 %.2f%% を超える(FN Risk Limit・docs/241 §1ao)",sym,hourTag,riskUsed/g_initBal*100.0,(riskNoSl?"(SL なしの建玉あり)":""),InpTotalMaxOpenRiskPct));
               if(InpNotifyEntries) Notify(StringFormat("SKIP Mon %s リスク上限",sym));
               continue; }
            ChienLog(StringFormat("[RISK CAP] %s h%d lots %.2f → %.2f(SL リスク合計 %.2f%% + %.2f%% ≤ 上限 %.2f%%)",sym,hourTag,lots,fit,riskUsed/g_initBal*100.0,fit*riskPerLot/g_initBal*100.0,InpTotalMaxOpenRiskPct));
            lots=NormalizeDouble(fit,2); }
      }
      if(trade.Buy(lots,sym,0.0,sl,0.0,StringFormat("RFIMon_%s_h%d",sym,hourTag)))
         { g_lastShotMon[key]=stamp; riskUsed+=lots*riskPerLot;
           if(InpVerboseLog) ChienLog(StringFormat("[Mon ENTRY] LONG %s h%dUTC lots=%.2f notional=%.0f SL=%s%s",sym,hourTag,lots,notional,DoubleToString(sl,dg),(idx?" (指数・現物寄り単発)":"")));
           if(InpNotifyEntries) Notify(StringFormat("IN Mon %s %.2f",sym,lots)); }
      else ChienLog(StringFormat("[Mon RETRY] %s h%d 発注失敗ret=%d(同時間帯内で再試行)",sym,hourTag,(int)trade.ResultRetcode()));
   }
}

//===== v4 (日足k≥4合議・想定元本ベース) =====
int V4Signal(string sym, int rsiHandle)
{
   double c[]; ArraySetAsSeries(c,true);
   int need=MathMax(InpV4_BBwin+2, InpV4_streak+3);
   if(CopyClose(sym,PERIOD_D1,1,need+2,c)<need+1) return -99;   // v1.01: データ未同期(0=合議不成立と区別)
   double rb[1];
   if(rsiHandle==INVALID_HANDLE || CopyBuffer(rsiHandle,0,1,1,rb)<1) return -99;
   double rsi=rb[0];
   double mean=0; for(int k=1;k<=InpV4_BBwin;k++) mean+=c[k]; mean/=InpV4_BBwin;
   double var=0; for(int k=1;k<=InpV4_BBwin;k++) var+=(c[k]-mean)*(c[k]-mean); var/=(InpV4_BBwin-1);
   double sd=MathSqrt(var); double z=(sd>0)?(c[0]-mean)/sd:0.0;
   int down=0; for(int k=0;k<12;k++){ if(c[k]<c[k+1]) down++; else break; }
   int up=0;   for(int k=0;k<12;k++){ if(c[k]>c[k+1]) up++;   else break; }
   double ret=(c[1]!=0)?(c[0]-c[1])/c[1]:0.0; double mv=InpV4_dayMovePct/100.0;
   int buy = (rsi<InpV4_RSIlo?1:0)+(z<-InpV4_BBz?1:0)+(down>=InpV4_streak?1:0)+(ret<-mv?1:0);
   int sell= (rsi>InpV4_RSIhi?1:0)+(z> InpV4_BBz?1:0)+(up  >=InpV4_streak?1:0)+(ret> mv?1:0);
   if(buy>=4 && buy>sell) return 1;
   if(sell>=4 && sell>buy && InpV4AllowShort) return -1;
   return 0;
}
void ManageV4Exit()
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=g_mV4) continue;
      int heldDays=(int)((TimeCurrent()-(datetime)posinfo.Time())/86400);
      if(heldDays>=InpV4_MaxHoldDays){ if(trade.PositionClose(tk)&&InpVerboseLog)
         ChienLog(StringFormat("[v4 TIME EXIT %dd] %s",heldDays,posinfo.Symbol())); }
   }
}
int g_v4Tries[MAXLEG];   // v1.01: v4のバー内再試行カウンタ

void V4Fail(int i, datetime db, string why)
{
   g_v4Tries[i]++;                                   // 30秒タイマーで再試行(最大120回≈1時間)
   if(g_v4Tries[i]>=120){
      ChienLog(StringFormat("[v4 GIVEUP] %s %s %d回失敗→当バー断念",g_v4Sym[i],why,g_v4Tries[i]));
      g_lastV4Bar[i]=db; g_v4Tries[i]=0;
   }
}

void EntriesV4()
{
   if(g_nV4==0) return;
   if(HolidayBlocked(TimeGMT())) return;
   trade.SetExpertMagicNumber(g_mV4);
   for(int i=0;i<g_nV4;i++){
      if(g_atrD1[i]==INVALID_HANDLE) continue;
      string sym=g_v4Sym[i];
      datetime db=(datetime)iTime(sym,PERIOD_D1,0);
      if(db==0 || db==g_lastV4Bar[i]) continue;
      // v1.01修正: バー消費は「成立/合議不成立の確定/既保有」時のみ。
      // 旧実装は判定前に消費していたため、データ未同期・発注失敗が当日空振りに恒久化した。
      if(CountPos(sym,g_mV4)>0){ g_lastV4Bar[i]=db; g_v4Tries[i]=0; continue; }
      int sig=V4Signal(sym,g_rsiD1[i]);
      if(sig==-99){ V4Fail(i,db,"データ未同期"); continue; }
      if(sig==0){
         if(InpVerboseLog && g_v4Tries[i]==0) ChienLog(StringFormat("[v4 EVAL] %s 合議不成立(バー%s)",sym,TimeToString(db,TIME_DATE)));
         g_lastV4Bar[i]=db; g_v4Tries[i]=0; continue; }
      double atr=AtrAt(g_atrD1[i]);
      if(atr<=0){ V4Fail(i,db,"ATR未取得"); continue; }
      double sd=InpV4_SLatr*atr; double tpd=InpV4_RR*sd;
      double notional=g_initBal*g_v4W[i]*InpMult;
      double lots=LotsForNotional(sym,notional);
      if(lots<InpMinLot){ g_lastV4Bar[i]=db; g_v4Tries[i]=0; continue; }   // 恒久条件=消費
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      bool ok=false;
      if(sig>0){ double e=SymbolInfoDouble(sym,SYMBOL_ASK);
         double sl=NormalizeDouble(e-sd,dg), tp=NormalizeDouble(e+tpd,dg);
         ok=trade.Buy(lots,sym,0.0,sl,tp,"RFIv4_"+sym);
         if(ok){
            if(InpVerboseLog) ChienLog(StringFormat("[v4 ENTRY] LONG %s lots=%.2f notional=%.0f",sym,lots,notional));
            if(InpNotifyEntries) Notify(StringFormat("IN v4 L %s %.2f",sym,lots)); } }
      else     { double e=SymbolInfoDouble(sym,SYMBOL_BID);
         double sl=NormalizeDouble(e+sd,dg), tp=NormalizeDouble(e-tpd,dg);
         ok=trade.Sell(lots,sym,0.0,sl,tp,"RFIv4_"+sym);
         if(ok){
            if(InpVerboseLog) ChienLog(StringFormat("[v4 ENTRY] SHORT %s lots=%.2f notional=%.0f",sym,lots,notional));
            if(InpNotifyEntries) Notify(StringFormat("IN v4 S %s %.2f",sym,lots)); } }
      if(ok){ g_lastV4Bar[i]=db; g_v4Tries[i]=0; }
      else  V4Fail(i,db,StringFormat("発注失敗ret=%d",(int)trade.ResultRetcode()));
   }
}

//===== Hold (Instant版は既定OFF。ONにする前にdocs/176 §7.8.2を確認) =====
void EntriesHold()
{
   if(g_nHold==0) return;
   if(HolidayBlocked(TimeGMT())) return;
   trade.SetExpertMagicNumber(g_mHold);
   for(int i=0;i<g_nHold;i++){
      string sym=g_holdSym[i];
      if(CountPos(sym,g_mHold)>0) continue;
      datetime now=TimeCurrent();
      if(g_lastHoldTry[i]!=0 && now-g_lastHoldTry[i]<3600) continue;   // 再試行は1時間毎
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID);
      double pt=SymbolInfoDouble(sym,SYMBOL_POINT);
      if(ask<=0||bid<=0||pt<=0) continue;
      if((ask-bid)/pt>InpHoldMaxSpreadPts){ g_lastHoldTry[i]=now; continue; }
      double notional=g_initBal*g_holdW[i]*InpMult;
      double lots=LotsForNotional(sym,notional);
      g_lastHoldTry[i]=now;
      if(lots<InpMinLot) continue;
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      double sl=NormalizeDouble(ask*(1.0-InpHoldCatSLPct/100.0),dg);
      if(trade.Buy(lots,sym,0.0,sl,0.0,"RFIHold_"+sym)){
         if(InpVerboseLog) ChienLog(StringFormat("[Hold ENTRY] LONG %s lots=%.2f notional=%.0f SL=%.1f",sym,lots,notional,sl));
         if(InpNotifyEntries) Notify(StringFormat("IN Hold %s %.2f",sym,lots)); }
   }
}
//+------------------------------------------------------------------+
//| 残存リスク(誠実な記録・docs/175/176 §7.8.2):                      |
//|  ・本構成は直近12ヶ月窓で選び直近窓で校正=構造的に楽観。          |
//|    全期間参考では2018年型(−7.7%)にトレーリング−6%へ接触し得る=    |
//|    口座喪失シナリオ(掛金$599+将来収益)。4.0xでも消えない。        |
//|  ・トレーリングMLLはbalance-HWM基準(FN)、EAはequity-HWM追跡=      |
//|    保守側。ただしPD稼働期のHWMはInpHwmOverrideで手動引継ぎが必要。|
//|  ・数値(docs/176 §7.8.2)は4.8x系列×5/6+JP225除外の近似。         |
//|    recentfit_screen.pyのInstant構成(JP225なし・4.0x)再実行が正式値|
//|    =残タスク。                                                    |
//|  ・Mon GBPJPY/AUDJPYはFTMO PDのv7と同一日・同方向(別業者=可)。    |
//|    FN内ではチャレンジ側にA案/B案を並行配備するとInstant↔チャレンジ|
//|    接触が発生(docs/176 §7.8.2)。配備前に§7.6.1回答を確認。        |
//|  ・想定元本サイジング: 研究セル(価格変化率×重み)と直接パリティ。  |
//|  ・日次ガードはティック評価だが週末ギャップ/急変時のスリップは    |
//|    防げない(docs/169クラッシュ監査参照)。                         |
//+------------------------------------------------------------------+
