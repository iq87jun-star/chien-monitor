//+------------------------------------------------------------------+
//| Chien_Mon4_Domestic.mq5  v1.00(2026-12-07)                        |
//| 月曜の円クロス 4 本(Mon4)の国内の登録業者・自己資金口座版。       |
//|                                                                  |
//| 元: プロップ版 EA(prop branch mql5/【FN100k_口座14166201】Mon4_    |
//|     6.0倍+Roll5_4.5倍+NightIdx1.5_v1.42.mq5)の Mon レグ。          |
//| 根拠: prop branch docs/438(Q199)= 自己資金なら 200 日線で減らす形 |
//|     (C1)・建玉 = 有効証拠金 × L(L 8〜10)・日次ガードなし。         |
//|                                                                  |
//| プロップ版から外したもの: 失格ライン・全停止・日次停止・残高ガード・ |
//|   利益ロック・損失枠の縮小・有効期限・ロール・夜の指数・v4・Hold・  |
//|   SKEW / VIX の取得(WebRequest 不要)。                            |
//| 変えたもの: 数量 = 月曜の最初の判定時の有効証拠金 × L × 重み ÷ 4。 |
//|   国内のレバレッジ上限(個人 25 倍)に合わせ、必要証拠金が有効証拠金 |
//|   × InpMaxMarginUsePct を超える分は数量を削る。                    |
//| 同じもの: 月曜 4・6・8・10 UTC(13・15・17・19 時 JST)に 1/4 ずつ  |
//|   買い、24 時間後に決済。損切り = 3.0 × ATR(H1, 24)(最小 10 pip)。 |
//|   200 日線以上の通貨は × 0.5。日本の祝日の月曜・豪 NZ の祝日の月曜・ |
//|   12/20〜1/3 は建てない。                                           |
//| 記録: MQL5/Files/chien_mon4_domestic.csv に建て・決済ごとに 1 行   |
//|   (スプレッド・要求価格と約定価格・往復の時間 ms)。               |
//| 注意: このファイルは MetaEditor でのコンパイル確認をしていない。    |
//|   最初はデモ口座で動かすこと。                                     |
//+------------------------------------------------------------------+
#property copyright "chien-monitor"
#property version   "1.00"
#include <Trade/Trade.mqh>
#include <Trade/PositionInfo.mqh>
CTrade trade; CPositionInfo posinfo;

input group "=== 構成 ==="
input string InpMonLegs   = "GBPJPY:0.260,EURJPY:0.266,AUDJPY:0.215,USDJPY:0.258"; // 銘柄:重み(合計 1.0・プロップ版と同じ比率)
input double InpLeverage  = 8.0;    // L = 月曜の建玉合計 ÷ 有効証拠金(docs/438 の推奨 8〜10。20 以上は強制ロスカットの恐れ)
input double InpSma200StrongFactor = 0.5;  // 前日終値が 200 日線以上の通貨は数量 × この値(1.0 = 無効)
input double InpMaxMarginUsePct = 60.0;    // 必要証拠金の合計を有効証拠金のこの % までに抑える(超える分は数量を削る)

input group "=== 月曜の売買 ==="
input string InpMonHoursUTC   = "4,6,8,10";  // 建てる時刻(UTC)。JST では 13・15・17・19 時
input int    InpMonHoldHours  = 24;
input int    InpAtrPeriodH1   = 24;
input double InpCatastropheATR= 3.0;    // 損切り = この値 × ATR(H1)
input double InpMinStopPips   = 10.0;
input string InpMonSpreadCaps = "GBPJPY:2.5,EURJPY:1.5,AUDJPY:1.5,USDJPY:1.0"; // 建てる時のスプレッド上限(pip)。超えたら同じ時間内で 30 秒ごとに再試行
input double InpMaxSpreadPips = 2.0;    // 上の表に無い銘柄の上限

input group "=== 休む日 ==="
input bool   InpHolidayFilterEnable = true;  // 12/20〜1/3 は建てない
input string InpJpHolidayMondays = "2027.01.11,2027.02.22,2027.03.22,2027.05.03,2027.07.19,2027.09.20,2027.10.11,2027.11.22"; // 日本の祝日の月曜 + 翌火曜が祝日の月曜(UTC 日付)。2028 年分は要追記
input string InpAuNzHolidayMondays = "2026.12.28,2027.01.04,2027.02.08,2027.03.29,2027.04.26,2027.06.07,2027.06.14,2027.10.04,2027.10.25,2027.12.27"; // 豪(NSW)・NZ の祝日の月曜。AUD を含む銘柄だけ休む

input group "=== 共通 ==="
input double InpMinLot = 0.01;
input double InpMaxLot = 50.0;
input long   InpMagic  = 951401;
input int    InpSlippagePoints = 30;
input bool   InpNotify = true;      // 建て・決済をスマホに通知(MT5 の通知設定が必要)
input string InpLogFile = "chien_mon4_domestic.csv";

#define MAXLEG 8
string   g_sym[MAXLEG]; double g_w[MAXLEG]; int g_n=0;
int      g_hours[]; int g_atr[MAXLEG];
datetime g_lastShot[MAXLEG*8];
datetime g_eqDay=0; double g_eqBase=0.0;          // 月曜の数量の基準(その日の最初の判定時の有効証拠金)
datetime g_smaDay[MAXLEG]; double g_smaF[MAXLEG];

//------------------------------------------------------------------
string ResolveSymbol(string want)
{
   if(SymbolSelect(want,true)) return want;
   string U=want; StringToUpper(U); string best="";
   for(int i=0;i<SymbolsTotal(false);i++){
      string nm=SymbolName(i,false); string UN=nm; StringToUpper(UN);
      int pos=StringFind(UN,U); if(pos<0) continue;
      if(pos>0){ ushort c=StringGetCharacter(UN,pos-1); if(!(c=='.'||c=='_'||c=='-'||c=='#'||c=='@')) continue; }
      if(best=="" || StringLen(nm)<StringLen(best)) best=nm;
   }
   if(best!="" && SymbolSelect(best,true)) return best;
   return "";
}
int ParseLegs(string csv)
{
   string parts[]; int n=StringSplit(csv,',',parts); int k=0;
   for(int i=0;i<n && k<MAXLEG;i++){
      string kv[]; if(StringSplit(parts[i],':',kv)!=2) continue;
      string s=kv[0]; StringTrimLeft(s); StringTrimRight(s); double w=StringToDouble(kv[1]);
      if(StringLen(s)==0 || w<=0) continue;
      string r=ResolveSymbol(s);
      if(r==""){ Print("⚠ 銘柄 '",s,"' が見つからない → この銘柄は使わない"); continue; }
      g_sym[k]=r; g_w[k]=w; k++;
   }
   return k;
}
int SplitHours(string csv,int &arr[])
{
   string p[]; int k=StringSplit(csv,',',p); int m=0; ArrayResize(arr,k);
   for(int i=0;i<k;i++){ string s=p[i]; StringTrimLeft(s); StringTrimRight(s); if(StringLen(s)==0) continue;
      int h=(int)StringToInteger(s); if(h>=0&&h<=23) arr[m++]=h; }
   ArrayResize(arr,m); return m;
}
double PipOf(string s){ return (StringFind(s,"JPY")>=0)? 0.01 : 0.0001; }
double SpreadCapFor(string sym)
{
   string S=sym; StringToUpper(S); string parts[]; int n=StringSplit(InpMonSpreadCaps,',',parts);
   for(int i=0;i<n;i++){ string kv[]; if(StringSplit(parts[i],':',kv)!=2) continue;
      string k=kv[0]; StringTrimLeft(k); StringTrimRight(k); StringToUpper(k);
      if(StringLen(k)>0 && StringFind(S,k)>=0) return StringToDouble(kv[1]); }
   return InpMaxSpreadPips;
}
string Ymd(datetime t){ MqlDateTime u; TimeToStruct(t,u); return StringFormat("%04d.%02d.%02d",u.year,u.mon,u.day); }
bool HolidayBlocked(datetime utc)
{
   if(!InpHolidayFilterEnable) return false;
   MqlDateTime t; TimeToStruct(utc,t); return ((t.mon==12 && t.day>=20) || (t.mon==1 && t.day<=3));
}
bool HolidayMonday(datetime utc,string sym)
{
   string d=Ymd(utc);
   if((StringFind(sym,"AUD")>=0||StringFind(sym,"NZD")>=0) && StringFind(InpAuNzHolidayMondays,d)>=0) return true;
   if(StringFind(sym,"JPY")>=0 && StringFind(InpJpHolidayMondays,d)>=0) return true;
   return false;
}
double AtrAt(int h){ double a[1]; if(h==INVALID_HANDLE||CopyBuffer(h,0,1,1,a)<1) return 0.0; return a[0]; }

// 1 単位(通貨 1 単位)の値動き 1.0 あたりの口座通貨の損益 × 価格 = 1 ロットの想定元本(口座通貨)
double NotionalPerLot(string sym)
{
   double p=SymbolInfoDouble(sym,SYMBOL_ASK); if(p<=0) return 0.0;
   double d=p*0.001, prof=0.0;
   if(!OrderCalcProfit(ORDER_TYPE_BUY,sym,1.0,p,p+d,prof) || prof<=0) return 0.0;
   return prof/d*p;
}
double NormalizeLots(string sym,double lots)
{
   double step=SymbolInfoDouble(sym,SYMBOL_VOLUME_STEP), vmin=SymbolInfoDouble(sym,SYMBOL_VOLUME_MIN), vmax=SymbolInfoDouble(sym,SYMBOL_VOLUME_MAX);
   if(step>0) lots=MathFloor(lots/step+1e-9)*step;
   lots=MathMin(lots,MathMin(InpMaxLot,vmax));
   if(lots<MathMax(InpMinLot,vmin)) return 0.0;
   return lots;
}
bool Sma200State(string sym,double &last,double &sma)
{
   double c[]; ArraySetAsSeries(c,true);
   if(CopyClose(sym,PERIOD_D1,1,200,c)<200) return false;
   double s=0; for(int i=0;i<200;i++) s+=c[i]; sma=s/200.0; last=c[0];
   return (sma>0 && last>0);
}
double Sma200Factor(int k,string sym,datetime utc)
{
   if(InpSma200StrongFactor>=1.0 || InpSma200StrongFactor<0.0) return 1.0;
   datetime day=utc-(utc%86400);
   if(g_smaDay[k]==day) return g_smaF[k];
   double last=0,sma=0;
   if(!Sma200State(sym,last,sma)){ Print("⚠[SMA200] ",sym," 日足が 200 本取れず → 今回は x1.00"); return 1.0; }
   double f=(last<sma? 1.0 : InpSma200StrongFactor); g_smaDay[k]=day; g_smaF[k]=f;
   PrintFormat("[SMA200] %s 前日終値 %.3f / 200 日線 %.3f → %s・数量 x%.2f",sym,last,sma,(last<sma?"下":"上"),f);
   return f;
}
double EquityBase(datetime utc)
{
   datetime day=utc-(utc%86400);
   if(g_eqDay!=day){ g_eqDay=day; g_eqBase=AccountInfoDouble(ACCOUNT_EQUITY);
      PrintFormat("[BASE] %s 有効証拠金 %.0f → 月曜の建玉合計の目安 %.0f(L %.1f)",Ymd(day),g_eqBase,g_eqBase*InpLeverage,InpLeverage); }
   return g_eqBase;
}
bool HasRecentShot(string sym)
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0||!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=InpMagic||posinfo.Symbol()!=sym) continue;
      if((TimeCurrent()-(datetime)posinfo.Time())<50*60) return true; }
   return false;
}
void Log(string kind,string sym,double lots,double req,double fill,double spreadPip,double ms,string note)
{
   int h=FileOpen(InpLogFile,FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(h==INVALID_HANDLE) return;
   if(FileSize(h)==0) FileWrite(h,"utc","kind","symbol","lots","requested","filled","slip_pip","spread_pip","roundtrip_ms","equity","note");
   FileSeek(h,0,SEEK_END);
   double pip=PipOf(sym); double slip=(req>0&&fill>0)? (fill-req)/pip : 0.0;
   FileWrite(h,TimeToString(TimeGMT(),TIME_DATE|TIME_SECONDS),kind,sym,DoubleToString(lots,2),DoubleToString(req,5),DoubleToString(fill,5),
             DoubleToString(slip,2),DoubleToString(spreadPip,2),DoubleToString(ms,0),DoubleToString(AccountInfoDouble(ACCOUNT_EQUITY),0),note);
   FileClose(h);
}
void Notify(string s){ Print(s); if(InpNotify && !MQLInfoInteger(MQL_TESTER)) SendNotification("[Mon4] "+s); }

//------------------------------------------------------------------
int OnInit()
{
   g_n=ParseLegs(InpMonLegs);
   int nh=SplitHours(InpMonHoursUTC,g_hours);
   if(nh>8){ ArrayResize(g_hours,8); nh=8; }
   if(g_n==0 || nh==0){ Print("銘柄か時刻が読めない → 停止"); return INIT_FAILED; }
   if(InpLeverage<=0 || InpLeverage>25){ Print("InpLeverage は 0 より大きく 25 以下にする"); return INIT_FAILED; }
   for(int i=0;i<g_n;i++){ g_atr[i]=iATR(g_sym[i],PERIOD_H1,InpAtrPeriodH1); g_smaDay[i]=0; g_smaF[i]=1.0; }
   ArrayInitialize(g_lastShot,0);
   trade.SetExpertMagicNumber(InpMagic); trade.SetDeviationInPoints(InpSlippagePoints);
   double ws=0; for(int i=0;i<g_n;i++) ws+=g_w[i];
   PrintFormat("[INIT Mon4 国内版 v1.00] 銘柄 %d 本(重み合計 %.3f)L %.1f・200 日線以上 x%.2f・証拠金の使用上限 %.0f%%・時刻 %s UTC・保有 %d 時間・損切り %.1f×ATR",
               g_n,ws,InpLeverage,InpSma200StrongFactor,InpMaxMarginUsePct,InpMonHoursUTC,InpMonHoldHours,InpCatastropheATR);
   if(ws<0.95 || ws>1.05) Print("⚠ 重みの合計が 1.0 から離れている(銘柄が見つからなかった可能性)");
   EventSetTimer(30);
   return INIT_SUCCEEDED;
}
void OnDeinit(const int reason)
{
   EventKillTimer();
   for(int i=0;i<g_n;i++) if(g_atr[i]!=INVALID_HANDLE) IndicatorRelease(g_atr[i]);
}
void OnTimer()
{
   if(!TerminalInfoInteger(TERMINAL_CONNECTED) || AccountInfoDouble(ACCOUNT_EQUITY)<=0) return;
   ManageExit();
   Entries(TimeGMT());
}
void ManageExit()
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0||!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=InpMagic) continue;
      int held=(int)(TimeCurrent()-(datetime)posinfo.Time());
      if(held<InpMonHoldHours*3600) continue;
      string sym=posinfo.Symbol(); double lots=posinfo.Volume(); double req=SymbolInfoDouble(sym,SYMBOL_BID);
      double sp=(SymbolInfoDouble(sym,SYMBOL_ASK)-req)/PipOf(sym); ulong t0=GetMicrosecondCount();
      if(trade.PositionClose(tk)){
         double fill=trade.ResultPrice(); Log("EXIT",sym,lots,req,fill,sp,(GetMicrosecondCount()-t0)/1000.0,"24h");
         Notify(StringFormat("OUT %s %.2f @%.3f",sym,lots,fill)); }
   }
}
void Entries(datetime utc)
{
   MqlDateTime u; TimeToStruct(utc,u);
   if(u.day_of_week!=1 || HolidayBlocked(utc)) return;
   int slot=-1; for(int h=0;h<ArraySize(g_hours);h++) if(u.hour==g_hours[h]){ slot=h; break; }
   if(slot<0) return;
   datetime hourBar=utc-(utc%3600); int nh=ArraySize(g_hours);
   double base=EquityBase(utc);
   for(int s=0;s<g_n;s++){
      int key=s*nh+slot; if(g_lastShot[key]==hourBar) continue;
      string sym=g_sym[s]; double pip=PipOf(sym);
      if(HolidayMonday(utc,sym)){ g_lastShot[key]=hourBar; PrintFormat("[SKIP] %s 祝日の月曜",sym); continue; }
      double atr=AtrAt(g_atr[s]); if(atr<=0) continue;
      double sd=InpCatastropheATR*atr; if(sd/pip<InpMinStopPips) sd=InpMinStopPips*pip;
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID); if(ask<=0||bid<=0) continue;
      double sp=(ask-bid)/pip;
      if(sp>SpreadCapFor(sym)) continue;   // 同じ時間内で 30 秒ごとに再試行
      double npl=NotionalPerLot(sym); if(npl<=0) continue;
      double notional=base*InpLeverage*g_w[s]*Sma200Factor(s,sym,utc)/nh;
      double lots=NormalizeLots(sym,notional/npl);
      // 証拠金の上限: 既存の建玉 + 今回の分が有効証拠金 × 上限% を超えるなら削る
      double mNeed=0.0;
      if(lots>0 && OrderCalcMargin(ORDER_TYPE_BUY,sym,lots,ask,mNeed) && mNeed>0){
         double room=AccountInfoDouble(ACCOUNT_EQUITY)*InpMaxMarginUsePct/100.0-AccountInfoDouble(ACCOUNT_MARGIN);
         if(mNeed>room){ double l2=NormalizeLots(sym,lots*MathMax(room,0.0)/mNeed);
            PrintFormat("⚠[MARGIN] %s 必要証拠金 %.0f > 余地 %.0f → %.2f → %.2f lot",sym,mNeed,room,lots,l2); lots=l2; }
      }
      if(lots<=0){ g_lastShot[key]=hourBar; PrintFormat("[SKIP] %s 数量が最小単位未満",sym); continue; }
      if(HasRecentShot(sym)){ g_lastShot[key]=hourBar; PrintFormat("[SKIP] %s 同じ時間帯の建玉あり(再起動後の二重建て防止)",sym); continue; }
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS); double sl=NormalizeDouble(ask-sd,dg);
      ulong t0=GetMicrosecondCount();
      if(trade.Buy(lots,sym,0.0,sl,0.0,StringFormat("Mon4D_%s_h%d",sym,g_hours[slot]))){
         g_lastShot[key]=hourBar; double fill=trade.ResultPrice();
         Log("ENTRY",sym,lots,ask,fill,sp,(GetMicrosecondCount()-t0)/1000.0,StringFormat("h%d notional=%.0f sl=%.3f",g_hours[slot],notional,sl));
         Notify(StringFormat("IN %s %.2f @%.3f SL %.3f",sym,lots,fill,sl));
      } else PrintFormat("[RETRY] %s 発注失敗 ret=%d(同じ時間内で再試行)",sym,(int)trade.ResultRetcode());
   }
}
//+------------------------------------------------------------------+
