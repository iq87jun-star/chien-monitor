//+------------------------------------------------------------------+
//| ★【宝くじ版】FTMO 100k 2-Step 口座531343523 EA10L(2026-09-29 ユーザー決定「宝くじで良い」): 残高 91,988(−8.0%)から目標 110,000 を狙う。|
//|   床ガードを −9.5%(90,500)に広げて FTMO 失格線 90,000 の直前まで使う。日次ガード 4% は初期残高基準のため実質は失格線が先に来る。 |
//| ★FTMO 100k 2-Step 口座531343523 EA10: EA8 型(Mon 4 ×3.3 + GER40 ブレイク ×2.0)+ Hold XAUUSD 名目 0.3(docs/319)|
//|   RF5 A案(5 スリーブ ×4.8)の置換候補。docs/290: RF5 は S2(Mon GBPJPY)以外の 4 スリーブが 5 年でマイナス。|
//|   docs/318 §3: ブック全体の Hold・非 FX 比率(8%)を推奨 25% に寄せるため、FTMO 100k に Hold XAUUSD を載せる。|
//|   Mon 4: GBPJPY .260 / EURJPY .266 / AUDJPY .215 / USDJPY .258(逆ボラ加重)×3.3・4/6/8/10 UTC の 4 ショット × 24h |
//|   Brk : GER40 H1 ドンチャン 120 本の高値更新で買い・2ATR トレイル・最長 240h・×2.0(docs/296 Q52・docs/297)  |
//|   Hold: XAUUSD 連続 LONG・名目 = 基準残高 × 0.3 × InpHoldMult(1.0)・災害 SL 15% のみ(EA9 と同機構)          |
//|   FTMO 2-Step 100k: P1 +10%・日次 5%(EA 4%)・全体 10%(EA 床 −9%)・ロック 9.9/10.05                          |
//|   ⚠RF5(Magic 941200 系)を外してから装着。RF5 の建玉は手動クローズしてフラット化を確認                       |
//|   ⚠資金化後の FTMO Account(非 Swing)は週末持越し不可 = Hold と衝突。資金化時は InpHoldEnable=false で再アタッチ|
//|   ⚠GER40 ブレイクと Mon 4 は #521100397(EA8)と同一取引になる(同一名義・FTMO 上限 $400k の内側。docs/181 §3.1)|
//|   Magic 944800(FTMO 既存 943xxx / 944100 / 944200 / 944700 と別)。期限 2027-03-31                              |
//+------------------------------------------------------------------+
#property copyright "chien-monitor research"
#property version   "1.18"   // v1.18(2026-12-05 docs/241 §1cf・docs/548 Q305 ユーザー「切替」): 月曜の円クロスの倍率 8.0 → 10.0・損失枠の残りに比例した縮小の下限 0.5 → 0.3(いまの残高からの選び方の結論)。ほかの取引ロジック・GER40 ブレイク・夜の指数・ガード・Magic は v1.17 と同一。
// v1.17   // v1.17(2026-11-18 docs/241 §1bn・docs/436・437 ユーザー「切替」): 月曜の円クロスで、前日終値が 200 日線以上の通貨は数量 × 0.5(InpSma200StrongFactor。次の段階の雛形 v1.12・v1.14 と同じコード)。ほかは v1.16 と同じ。/ v1.16(2026-11-17 docs/241 §1bl・docs/509 Q269 ユーザー「切替」): 夜の指数の大きさを前金曜の VIX の帯で変える。25 超〜30 以下の週は v1.15 と同じ(名目 0.5)、30 超の週は 2 倍(名目 1.0)。ほかは v1.15 と同じ(v1.15 = 荒れた週の月曜の夜の指数を追加 + 金の保有を止める・docs/241 §1bk)。
// v1.06   // v1.06(2026-10-21 docs/328 §9m): 未接続・equity 0 ではガード(床・日次・残高)を判定しない。取引ロジックは v1.05 と同一。   // v1.05(2026-10-12 ユーザー「1 番高くなる形で」(docs/349 §9・docs/241 §1y): 6 月の月収期待を最大化する設定。ロジック・ガード・Magic 不変。) ← v1.04(2026-10-11 ユーザー「全て切り替え」(docs/349 §6c・docs/241 §1w): +2σ を 2027-06 までに入れる倍率。ロジック・ガード・Magic 不変。) ← v1.03(2026-10-11・docs/241 §1v・docs/349 §6): ユーザー「切替」で InpMult 3.3 → 6.6・InpBrkMult 2.0 → 4.0・InpHoldMult 1.0 → 2.0(全スリーブ 2 倍。床 −9.5% 下の MC: 資金化 46% / 失格 54%・+2σ 到達 2027-08-17)。ロジック不変。v1.02(2026-10-07・Q111 docs/327): VPS ログ送信(InpLogUrl・Apps Script)を追加。取引ロジックは v1.01 と同一   // EA10L 宝くじ版(2026-09-29): 床 −9.5%。EA10 (2026-09-28): EA8 v1.34 + Hold XAUUSD 名目 0.3(InpHoldMult)。FTMO 100k #531343523 用(docs/319)
#property strict
#property description "[EA10L v1.17 FTMO 100k 2-Step] Mon4 x8.0 (VIX exit) + GER40 breakout + Monday-night index leg in high-VIX weeks (notional 0.5, x2 when VIX > 30). Hold XAUUSD disabled. Daily guard -4 (rule 5), floor -9, lock 9.9/10.05. Expiry-enforced re-screen."

#include <Trade/Trade.mqh>
#include <Trade/PositionInfo.mqh>

//==================================================================
// Q111(docs/327・2026-10-07): VPS ログ送信。EA の Print/PrintFormat は ChienLog 経由(端末ログはそのまま)で
// 送信キューに積まれ、InpLogUrl(Google Apps Script の /exec)へ HTTPS POST される。送信失敗は取引に影響させない。
// 送る物: LOG(ログ行)・SNAP(毎時: 残高/有効証拠金/証拠金/建玉)・DEAL(約定: 理由 SL/TP/EXPERT 等)・INIT/DEINIT。
// 事前準備: ツール→オプション→エキスパート「WebRequest を許可する URL」に https://script.google.com と
//           https://script.googleusercontent.com を追加してから VPS へ移行(設定は移行時に写る)。InpLogUrl 空 = 送信しない。
//==================================================================
#define CHIEN_EA_VERSION "1.02"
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

input group "=== 構成(銘柄:重み CSV。既定=2026-07-30スクリーニング凍結値) ==="
input string InpMonLegs  = "GBPJPY:0.260,EURJPY:0.266,AUDJPY:0.215,USDJPY:0.258"; // Mon 4(逆ボラ加重・合計 1.0)×InpMult = Mon4 ×3.3
input string InpV4Legs   = "";                          // v4: 未使用
input string InpHoldLegs = "XAUUSD:0.3";                // Hold: XAUUSD 連続 LONG・名目 = 基準残高 × 0.3 × InpHoldMult(swap 費用は口座負担・docs/301 §4)
input double InpMult     = 10.0;  // v1.18: 8.0 → 10.0(docs/548 Q305・ユーザー「切替」2026-12-05) // v1.09: 10.0 → 8.0(docs/428 Q187・ユーザー「切替」2026-11-13) // Mon スリーブ倍率(2026-10-12 最大化: 膝・到達 34 / 失格 65%・docs/349 §8a。資金化後 5.0。2026-10-11: 8.0・MC 到達 48% / 失格 52%・+2σ 2027-06-16・docs/349 §6c。旧 3.3 = docs/228 5 年 MC 資金化 83% / 失格 7.9%)

input group "=== 有効期限(直近特化=賞味期限つき。docs/174停止規則) ==="
input datetime InpExpiry = D'2027.03.31 23:59';  // 6ヶ月判定(docs/233 §4)

input group "=== 口座/ガード ==="
input double InpInitialBalance   = 100000.0; // FTMO 100k の初期残高を固定(0=自動は端末変更で基準がずれる。docs/241 §1d)
input bool   InpBaselineReset    = false; // 新フェーズ開始時のみtrue=基準残高を取り直す
input double InpMaxLossLimitPct  = 10.0;  // 失格ライン%(FN Stellar=静的10%)
input double InpAccountFloorDDPct= 9.5;   // 宝くじ版: 全停止ライン −9.5%(90,500。FTMO 失格線 90,000 の直前まで使う)
input double InpDailyStopPct     = 4.0;   // 日次equity−この%で当日新規停止(規約−5%手前)

input group "=== v1.44 balance基準日次ガード(docs/170/171) ==="
input double InpBalGuardPct      = 4.0;   // equity≤日開始balance−この%で全決済+当日停止(0=無効)
input int    InpBalGuardMaxMonth = 2;     // 月内発動上限(超過は月末まで新規停止)

input group "=== 利益ロック(FN Stellar P1=+8%。P2は5.05/4.9に変更) ==="
input bool   InpProfitLockEnable = true;
input double InpLockArmPct    = 10.05;   // v1.07(2026-11-03 docs/393 Q105): Arm = Close(旧 9.9)。Arm<Close の帯に建玉なしで着地すると通過も再開もしない「滞留」を無くす   // equity+この%で新規停止
input double InpLockClosePct  = 10.05;  // equity+この%で全決済し恒久ロック(PASS_LOCK)
input double InpProfitStopPct = 10.1;   // +この%で新規停止(保険)

input group "=== プッシュ通知(docs/112) ==="
input bool   InpNotifyEnable     = true;
input bool   InpNotifyEntries    = true;
input double InpNotifyDayWarnPct = 3.0;   // 日次−この%で警告

input group "=== Mon レッグ設定(月曜マルチショット・docs/09系パリティ) ==="
input string InpMonHoursUTC   = "4,6,8,10";
input int    InpMonHoldHours  = 24;
input int    InpAtrPeriodH1   = 24;
input double InpCatastropheATR= 3.0;    // 災害SL=3.0×ATR(H1)。2026-09-27 ユーザー決定 docs/313 §5 B 案(2.5 → 3.0: 発動 34→27%・5 年 +0.5pt・最悪日 −0.3pt)
input double InpMinStopPips   = 10.0;
input double InpMaxSpreadPips = 3.0;
input string InpMonSpreadCaps = "GBPJPY:2.9,EURJPY:2.5,AUDJPY:2.9,USDJPY:2.0";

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

input group "=== Hold レッグ設定(連続LONG) ==="
input bool   InpHoldEnable    = false;  // v1.15: 金の保有を止める(2026-11-17 ユーザー「金は外して」・docs/493・494)。true に戻すと従来どおり建て直す  // false=Hold レッグ停止(資金化後の非 Swing 口座では false・手決済を維持したい時も false)
input double InpHoldCatSLPct  = 15.0;   // 災害SL: 建値−この%(研究はSLなし・保険のみ)
input double InpHoldMaxSpreadPts = 3000.0;
input double InpHoldMult      = 3.0;    // Hold 専用倍率(2026-10-12 最大化: 3.0)(名目 = 基準残高 × 重み × この値。Mon の InpMult とは独立・docs/319)

input group "=== 時間帯セル Sess(docs/233-235・v1.10) ==="
input bool   InpSessEnable        = false;  // docs/249: Sess 族は無効。false 固定
input string InpSessLegs          = "EURGBP:S:20:4:0.1745,NZDUSD:S:20:4:0.0715,AUDUSD:S:20:4:0.0855,EURGBP:S:16:4:0.0865,USDCHF:S:0:4:0.0815"; // SYM:方向:建てUTC時:保有h:重み
input double InpSessMult          = 3.3;   // Sess 専用倍率(名目=基準残高×重み×倍率)
input double InpSessMaxSpreadPips = 1.5;   // 建て時スプレッド上限(pip)。超過は見送り
input double InpSessMinStopPips   = 15.0;  // 災害SL最小幅(21 UTC のスプレッド拡大を内側で受ける)
input string InpSessSkipDates     = "2026.09.16,2026.10.28,2026.12.09"; // Sess を建てない日(FOMC 決定日・UTC)。2027 年分は要更新

input group "=== GER40 ブレイク Brk(docs/296 Q52 セル・v1.30) ==="
input bool   InpBrkEnable      = true;
input string InpBrkSymbol      = "GER40";   // 業者表記は自動解決(GER40.cash 等)
input int    InpBrkN           = 120;       // ドンチャン: 直前 N 本(確定バー)の高値更新で買い
input double InpBrkAtrTrail    = 2.0;       // 出口: 建て後の最高終値から この×ATR24(建て時) 戻った終値で次バー始値決済
input int    InpBrkMaxHours    = 240;       // 最長保有(H1 本数)
input double InpBrkWeight      = 1.0;       // 名目=基準残高×重み×倍率
input double InpBrkMult        = 6.0;       // 倍率(2026-10-12 最大化: 6.0。docs/296 §7: Mon4×3.3 + GER40×2 → 資金化 84% / 失格 10.5%)
input double InpBrkMaxSpreadPts= 5.0;       // 建て時スプレッド上限(ポイント)
input double InpBrkCatSLAtr    = 6.0;       // 災害SL = 建値 − この×ATR24(研究は SL 無し。保険のみ・0=無し)

input group "=== 防御フィルタ(docs/148) ==="
input bool   InpHolidayFilterEnable = true; // 12/20〜1/3は新規停止
input string InpJpHolidayMondays = "2026.10.12,2026.11.02,2026.11.23,2027.01.11,2027.02.22,2027.03.22,2027.05.03,2027.07.19,2027.09.20,2027.10.11,2027.11.22"; // 日本の祝日月曜 + 翌火曜が祝日の月曜(UTC 日付)。JPY を含む Mon を建てない(docs/303 Q53・docs/304 Q56)。2028 年分は要追記
input string InpBojTuesdays = "";   // 日銀 金融政策決定会合の結果公表日のうち火曜のもの(UTC 日付・"2028.xx.xx,..." 形式)。前日(月曜)の円クロス Mon ショットを同日 InpBojExitHourUtc 時 UTC に手仕舞い(docs/412 Q175・2026-11-09 切替)。日銀公表の 2026-12〜2027-12 の決定日に火曜は無いため空 = 無効。2028 年日程の公表時(2027 年 6 月頃)に追記
input int    InpBojExitHourUtc = 20;  // 同上の手仕舞い時刻(UTC)。0 以下で無効
input bool   InpJpHolidayJpyOnly = true;   // true=JPY を含む Mon レッグのみ見送り / false=Mon 全レッグ
input string InpAuNzHolidayMondays = "2026.10.05,2026.10.26,2026.12.28,2027.01.04,2027.02.08,2027.03.29,2027.04.26,2027.06.07,2027.06.14,2027.10.04,2027.10.25,2027.12.27"; // 豪(NSW)・NZ の祝日月曜(UTC 日付)。AUD/NZD を含む Mon レッグを建てない(docs/304 Q56: 該当日は平均 −2.7 bps)。2028 年分は要追記

input group "=== 共通 ==="
input double InpMinLot = 0.01;
input double InpMaxLot = 50.0;
input long   InpMagicBase = 944800;  // EA10 v1.00 と同じ基底(VPS で稼働中の EA10 の建玉 944803 を引き継ぐ)  // Mon=+1/v4=+2/Hold=+3/Sess=+5/Brk=+6(RF5 941200・EA8 944100 と別)
input int    InpSlippagePoints = 30;
input group "=== SKEW 門(docs/409 Q173・docs/410 Q174・2026-11-13 ユーザー「切替」・docs/429 Q188) ==="
input bool   InpSkewGateEnable = true;    // 2026-11-13 切替(docs/429 Q188・docs/241 §1at): 有効。損切り・日次ガード込みの口座モデルで失格が下がる(見送る月曜の平均はほぼゼロ)。取得不可のときは従来どおり建てる // 前金曜の CBOE SKEW 終値が直近 252 営業日の InpSkewQuantile 分位「超」の月曜は円クロスの Mon レッグを建てない
input string InpSkewUrl        = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/SKEW_History.csv"; // 事前準備: オプション→エキスパートの WebRequest 許可 URL に https://cdn-api.cboe.com を追加。未許可・取得失敗・データが古い = 門を閉じない(従来どおり建てる)
input int    InpSkewWindow     = 252;    // 分位の母集団(営業日)
input double InpSkewQuantile   = 0.80;   // この分位「超」で見送り
input int    InpSkewMaxAgeDays = 4;      // 最新行の日付が当該月曜から何日以内なら有効か(前金曜 = 3 日)
input int    InpSkewTimeoutMs  = 8000;   // WebRequest タイムアウト(ms)
input double InpBufShrinkMin = 0.3;   // v1.18: 0.5 → 0.3(docs/548 Q305・ユーザー「切替」2026-12-05) // v1.11(docs/431 Q192): 月曜レグの数量 × clamp(余裕 ÷ 損失枠, この下限, 1)。余裕 = (有効証拠金 − 失格ライン)÷ 基準残高。その日の最初の判定時に 1 回決める。0 = 無効
input bool   InpVerboseLog = true;
input double InpSma200StrongFactor = 0.5;   // v1.12(docs/436・437): 月曜の円クロスで、直近の確定日足の終値が 200 日単純移動平均以上の通貨は数量 × この値(下にいる通貨は 1.0)。1.0 = 無効。日足が 200 本取れない時は 1.0(従来どおり)

//==================================================================
CTrade        trade;
CPositionInfo posinfo;

#define MAXLEG 8
string  g_monSym[MAXLEG];  double g_monW[MAXLEG];  int g_nMon=0;
string  g_v4Sym[MAXLEG];   double g_v4W[MAXLEG];   int g_nV4=0;
string  g_holdSym[MAXLEG]; double g_holdW[MAXLEG]; int g_nHold=0;
string  g_sesSym[MAXLEG]; bool g_sesShort[MAXLEG]; int g_sesH0[MAXLEG]; int g_sesSpan[MAXLEG]; double g_sesW[MAXLEG]; int g_nSes=0;   // v1.10
int      g_atrH1Ses[MAXLEG]; datetime g_lastSes[MAXLEG]; datetime g_sesSkip[MAXLEG];
int     g_monHours[]; int g_atrH1[MAXLEG]; int g_atrD1[MAXLEG]; int g_rsiD1[MAXLEG];
datetime g_skewWeek=0; int g_skewState=0; int g_skewTries=0; datetime g_skewLastTry=0;   // v1.14 SKEW 門: 週キー(月曜日付)・状態 0=未取得 1=見送り 2=建てる・取得試行回数
datetime g_bufDay=0; double g_bufF=1.0;   // v1.11 余裕比例の縮小: 日付(UTC)と当日の倍率
datetime g_lastShotMon[MAXLEG*8];
datetime g_lastV4Bar[MAXLEG];
datetime g_lastHoldTry[MAXLEG];
double   g_initBal=0.0;
datetime g_smaDay[MAXLEG]; double g_smaF[MAXLEG];  // v1.12 200 日線による縮小: 通貨ごとの日付(UTC)と当日の倍率
double   g_dayStartEq=0.0, g_dayStartBal=0.0;
datetime g_curDay=0, g_balBlockDay=0;
int      g_balFireMonth=-1, g_balFires=0;
bool     g_balMonthHalt=false;
bool     g_halted=false, g_dayBlocked=false, g_passLocked=false, g_expired=false;
string   g_ntfBuf=""; bool g_ntfArm=false; datetime g_ntfWarnDay=0;
string   g_gvName="";
long     g_mMon=0, g_mV4=0, g_mHold=0, g_mSes=0, g_mBrk=0, g_mNight=0;   // v1.15: Night
string   g_brkSym=""; datetime g_brkLastBar=0; double g_brkExt=0.0, g_brkAtr=0.0; datetime g_brkEntry=0;   // v1.30 Brk
string   g_sizeWarned="";

//==================================================================
string ResolveSymbol(string want)
{
   string suf[]={"",".pi",".raw",".ecn",".stp",".pro",".cash",".r",".c",".m","m",".spot","-cash",".sd","+",".i","_SB","_raw",".a",".z"};
   string bases[]; ArrayResize(bases,40); int nb=0;
   bases[nb++]=want;
   string U=want; StringToUpper(U);
   if(StringFind(U,"JP225")>=0 || StringFind(U,"JPN")>=0 || StringFind(U,"NIK")>=0){
      bases[nb++]="JP225"; bases[nb++]="JPN225"; bases[nb++]="NIKKEI225"; bases[nb++]="JP225Cash"; bases[nb++]="NI225"; bases[nb++]="JPN225.cash"; }
   if(StringFind(U,"UK100")>=0 || StringFind(U,"FTSE")>=0){                      // 本焼き込み: UK100別名
      bases[nb++]="UK100"; bases[nb++]="FTSE100"; bases[nb++]="UK100Cash"; bases[nb++]="UK100.cash"; }
   if(StringFind(U,"WTI")>=0 || StringFind(U,"USOIL")>=0 || StringFind(U,"XTI")>=0){  // 本焼き込み: WTI別名
      bases[nb++]="WTI"; bases[nb++]="USOIL"; bases[nb++]="XTIUSD"; bases[nb++]="USOUSD";
      bases[nb++]="USOil"; bases[nb++]="CrudeOIL"; bases[nb++]="OILUSD"; }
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
// v1.10: "SYM:S|L:H0:SPAN:W"
int ParseSessLegs(string csv)
{
   string parts[]; int n=StringSplit(csv,',',parts); int k=0;
   for(int i=0;i<n && k<MAXLEG;i++){
      string kv[]; if(StringSplit(parts[i],':',kv)!=5) continue;
      string sym=kv[0]; StringTrimLeft(sym); StringTrimRight(sym);
      string d=kv[1]; StringTrimLeft(d); StringTrimRight(d); StringToUpper(d);
      int h0=(int)StringToInteger(kv[2]); int span=(int)StringToInteger(kv[3]); double w=StringToDouble(kv[4]);
      if(StringLen(sym)==0 || (d!="S" && d!="L") || h0<0 || h0>23 || span<1 || span>23 || w<=0){ ChienLog(StringFormat("⚠ Sess: 書式不正 '%s'",parts[i])); continue; }
      string r=ResolveSymbol(sym);
      if(r==""){ ChienLog(StringFormat("⚠ Sess: 銘柄'%s'を解決できず→スキップ",sym)); continue; }
      if(r!=sym) ChienLog(StringFormat("[銘柄解決] Sess %s → %s",sym,r));
      g_sesSym[k]=r; g_sesShort[k]=(d=="S"); g_sesH0[k]=h0; g_sesSpan[k]=span; g_sesW[k]=w; k++;
   }
   return k;
}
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
double PipOf(string s){
   // 非FX(指数/暗号等)対応: pip=point×10。5桁/3桁FXでは従来値(0.0001/0.01)と一致。
   double pt=SymbolInfoDouble(s,SYMBOL_POINT);
   if(pt>0) return pt*10.0;
   return (StringFind(s,"JPY")>=0)? 0.01 : 0.0001; }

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
// notionalMoney = 建玉の想定元本(口座通貨)。lots = notional / (1ロットの元本価値)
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
bool IsMine(long m){ return (m==g_mMon||m==g_mV4||m==g_mHold||m==g_mSes||m==g_mBrk||m==g_mNight); }
void CloseAllMine(string why){
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(IsMine(posinfo.Magic())) trade.PositionClose(tk); }
   if(InpVerboseLog) ChienLog(StringFormat("[CLOSE ALL %s]",why));
}

void Notify(string s){ if(!InpNotifyEnable) return; if(g_ntfBuf!="") g_ntfBuf+=" | "; g_ntfBuf+=s; }
void FlushNotify(){
   if(g_ntfBuf=="") return;
   string msg="[RF10L] "+g_ntfBuf;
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
//--- v1.14 SKEW 門(docs/409・410): 前金曜の CBOE SKEW の 252 日分位 > 0.80 なら当該月曜の Mon レッグを建てない。
//    CSV(DATE,SKEW・MM/DD/YYYY)を週 1 回 WebRequest で取得。取得不可(許可 URL 未登録 err 4014・タイムアウト・古いデータ)は fail-open = 建てる。
bool SkewGateBlocked(datetime utc)
{
   if(!InpSkewGateEnable || StringLen(InpSkewUrl)==0) return false;
   MqlDateTime u; TimeToStruct(utc,u); if(u.day_of_week!=1) return false;
   datetime monday=utc-(utc%86400);
   if(g_skewWeek!=monday){ g_skewWeek=monday; g_skewState=0; g_skewTries=0; g_skewLastTry=0; }
   if(g_skewState==1) return true;
   if(g_skewState==2) return false;
   if(g_skewTries>=6 || (g_skewLastTry>0 && utc-g_skewLastTry<600)) return false;   // 10 分間隔・週 6 回まで再試行、その間は建てる
   g_skewTries++; g_skewLastTry=utc;
   char data[]; char res[]; string rh;
   int code=WebRequest("GET",InpSkewUrl,"",InpSkewTimeoutMs,data,res,rh);
   if(code!=200){ int err=GetLastError();
      ChienLog(StringFormat("[SKEW GATE] 取得失敗 code=%d err=%d(%s)→ 門を閉じず建てる(試行 %d/6)",code,err,(err==4014?"WebRequest 不許可: 許可 URL に https://cdn-api.cboe.com を追加":"通信/応答"),g_skewTries));
      return false; }
   string body=CharArrayToString(res,0,WHOLE_ARRAY,CP_UTF8); string lines[]; int n=StringSplit(body,'\n',lines);
   datetime dts[]; double vals[]; ArrayResize(dts,0); ArrayResize(vals,0);
   for(int i=1;i<n;i++){ string ln=lines[i]; StringTrimRight(ln); StringTrimLeft(ln); if(StringLen(ln)<8) continue;
      string parts[]; if(StringSplit(ln,',',parts)<2) continue; string dp[]; if(StringSplit(parts[0],'/',dp)!=3) continue;
      datetime d=StringToTime(StringFormat("%s.%s.%s",dp[2],dp[0],dp[1])); double v=StringToDouble(parts[1]); if(d<=0||v<=0) continue;
      int k=ArraySize(dts); ArrayResize(dts,k+1); ArrayResize(vals,k+1); dts[k]=d; vals[k]=v; }
   int m=ArraySize(vals);
   if(m<InpSkewWindow+1){ ChienLog(StringFormat("[SKEW GATE] 行数不足 %d → 建てる",m)); g_skewState=2; return false; }
   // 当該月曜より前の最新行(前金曜)。月曜から InpSkewMaxAgeDays 日より古ければ無効(建てる)
   int last=-1; for(int i=m-1;i>=0;i--){ if(dts[i]<monday){ last=i; break; } }
   if(last<InpSkewWindow || (monday-dts[last])>(datetime)(InpSkewMaxAgeDays*86400)){
      ChienLog(StringFormat("[SKEW GATE] 最新行 %s が古い/不足 → 建てる",(last>=0?TimeToString(dts[last],TIME_DATE):"-"))); g_skewState=2; return false; }
   int below=0; for(int i=last-InpSkewWindow;i<last;i++) if(vals[i]<vals[last]) below++;
   double pct=(double)below/InpSkewWindow; bool block=(pct>InpSkewQuantile); g_skewState=(block?1:2);
   ChienLog(StringFormat("[SKEW GATE] %s SKEW=%.2f 分位=%.2f(窓 %d)→ %s(docs/409・410)",TimeToString(dts[last],TIME_DATE),vals[last],pct,InpSkewWindow,(block?"今週の Mon は見送り":"建てる")));
   if(block && InpNotifyEnable) Notify(StringFormat("SKEW gate: skip Mon %s (pct %.2f)",TimeToString(monday,TIME_DATE),pct));
   return block;
}
//--- v1.11(docs/431 Q192): 損失枠の残りに比例して月曜レグの数量を絞る。余裕が損失枠(InpMaxLossLimitPct)と同じなら 1.0、半分なら 0.5。利益側では 1.0 のまま。
double BufShrink(datetime utc)
{
   if(InpBufShrinkMin<=0.0 || g_initBal<=0.0) return 1.0;
   datetime day=utc-(utc%86400);
   if(g_bufDay==day) return g_bufF;
   double mdd=InpMaxLossLimitPct/100.0; if(mdd<=0.0) return 1.0;
   double eq=AccountInfoDouble(ACCOUNT_EQUITY);
   double buf=(eq-g_initBal*(1.0-mdd))/g_initBal;
   double f=MathMin(MathMax(buf/mdd,InpBufShrinkMin),1.0);
   g_bufDay=day; g_bufF=f;
   ChienLog(StringFormat("[BUF SHRINK] %s equity=%.2f 余裕=%.2f%% 損失枠=%.1f%% → 月曜の数量 x%.2f(下限 %.2f・docs/431)",TimeToString(day,TIME_DATE),eq,buf*100.0,mdd*100.0,f,InpBufShrinkMin));
   return f;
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
// v1.13(docs/471 Q232・docs/472 Q233・docs/492 Q252・2026-11-16 ユーザー「切替 宝くじ」): 月曜の円クロスの決済を前金曜の VIX で切り替える。
// 前金曜の VIX(CBOE の日次 CSV: DATE,OPEN,HIGH,LOW,CLOSE・MM/DD/YYYY)の終値が InpVixExitThreshold 以下の週は、月曜に建てた円クロスを同日 InpVixExitHourUtc:InpVixExitMinute(UTC)に決済する。
// 超の週と、取得できない週(許可 URL 未登録 err 4014・通信失敗・古いデータ)は従来どおり InpMonHoldHours 時間後に決済する。数量・損切り・ガードは変えない。
// 事前準備: ツール→オプション→エキスパート「WebRequest を許可する URL」に https://cdn-api.cboe.com を追加(未登録でも取引は従来どおり続く)。
//==================================================================
input group "=== v1.13 月曜の円クロスの決済を VIX で切り替える(docs/471・472・473) ==="
input bool   InpVixExitEnable    = true;    // true = 前金曜の VIX が下の値以下の週は、月曜の円クロスを同日の下の時刻(UTC)に決済。false = 常に従来どおり
input string InpVixUrl           = "https://cdn-api.cboe.com/api/global/us_indices/daily_prices/VIX_History.csv"; // 許可 URL に https://cdn-api.cboe.com を追加
input double InpVixExitThreshold = 25.0;    // この値「以下」の週は早く決済(超の週は従来どおり)
input int    InpVixExitHourUtc   = 20;      // 早く決済する時刻(UTC・時)。0 以下で無効
input int    InpVixExitMinute    = 0;      // 同(分)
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
// v1.15 荒れた週の月曜の夜の指数(docs/503・504・505)
// 前金曜の VIX 終値が InpNightVixMin を超えた週だけ、月曜 InpNightEntryHourUtc 時(UTC)に指数を買い、火曜 InpNightExitHourUtc 時(UTC)に決済する。
// VIX は v1.13 の取得処理(VixWeekState)を使う。取得できない週・VIX が古い週・しきい値以下の週は建てない(分からない時は建てない)。
// 研究の作り: 20:00 UTC の始値で建て、翌日 13:00 UTC の始値で決済。損切り = 建値 − 3.0 × ATR24(直前 24 本の 1 時間足の高安の平均)。
// 大きさ: 名目 = 基準残高 × 重み × InpNightMult × 余裕比例の縮小。既定 0.5 は研究の大きさ(円クロス 8 倍 × 0.25 = 2.0)の 4 分の 1。
//==================================================================
input group "=== v1.15 荒れた週の月曜の夜の指数(docs/503〜505) ==="
input bool   InpNightEnable         = true;    // false = このレグを止める(建玉があれば決済時刻の管理だけ続ける)
input string InpNightLegs           = "US100:0.2,US500:0.2,US30:0.2,JP225:0.2,UK100:0.2"; // 指数と重み(合計 1.0)
input double InpNightMult           = 0.5;     // 名目 = 基準残高 × 重み × この値(0.5 = 研究の 4 分の 1。研究どおりは 2.0)
input double InpNightVixMin         = 25.0;    // 前金曜の VIX がこの値を「超えた」週だけ建てる
input double InpNightHighVix        = 30.0;    // v1.16: 前金曜の VIX がこの値を「超えた」週は、下の倍率を掛ける(docs/509)
input double InpNightHighMult       = 2.0;     // v1.16: 上の週の倍率(1.0 = v1.15 と同じ。0 以下は 1.0 として扱う)
input int    InpNightEntryHourUtc   = 20;      // 月曜のこの時(UTC)に建てる
input int    InpNightEntryWindowMin = 50;      // 上の時刻からこの分数の間だけ建てを試みる
input int    InpNightExitHourUtc    = 13;      // 火曜のこの時(UTC)に決済する
input double InpNightSLAtr          = 3.0;     // 損切り = 建値 − この値 × ATR24(0 = 損切りなし)
input double InpNightMaxSpreadBps   = 5.0;     // スプレッドが価格のこの bps を超える間は建てない
string   g_nightSym[MAXLEG]; double g_nightW[MAXLEG]; int g_nNight=0; datetime g_nightWeek[MAXLEG]; datetime g_nightSpLog[MAXLEG]; datetime g_nightLogWeek=0;
double NightAtr24(string sym)   // 直前の確定バー 24 本の高安レンジの平均(研究の atr24)
{
   double h[], l[]; if(CopyHigh(sym,PERIOD_H1,1,24,h)<24 || CopyLow(sym,PERIOD_H1,1,24,l)<24) return 0.0;
   double s=0; for(int i=0;i<24;i++) s+=h[i]-l[i]; return s/24.0;
}
double NightBandMult(double vix){ return ((InpNightHighMult>0 && vix>InpNightHighVix) ? InpNightHighMult : 1.0); }   // v1.16: VIX の帯ごとの倍率
void ManageNightExit()
{
   int off=(int)(TimeCurrent()-TimeGMT()); datetime now=TimeGMT();
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=g_mNight) continue;
      datetime openedUtc=(datetime)posinfo.Time()-off; datetime day0=openedUtc-(openedUtc%86400);
      datetime due=day0+86400+InpNightExitHourUtc*3600;
      if(now>=due){ string sy=posinfo.Symbol(); if(trade.PositionClose(tk)) ChienLog(StringFormat("[Night EXIT] %s 火曜 %02d:00 UTC 決済(docs/503)",sy,InpNightExitHourUtc)); }
   }
}
void EntriesNight(datetime utc)
{
   if(!InpNightEnable || g_nNight==0) return;
   MqlDateTime u; TimeToStruct(utc,u);
   if(u.day_of_week!=1 || u.hour!=InpNightEntryHourUtc || u.min>=InpNightEntryWindowMin) return;
   if(HolidayBlocked(utc)) return;
   datetime day0=utc-(utc%86400);
   int vs=VixWeekState(day0,utc);
   if(vs==0) return;                                             // まだ取得できていない(窓の間は 10 分間隔で再試行)
   bool hot=(g_vixVal>InpNightVixMin);                           // 決済の切り替えのしきい値(InpVixExitThreshold)とは別に判定する。VIX が古い・無い週は g_vixVal が 0 のままなので建てない
   if(g_nightLogWeek!=day0){ g_nightLogWeek=day0;
      ChienLog(StringFormat("[Night] 前金曜 VIX=%.2f(しきい値 %.1f・%.1f 超は ×%.2f)→ 今週の月曜の夜の指数は%s%s(docs/503・509)",g_vixVal,InpNightVixMin,InpNightHighVix,NightBandMult(InpNightHighVix+1.0),(hot?"建てる":"見送り"),(hot?StringFormat("・今週の倍率 ×%.2f",NightBandMult(g_vixVal)):""))); }
   if(!hot){
      static datetime s_dry=0;
      if(s_dry!=day0){ s_dry=day0;
         for(int q=0;q<g_nNight;q++){ string sy=g_nightSym[q];
            double a_=SymbolInfoDouble(sy,SYMBOL_ASK), b_=SymbolInfoDouble(sy,SYMBOL_BID); double at=NightAtr24(sy); double nt=g_initBal*g_nightW[q]*InpNightMult*BufShrink(utc);
            ChienLog(StringFormat("[Night DRY] %s 今週は見送り(VIX=%.2f)。建てる場合の試算: lots=%.2f 名目=%.0f spread=%.1f bps atr=%.2f SL 幅=%.2f%%",sy,g_vixVal,LotsForNotional(sy,nt),nt,(a_>0?(a_-b_)/a_*10000.0:-1.0),at,(a_>0?InpNightSLAtr*at/a_*100.0:0.0))); } }
      return; }
   trade.SetExpertMagicNumber(g_mNight);
   for(int s=0;s<g_nNight;s++){
      if(g_nightWeek[s]==day0) continue;
      string sym=g_nightSym[s];
      if(CountPos(sym,g_mNight)>0){ g_nightWeek[s]=day0; continue; }
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID);
      if(ask<=0||bid<=0) continue;
      double spBps=(ask-bid)/ask*10000.0;
      if(spBps>InpNightMaxSpreadBps){
         if(g_nightSpLog[s]!=day0){ g_nightSpLog[s]=day0; ChienLog(StringFormat("[Night WAIT spread] %s %.1f bps > %.1f(窓の間は再試行)",sym,spBps,InpNightMaxSpreadBps)); }
         continue; }
      double atr=NightAtr24(sym); if(atr<=0) continue;
      double notional=g_initBal*g_nightW[s]*InpNightMult*NightBandMult(g_vixVal)*BufShrink(utc);   // v1.16: 30 超の週は倍率を掛ける
      double lots=LotsForNotional(sym,notional);
      if(lots<InpMinLot){ g_nightWeek[s]=day0; if(g_gvName!="") GlobalVariableSet(g_gvName+"_nt"+IntegerToString(s),(double)(long)day0);
         ChienLog(StringFormat("[Night SKIP lot] %s 名目=%.0f では最小ロット未満",sym,notional)); continue; }
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      double sl=(InpNightSLAtr>0? NormalizeDouble(ask-InpNightSLAtr*atr,dg) : 0.0);
      if(trade.Buy(lots,sym,0.0,sl,0.0,"RFNight_"+sym)){
         g_nightWeek[s]=day0; if(g_gvName!="") GlobalVariableSet(g_gvName+"_nt"+IntegerToString(s),(double)(long)day0);
         if(InpVerboseLog) ChienLog(StringFormat("[Night ENTRY] LONG %s lots=%.2f notional=%.0f VIX=%.2f atr=%.2f SL=%s",sym,lots,notional,g_vixVal,atr,DoubleToString(sl,dg)));
         if(InpNotifyEntries) Notify(StringFormat("IN Night %s %.2f",sym,lots));
      } else ChienLog(StringFormat("[Night RETRY] %s 発注失敗ret=%d(窓の間は再試行)",sym,(int)trade.ResultRetcode()));
   }
}
int OnInit()
{
   ChienLog(StringFormat("[INIT BufShrink v1.11] min=%.2f 損失枠=%.1f%%(月曜レグのみ・0 = 無効)",InpBufShrinkMin,InpMaxLossLimitPct));
   ChienLog(StringFormat("[INIT SkewGate v1.10] enable=%s q=%.2f win=%d maxAge=%d url=%s(取得不可は建てる・docs/409/410)",(InpSkewGateEnable?"true":"false"),InpSkewQuantile,InpSkewWindow,InpSkewMaxAgeDays,InpSkewUrl));
   ChienLog(StringFormat("[INIT BojExit/DupGuard v1.08] tuesdays='%s' exitUtc=%d dupGuard=50min",InpBojTuesdays,InpBojExitHourUtc));
   ChienLog(StringFormat("[INIT VixExit v1.13] enable=%s しきい値=%.1f 決済=%02d:%02d UTC 窓=%d 分 maxAge=%d url=%s(取得不可・VIX 超の週は従来どおり %d 時間後・docs/472)",(InpVixExitEnable?"true":"false"),InpVixExitThreshold,InpVixExitHourUtc,InpVixExitMinute,InpVixExitWindowMin,InpVixMaxAgeDays,InpVixUrl,InpMonHoldHours));
   if(!InpAcknowledgeBet){ ChienLog("[STOP] 本EAは直近過剰適合の明示ベット(docs/174)。InpAcknowledgeBet=trueで承認。"); return INIT_FAILED; }
   g_nMon =ParseLegs(InpMonLegs, g_monSym, g_monW, "Mon");
   g_nV4  =ParseLegs(InpV4Legs,  g_v4Sym,  g_v4W,  "v4");
   g_nHold=(InpHoldEnable? ParseLegs(InpHoldLegs,g_holdSym,g_holdW,"Hold") : 0);
   g_nSes =(InpSessEnable? ParseSessLegs(InpSessLegs) : 0);
   int nh=SplitHours(InpMonHoursUTC,g_monHours);
   if(nh>8){ ArrayResize(g_monHours,8); nh=8;                       // v1.02: g_lastShotMon[MAXLEG*8]の範囲保護
      ChienLog("⚠ Mon時刻は最大8個まで→先頭8個のみ使用"); }
   if(g_nMon==0 && g_nV4==0 && g_nHold==0 && g_nSes==0){ ChienLog("レッグが1つも解決できず"); return INIT_FAILED; }
   if(g_nMon>0 && nh==0){ ChienLog("Mon時刻のパース失敗"); return INIT_FAILED; }
   g_mMon=InpMagicBase+1; g_mV4=InpMagicBase+2; g_mHold=InpMagicBase+3; g_mSes=InpMagicBase+5; g_mBrk=InpMagicBase+6; g_mNight=InpMagicBase+7;
   if(InpBrkEnable){ g_brkSym=ResolveSymbol(InpBrkSymbol); if(g_brkSym==""){ ChienLog(StringFormat("⚠ Brk: 銘柄'%s'を解決できず→Brk 無効",InpBrkSymbol)); }
      else { SymbolSelect(g_brkSym,true); if(g_brkSym!=InpBrkSymbol) ChienLog(StringFormat("[銘柄解決] Brk %s → %s",InpBrkSymbol,g_brkSym)); } }

   g_nNight=(InpNightEnable? ParseLegs(InpNightLegs,g_nightSym,g_nightW,"Night") : 0);   // v1.15
   g_gvName=StringFormat("ChienRF_base_%I64d_%I64d",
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

   for(int i=0;i<g_nMon;i++) g_atrH1[i]=iATR(g_monSym[i],PERIOD_H1,InpAtrPeriodH1);
   for(int i=0;i<g_nV4;i++){
      g_atrD1[i]=iATR(g_v4Sym[i],PERIOD_D1,InpV4_ATR);
      g_rsiD1[i]=iRSI(g_v4Sym[i],PERIOD_D1,InpV4_RSI,PRICE_CLOSE); }
   ArrayInitialize(g_lastShotMon,0); ArrayInitialize(g_lastV4Bar,0); ArrayInitialize(g_lastHoldTry,0);
   for(int i=0;i<g_nSes;i++) g_atrH1Ses[i]=iATR(g_sesSym[i],PERIOD_H1,InpAtrPeriodH1);
   ArrayInitialize(g_lastSes,0); ArrayInitialize(g_sesSkip,0);
   trade.SetDeviationInPoints(InpSlippagePoints);
   RestoreOrResetDay();
   double wsum=0; for(int i=0;i<g_nMon;i++) wsum+=g_monW[i];
   for(int i=0;i<g_nV4;i++) wsum+=g_v4W[i];
   ChienLog(StringFormat("[INIT RecentFit] initBal=%.0f mult=%.1f Σw=%.3f (グロス想定≈%.1fx) expiry=%s Magic=%I64d/%I64d/%I64d",
      g_initBal,InpMult,wsum,wsum*InpMult,TimeToString(InpExpiry,TIME_DATE),g_mMon,g_mV4,g_mHold));
   for(int i=0;i<g_nHold;i++){ double nt=g_initBal*g_holdW[i]*InpHoldMult;
      ChienLog(StringFormat("[INIT EA10L v1.04] Hold %s w=%.3f holdMult=%.2f 名目=%.0f → 推定lots=%.2f 災害SL=%.0f%% Magic=%I64d 建玉=%d",g_holdSym[i],g_holdW[i],InpHoldMult,nt,LotsForNotional(g_holdSym[i],nt),InpHoldCatSLPct,g_mHold,CountPos(g_holdSym[i],g_mHold))); }
   { double ws2=0; for(int i=0;i<g_nSes;i++) ws2+=g_sesW[i];
     ChienLog(StringFormat("[INIT Sess v1.10] legs=%d Σw=%.3f mult=%.1f (グロス想定≈%.1fx・同時最大=20-00UTC窓) spreadCap=%.1fpip minSL=%.0fpip Magic=%I64d",
        g_nSes,ws2,InpSessMult,ws2*InpSessMult,InpSessMaxSpreadPips,InpSessMinStopPips,g_mSes)); }
   if(g_brkSym!=""){
      if(GlobalVariableCheck(g_gvName+"_brkext")) g_brkExt=GlobalVariableGet(g_gvName+"_brkext");
      if(GlobalVariableCheck(g_gvName+"_brkatr")) g_brkAtr=GlobalVariableGet(g_gvName+"_brkatr");
      if(GlobalVariableCheck(g_gvName+"_brkin"))  g_brkEntry=(datetime)(long)GlobalVariableGet(g_gvName+"_brkin");
      ChienLog(StringFormat("[INIT Brk v1.30] %s N=%d trail=%.1fATR maxH=%d 名目=%.0f (重み %.2f × 倍率 %.1f) spreadCap=%.1fpt Magic=%I64d 建玉=%d",
         g_brkSym,InpBrkN,InpBrkAtrTrail,InpBrkMaxHours,g_initBal*InpBrkWeight*InpBrkMult,InpBrkWeight,InpBrkMult,InpBrkMaxSpreadPts,g_mBrk,CountPos(g_brkSym,g_mBrk))); }
   ArrayInitialize(g_nightWeek,0); ArrayInitialize(g_nightSpLog,0);
   for(int i=0;i<g_nNight;i++){ string gv=g_gvName+"_nt"+IntegerToString(i); if(GlobalVariableCheck(gv)) g_nightWeek[i]=(datetime)(long)GlobalVariableGet(gv);
      SymbolSelect(g_nightSym[i],true); NightAtr24(g_nightSym[i]);   // 1 時間足の履歴の読み込みを先に促す
      double nt=g_initBal*g_nightW[i]*InpNightMult;
      ChienLog(StringFormat("[INIT Night v1.17] %s w=%.2f 名目=%.0f → 推定lots=%.2f(VIX %.1f 超の週は 名目=%.0f → %.2f)Magic=%I64d 建玉=%d",g_nightSym[i],g_nightW[i],nt,LotsForNotional(g_nightSym[i],nt),InpNightHighVix,nt*NightBandMult(InpNightHighVix+1.0),LotsForNotional(g_nightSym[i],nt*NightBandMult(InpNightHighVix+1.0)),g_mNight,CountPos(g_nightSym[i],g_mNight))); }
   ChienLog(StringFormat("[INIT Night v1.17] enable=%s legs=%d mult=%.2f VIX>%.1f 建て=月曜 %02d:00 UTC(窓 %d 分)決済=火曜 %02d:00 UTC SL=%.1f×ATR24 spreadCap=%.1f bps%s(docs/503〜505)",(InpNightEnable?"true":"false"),g_nNight,InpNightMult,InpNightVixMin,InpNightEntryHourUtc,InpNightEntryWindowMin,InpNightExitHourUtc,InpNightSLAtr,InpNightMaxSpreadBps,(InpVixExitEnable?"":" ⚠ InpVixExitEnable=false のため VIX を取得できず、このレグは建たない")));
   ChienLog(StringFormat("[INIT Hold v1.17] enable=%s(false = 金の保有は新規に建てない。既存の建玉 Magic %I64d は EA では決済しない・ガードの全決済の対象)",(InpHoldEnable?"true":"false"),g_mHold));
   ChienLog("[NOTE] 直近特化トラック(docs/174/175)。正攻法口座とは別口座・別業者推奨。期限後は新規停止=再スクリーニング必須。");
   ChienLog(StringFormat("[INIT JpHoliday v%s] 祝日月曜スキップ='%s' jpyOnly=%s 豪NZ='%s'(docs/303/304)","EA10 1.00",InpJpHolidayMondays,(InpJpHolidayJpyOnly?"true":"false"),InpAuNzHolidayMondays));
   ChienLog(StringFormat("[INIT Sma200 v1.17] 200 日線以上の円クロスは月曜の数量 x%.2f(1.0 = 無効・日足不足時は x1.00)",InpSma200StrongFactor));
   for(int q=0;q<g_nMon;q++){
      if(StringFind(g_monSym[q],"JPY")<0) continue;
      double l0=0.0, m0=0.0;
      if(Sma200State(g_monSym[q],l0,m0)) ChienLog(StringFormat("[INIT Sma200] %s 前日終値=%.3f SMA200=%.3f → いまは 200 日線の%s",g_monSym[q],l0,m0,(l0<m0?"下":"上")));
      else ChienLog(StringFormat("[INIT Sma200] %s 日足の読み込み待ち(月曜の判定時に取り直す)",g_monSym[q]));
   }
   EventSetTimer(30);
   ChienLogInit();   // Q111
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason){
   ChienLogDeinit();   // Q111
   EventKillTimer();
   for(int i=0;i<g_nMon;i++) if(g_atrH1[i]!=INVALID_HANDLE) IndicatorRelease(g_atrH1[i]);
   for(int i=0;i<g_nSes;i++) if(g_atrH1Ses[i]!=INVALID_HANDLE) IndicatorRelease(g_atrH1Ses[i]);
   for(int i=0;i<g_nV4;i++){ if(g_atrD1[i]!=INVALID_HANDLE) IndicatorRelease(g_atrD1[i]);
      if(g_rsiD1[i]!=INVALID_HANDLE) IndicatorRelease(g_rsiD1[i]); }
}

datetime DayStart(datetime t){ MqlDateTime s; TimeToStruct(t,s); s.hour=0;s.min=0;s.sec=0; return StructToTime(s); }
void ResetDay(datetime t){ g_curDay=DayStart(t); g_dayStartEq=AccountInfoDouble(ACCOUNT_EQUITY); g_dayBlocked=false;
   g_dayStartBal=AccountInfoDouble(ACCOUNT_BALANCE);
   if(g_gvName!=""){ GlobalVariableSet(g_gvName+"_dk",(double)(long)g_curDay);   // v1.02: 日次基準を永続化
      GlobalVariableSet(g_gvName+"_db",g_dayStartBal);
      GlobalVariableSet(g_gvName+"_de",g_dayStartEq); }
   if(g_gvName!="" && g_initBal>0) GlobalVariableSet(g_gvName,g_initBal); }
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

   // 有効期限(docs/174停止規則): 期限後は新規停止。建玉は通常管理(時間切れ決済のみ)。
   if(!g_expired && now>=InpExpiry){
      g_expired=true;
      ChienLog("[EXPIRY] 有効期限到達 → 新規停止。recentfit_screen.py を再実行し構成を更新すること(docs/174)。");
      Notify("EXPIRY 新規停止(再スクリーニング必須)"); FlushNotify();
   }

   // 静的フロア(初期残高基準)
   double floorEq=g_initBal*(1.0-InpMaxLossLimitPct/100.0);
   double guard=floorEq+g_initBal*(InpMaxLossLimitPct-InpAccountFloorDDPct)/100.0;
   if(equity<=guard && !g_halted){ g_halted=true; CloseAllMine("EQUITY_FLOOR");
      ChienLog(StringFormat("[HALT] equity %.2f <= guard %.2f",equity,guard));
      Notify(StringFormat("FLOOR %.2f 全決済・恒久停止",equity)); FlushNotify(); }
   if(g_halted){ CloseAllMine("HALTED"); return; }

   // 利益ロック(通過確定)
   double gainPct=(g_initBal>0? (equity-g_initBal)/g_initBal*100.0 : 0.0);
   if(InpProfitLockEnable && !g_passLocked && gainPct>=InpLockClosePct){
      g_passLocked=true; CloseAllMine("PROFIT_LOCK");
      ChienLog(StringFormat("[PROFIT LOCK] equity %+.2f%% >= +%.2f%% → 全決済・恒久ロック",gainPct,InpLockClosePct));
      Notify(StringFormat("PASS_LOCK %+.2f%% 全決済(通過確定)",gainPct)); FlushNotify();
   }
   if(InpProfitLockEnable && !g_passLocked){
      bool armNow=(gainPct>=InpLockArmPct);
      if(armNow && !g_ntfArm){ g_ntfArm=true;
         Notify(StringFormat("ARM %+.2f%% 新規停止(LOCK=+%.2f%%)",gainPct,InpLockClosePct)); }
      else if(!armNow) g_ntfArm=false;
   }
   Comment(StringFormat("Chien_RecentFit_2026H2 | gain %+.2f%% | mult %.1f | %s",gainPct,InpMult,
          (g_passLocked?"PASS_LOCK":
           (g_halted?"HALTED":
            (g_expired?"EXPIRED(新規停止)":
             (InpProfitLockEnable&&gainPct>=InpLockArmPct?"ARMED":
              (g_dayBlocked?"DAY_BLOCKED":
               (BalGuardActive()?"BAL_GUARD":"active"))))))));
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
   ManageSessExit();
   ManageV4Exit();
   ManageBrk(false);   // v1.30: 出口は常に管理
   ManageNightExit();  // v1.15: 夜の指数の決済(火曜 13:00 UTC)は常に管理

   bool blockNew = (InpProfitStopPct>0 && equity>=g_initBal*(1.0+InpProfitStopPct/100.0))
                   || g_dayBlocked || g_expired
                   || (InpProfitLockEnable && gainPct>=InpLockArmPct)
                   || BalGuardActive();
   if(blockNew) return;

   EntriesMon(utc);
   EntriesSess(utc);
   EntriesV4();
   EntriesHold();
   ManageBrk(true);    // v1.30: 新規はガード通過時のみ
   EntriesNight(utc);  // v1.15: 荒れた週の月曜の夜の指数
}

//===== Brk (v1.30: GER40 ドンチャン買い。研究セル docs/296: 直前 N 本の高値を確定バー終値が上抜け → 次バー始値で買い。
//        出口 = 建て後の最高終値 − trail×ATR24(建て時)を終値が割ったら次バー始値で決済、または最長保有。研究とのパリティ: 終値判定・次バー執行) =====
double BrkAtr24(string sym)   // トリガーバーの直前 24 本の高安レンジ平均 = 研究の atr24(shift 1)
{
   double h[], l[]; if(CopyHigh(sym,PERIOD_H1,2,24,h)<24 || CopyLow(sym,PERIOD_H1,2,24,l)<24) return 0.0;   // 確定バー 2..25(トリガーバーを含まない = 研究の atr24.shift(1))
   double s=0; for(int i=0;i<24;i++) s+=h[i]-l[i]; return s/24.0;
}
void BrkSave(){ if(g_gvName==""){ return; } GlobalVariableSet(g_gvName+"_brkext",g_brkExt); GlobalVariableSet(g_gvName+"_brkatr",g_brkAtr); GlobalVariableSet(g_gvName+"_brkin",(double)(long)g_brkEntry); }
void ManageBrk(bool allowEntry)
{
   if(g_brkSym=="" || !InpBrkEnable) return;
   datetime bar=iTime(g_brkSym,PERIOD_H1,0); if(bar==0 || bar==g_brkLastBar) return;   // 新しい H1 バーの始値時点で 1 回だけ
   string sym=g_brkSym; int have=CountPos(sym,g_mBrk);
   double c1=iClose(sym,PERIOD_H1,1); if(c1<=0) return;
   if(have>0){
      if(!allowEntry){                                         // 出口管理(毎バー・ガードに関係なく)
         g_brkLastBar=bar;
         if(c1>g_brkExt) g_brkExt=c1;
         int heldH=(g_brkEntry>0? (int)((bar-g_brkEntry)/3600) : 0);
         bool trailHit=(g_brkAtr>0 && c1<g_brkExt-InpBrkAtrTrail*g_brkAtr); bool timeHit=(heldH>=InpBrkMaxHours);
         if(trailHit || timeHit){
            for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue; if(!posinfo.SelectByTicket(tk)) continue;
               if(posinfo.Symbol()==sym && posinfo.Magic()==g_mBrk){ if(trade.PositionClose(tk) && InpVerboseLog) ChienLog(StringFormat("[Brk EXIT %s] %s close=%.2f ext=%.2f atr=%.2f held=%dh",(trailHit?"TRAIL":"TIME"),sym,c1,g_brkExt,g_brkAtr,heldH)); } }
            g_brkExt=0; g_brkAtr=0; g_brkEntry=0; BrkSave();
         } else BrkSave();
      }
      return;
   }
   if(!allowEntry) return;                                     // 新規はガード通過後の呼び出しでのみ
   if(HolidayBlocked(TimeGMT())) { g_brkLastBar=bar; return; }
   g_brkLastBar=bar;
   int ih=iHighest(sym,PERIOD_H1,MODE_HIGH,InpBrkN,2); if(ih<0) return;   // 確定バー 2..N+1 の最高値(バー 1 を含まない = 研究の shift(1))
   double hh=iHigh(sym,PERIOD_H1,ih); double atr=BrkAtr24(sym); if(hh<=0 || atr<=0) return;
   if(c1<=hh) return;
   double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID), pt=SymbolInfoDouble(sym,SYMBOL_POINT);
   if(ask<=0||bid<=0||pt<=0) return;
   if((ask-bid)/pt>InpBrkMaxSpreadPts){ ChienLog(StringFormat("[Brk SKIP spread] %s %.1fpt > %.1f",sym,(ask-bid)/pt,InpBrkMaxSpreadPts)); return; }
   double notional=g_initBal*InpBrkWeight*InpBrkMult; double lots=LotsForNotional(sym,notional); if(lots<InpMinLot) return;
   int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS); double sl=(InpBrkCatSLAtr>0? NormalizeDouble(ask-InpBrkCatSLAtr*atr,dg) : 0.0);
   trade.SetExpertMagicNumber(g_mBrk);
   if(trade.Buy(lots,sym,0.0,sl,0.0,"RFBrk_"+sym)){
      g_brkExt=c1; g_brkAtr=atr; g_brkEntry=bar; BrkSave();
      if(InpVerboseLog) ChienLog(StringFormat("[Brk ENTRY] LONG %s lots=%.2f notional=%.0f close=%.2f > hh=%.2f atr=%.2f SL=%.2f",sym,lots,notional,c1,hh,atr,sl));
      if(InpNotifyEntries) Notify(StringFormat("IN Brk %s %.2f",sym,lots));
   } else ChienLog(StringFormat("[Brk RETRY] %s 発注失敗ret=%d",sym,(int)trade.ResultRetcode()));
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
void ManageMonExit()
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=g_mMon) continue;
      int held=(int)(TimeCurrent()-(datetime)posinfo.Time());
      if(BojExitDue((datetime)posinfo.Time(),posinfo.Symbol())){ if(trade.PositionClose(tk)) ChienLog(StringFormat("[Mon BOJ EXIT] %s 日銀前夜 %d UTC 手仕舞い(docs/412)",posinfo.Symbol(),InpBojExitHourUtc)); continue; }
      if(VixExitDue((datetime)posinfo.Time(),posinfo.Symbol())){ if(trade.PositionClose(tk)) ChienLog(StringFormat("[Mon VIX EXIT] %s 前金曜 VIX=%.2f ≤ %.1f → 同日 %02d:%02d UTC に決済(docs/472)",posinfo.Symbol(),g_vixVal,InpVixExitThreshold,InpVixExitHourUtc,InpVixExitMinute)); continue; }   // v1.13
      if(held>=InpMonHoldHours*3600){ if(trade.PositionClose(tk)&&InpVerboseLog)
         ChienLog(StringFormat("[Mon TIME EXIT] %s",posinfo.Symbol())); }
   }
}
//--- v1.12(docs/436 Q197): 円クロスの月曜レグ。直近の確定日足(シフト 1 = 通常は金曜)の終値が 200 日単純移動平均以上なら数量 × InpSma200StrongFactor、下なら 1.0。
//    日足が 200 本取れない時は 1.0(従来どおり建てる)で、その回は記憶しない(次の判定で取り直す)。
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
   if(InpSma200StrongFactor>=1.0 || InpSma200StrongFactor<0.0) return 1.0;
   if(StringFind(sym,"JPY")<0) return 1.0;
   if(s<0 || s>=MAXLEG) return 1.0;
   datetime day=utc-(utc%86400);
   if(g_smaDay[s]==day) return g_smaF[s];
   double last=0.0, sma=0.0;
   if(!Sma200State(sym,last,sma)){ ChienLog(StringFormat("⚠[SMA200] %s 日足が 200 本取れず → 今回は x1.00(従来どおり)",sym)); return 1.0; }
   double f=(last<sma ? 1.0 : InpSma200StrongFactor);
   g_smaDay[s]=day; g_smaF[s]=f;
   ChienLog(StringFormat("[SMA200] %s 前日終値=%.3f SMA200=%.3f → 200 日線の%s・月曜の数量 x%.2f(docs/436)",sym,last,sma,(last<sma?"下":"上"),f));
   return f;
}
void EntriesMon(datetime utc)
{
   if(g_nMon==0) return;
   MqlDateTime u; TimeToStruct(utc,u);
   if(u.day_of_week!=1) return;
   VixWeekState(utc-(utc%86400),utc);   // v1.13: 月曜のうちに前金曜の VIX を取得してログに出す(失敗時は 10 分間隔で再試行)
   if(HolidayBlocked(utc)) return;
   int slot=-1; for(int h=0;h<ArraySize(g_monHours);h++) if(u.hour==g_monHours[h]){ slot=h; break; }
   if(slot<0) return;
   datetime hourBar=utc-(utc%3600); int nh=ArraySize(g_monHours);
   trade.SetExpertMagicNumber(g_mMon);
   for(int s=0;s<g_nMon;s++){
      if(g_atrH1[s]==INVALID_HANDLE) continue;
      int key=s*nh+slot;
      if(g_lastShotMon[key]==hourBar) continue;
      string sym=g_monSym[s]; double pip=PipOf(sym);
      if(JpHolidayMonday(utc,sym)){ g_lastShotMon[key]=hourBar; if(InpVerboseLog) ChienLog(StringFormat("[Mon SKIP] %s 祝日月曜(日本 docs/303 / 豪NZ docs/304)",sym)); continue; }
      if(SkewGateBlocked(utc)){ g_lastShotMon[key]=hourBar; if(InpVerboseLog) ChienLog(StringFormat("[Mon SKIP] %s SKEW 門(前金曜 SKEW 高・docs/409/410/429)",sym)); continue; }   // v1.10
      double atr=AtrAt(g_atrH1[s]); if(atr<=0) continue;
      double sd=InpCatastropheATR*atr; double sp=sd/pip;
      if(sp<InpMinStopPips){ sp=InpMinStopPips; sd=sp*pip; }
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID);
      if(ask<=0||bid<=0) continue;
      // v1.01修正: スプレッド超過・発注失敗ではショット枠を消費しない(同時間帯内で30秒毎に再試行)
      if((ask-bid)/pip>SpreadCapFor(sym)) continue;
      double notional=g_initBal*g_monW[s]*InpMult*BufShrink(utc)*Sma200Factor(s,sym,utc)/nh;   // 1ショット=重み×倍率÷ショット数。v1.11: 余裕比例の縮小
      double lots=LotsForNotional(sym,notional); if(lots<InpMinLot){ g_lastShotMon[key]=hourBar; continue; }
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      double sl=NormalizeDouble(ask-sd,dg);
      if(HasOpenMonShot(sym)){ g_lastShotMon[key]=hourBar; ChienLog(StringFormat("[Mon SKIP] %s 同時間帯の建玉あり(再起動後の二重建て防止)",sym)); continue; }
      if(trade.Buy(lots,sym,0.0,sl,0.0,StringFormat("RFMon_%s_h%d",sym,g_monHours[slot])))
         { g_lastShotMon[key]=hourBar;
           if(InpVerboseLog) ChienLog(StringFormat("[Mon ENTRY] LONG %s h%dUTC lots=%.2f notional=%.0f SL=%.3f",sym,g_monHours[slot],lots,notional,sl));
           if(InpNotifyEntries) Notify(StringFormat("IN Mon %s %.2f",sym,lots)); }
      else ChienLog(StringFormat("[Mon RETRY] %s h%d 発注失敗ret=%d(同時間帯内で再試行)",sym,g_monHours[slot],(int)trade.ResultRetcode()));
   }
}

//===== Sess (v1.10: 時間帯セル。月〜木・建てUTC時に1本・保有h後に決済。docs/233-235) =====
void ManageSessExit()
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0) continue;
      if(!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=g_mSes) continue;
      string c=posinfo.Comment(); int p=StringFind(c,"_h"); int h0=(p>=0? (int)StringToInteger(StringSubstr(c,p+2)) : -1);
      int span=4;
      for(int s=0;s<g_nSes;s++) if(g_sesSym[s]==posinfo.Symbol() && g_sesH0[s]==h0){ span=g_sesSpan[s]; break; }
      int held=(int)(TimeCurrent()-(datetime)posinfo.Time());
      if(held>=span*3600){ if(trade.PositionClose(tk)&&InpVerboseLog) ChienLog(StringFormat("[Sess TIME EXIT] %s h%d",posinfo.Symbol(),h0)); }
   }
}
void EntriesSess(datetime utc)
{
   if(g_nSes==0) return;
   MqlDateTime u; TimeToStruct(utc,u);
   if(u.day_of_week<1 || u.day_of_week>4) return;          // 月〜木(金は週末を跨ぐため除外)
   if(HolidayBlocked(utc)) return;
   { string today=StringFormat("%04d.%02d.%02d",u.year,u.mon,u.day);
     if(StringLen(InpSessSkipDates)>0 && StringFind(InpSessSkipDates,today)>=0) return; }   // v1.12: FOMC 等の指定日は建てない
   datetime hourBar=utc-(utc%3600);
   trade.SetExpertMagicNumber(g_mSes);
   for(int s=0;s<g_nSes;s++){
      if(u.hour!=g_sesH0[s]) continue;
      if(g_atrH1Ses[s]==INVALID_HANDLE) continue;
      if(g_lastSes[s]==hourBar) continue;
      string sym=g_sesSym[s]; double pip=PipOf(sym); bool sh=g_sesShort[s]; string side=(sh?"SHORT":"LONG");
      if(CountPos(sym,g_mSes)>0) continue;                 // 同一銘柄の Sess 建玉が残っていれば建てない
      double atr=AtrAt(g_atrH1Ses[s]); if(atr<=0) continue;
      double sd=InpCatastropheATR*atr; double sp=sd/pip;
      if(sp<InpSessMinStopPips){ sp=InpSessMinStopPips; sd=sp*pip; }
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID);
      if(ask<=0||bid<=0) continue;
      double spr=(ask-bid)/pip;
      if(spr>InpSessMaxSpreadPips){
         if(g_sesSkip[s]!=hourBar){ g_sesSkip[s]=hourBar;
            ChienLog(StringFormat("[Sess SKIP spread] %s h%dUTC spread=%.2fpip > cap=%.2f",sym,g_sesH0[s],spr,InpSessMaxSpreadPips)); }
         continue;                                          // 同時間帯内で 30 秒毎に再試行
      }
      double notional=g_initBal*g_sesW[s]*InpSessMult;
      double lots=LotsForNotional(sym,notional); if(lots<InpMinLot){ g_lastSes[s]=hourBar; continue; }
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      string cmt=StringFormat("RFSess_%s_h%d",sym,g_sesH0[s]);
      bool ok; double sl;
      if(sh){ sl=NormalizeDouble(bid+sd,dg); ok=trade.Sell(lots,sym,0.0,sl,0.0,cmt); }
      else  { sl=NormalizeDouble(ask-sd,dg); ok=trade.Buy (lots,sym,0.0,sl,0.0,cmt); }
      if(ok){ g_lastSes[s]=hourBar;
              if(InpVerboseLog) ChienLog(StringFormat("[Sess ENTRY] %s %s h%dUTC +%dh lots=%.2f notional=%.0f spread=%.2fpip SL=%.5f",side,sym,g_sesH0[s],g_sesSpan[s],lots,notional,spr,sl));
              if(InpNotifyEntries) Notify(StringFormat("IN Sess %s %s %.2f",side,sym,lots)); }
      else ChienLog(StringFormat("[Sess RETRY] %s h%d 発注失敗ret=%d",sym,g_sesH0[s],(int)trade.ResultRetcode()));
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
         ok=trade.Buy(lots,sym,0.0,sl,tp,"RFv4_"+sym);
         if(ok){
            if(InpVerboseLog) ChienLog(StringFormat("[v4 ENTRY] LONG %s lots=%.2f notional=%.0f",sym,lots,notional));
            if(InpNotifyEntries) Notify(StringFormat("IN v4 L %s %.2f",sym,lots)); } }
      else     { double e=SymbolInfoDouble(sym,SYMBOL_BID);
         double sl=NormalizeDouble(e+sd,dg), tp=NormalizeDouble(e-tpd,dg);
         ok=trade.Sell(lots,sym,0.0,sl,tp,"RFv4_"+sym);
         if(ok){
            if(InpVerboseLog) ChienLog(StringFormat("[v4 ENTRY] SHORT %s lots=%.2f notional=%.0f",sym,lots,notional));
            if(InpNotifyEntries) Notify(StringFormat("IN v4 S %s %.2f",sym,lots)); } }
      if(ok){ g_lastV4Bar[i]=db; g_v4Tries[i]=0; }
      else  V4Fail(i,db,StringFormat("発注失敗ret=%d",(int)trade.ResultRetcode()));
   }
}

//===== Hold (連続LONG・災害SLのみ。研究セル=単純保有とのパリティ) =====
// フラットなら建て直す(ガード当日・期限後・ロック中を除く)。
// ⚠手決済しても翌タイマーで再建てされる。恒久停止したい時は InpHoldEnable=false で再アタッチ。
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
      double notional=g_initBal*g_holdW[i]*InpHoldMult;   // EA10: Hold は InpHoldMult でサイジング(Mon の ×3.3 を掛けない)
      double lots=LotsForNotional(sym,notional);
      g_lastHoldTry[i]=now;
      if(lots<InpMinLot) continue;
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      double sl=NormalizeDouble(ask*(1.0-InpHoldCatSLPct/100.0),dg);
      if(trade.Buy(lots,sym,0.0,sl,0.0,"RFHold_"+sym)){
         if(InpVerboseLog) ChienLog(StringFormat("[Hold ENTRY] LONG %s lots=%.2f notional=%.0f SL=%.1f",sym,lots,notional,sl));
         if(InpNotifyEntries) Notify(StringFormat("IN Hold %s %.2f",sym,lots)); }
   }
}
//+------------------------------------------------------------------+
//| 残存リスク(誠実な記録・docs/175):                                 |
//|  ・本構成は直近12ヶ月窓で選び直近12ヶ月窓で校正=構造的に楽観。    |
//|    全期間サンプルでは失格24.8%(標準4.8x)/32.2%(速攻7.2x)。        |
//|  ・選抜セルはノイズで入れ替わる(docs/165で実証済み)。本トラックは |
//|    それを承知の上のEVベット=チャレンジ費用2回分が損失上限。       |
//|  ・Mon GBPJPY/AUDJPYは正攻法口座のv7/v7x(5月等)・FTMO PDのv7と    |
//|    同一日・同方向になり得る=別業者での運用を推奨(重複取引規則)。  |
//|  ・想定元本サイジング: 研究セル(価格変化率×重み)と直接パリティ。  |
//|    ガード類はリスクベースEA(v1.44)と同一。                        |
//|  ・日次ガードはティック評価だが週末ギャップ/急変時のスリップは    |
//|    防げない(docs/169クラッシュ監査参照)。                         |
//|  ・JP225 Holdは配当調整・スワップが業者差大=デモで実測すること。  |
//+------------------------------------------------------------------+
