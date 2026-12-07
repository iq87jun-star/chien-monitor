//+------------------------------------------------------------------+
//| Chien_Nakane_Domestic.mq5  v1.00(2026-12-07)                      |
//| 仲値の売り(ゴトー日 09:55:00 JST に売り → 10:05:00 JST に買い戻し)|
//| の国内の登録業者版。まずデモで「09:55 の実スプレッド・約定までの    |
//| 秒数・すべり」を測るためのもの(domestic_fx/D1_nakane_spot.md)。   |
//|                                                                  |
//| ゴトー日 = 5・10・15・20・25 日と月末。土日・日本の銀行休業日なら   |
//|   直前の営業日(theoption の研究と同じ定義)。休業日は               |
//|   InpJpBankHolidays に JST の日付で入れる(2028 年分は要追記)。     |
//| 時刻は TimeGMT()(PC の時計)+ 9 時間 = JST で判断する。VPS の時計を |
//|   NTP で合わせておくこと。5 秒の遅れで 1 回 0.5 pip 前後が消える。  |
//| 記録: MQL5/Files/chien_nakane_domestic.csv(建て・決済ごとに 1 行)。|
//| 注意: このファイルは MetaEditor でのコンパイル確認をしていない。    |
//+------------------------------------------------------------------+
#property copyright "chien-monitor"
#property version   "1.00"
#include <Trade/Trade.mqh>
#include <Trade/PositionInfo.mqh>
CTrade trade; CPositionInfo posinfo;

input group "=== 構成 ==="
input string InpPairs      = "USDJPY,EURJPY";   // 10 年検証で合格 = USDJPY・EURJPY・GBPJPY(GBPJPY は実スプレッド 1.1 pip 以内の業者のみ)
input double InpUnits      = 10000;             // 1 銘柄あたりの通貨数(1 万通貨から)
input bool   InpTradeEnable = true;             // false = 発注せず、09:55 のスプレッドだけ記録する
input double InpMaxSpreadPips = 1.5;            // 09:55 のスプレッドがこれを超えたら見送り(記録はする)
input int    InpEntryWindowSec = 20;            // 09:55:00 からこの秒数の間だけ建てる(遅れた建ては優位が消える)
input double InpDisasterSLPips = 60.0;          // 災害用の損切り(10 年の最悪の 1 回は −33〜−48 pip。0 = なし)

input group "=== 時刻(JST) ==="
input int    InpEntryHour = 9;  input int InpEntryMin = 55;
input int    InpExitHour  = 10; input int InpExitMin  = 5;
input string InpJpBankHolidays = "2026.12.31,2027.01.01,2027.01.02,2027.01.03,2027.01.11,2027.02.11,2027.02.23,2027.03.22,2027.04.29,2027.05.03,2027.05.04,2027.05.05,2027.07.19,2027.08.11,2027.09.20,2027.09.23,2027.10.11,2027.11.03,2027.11.23,2027.12.31"; // 日本の銀行休業日(JST)

input group "=== 共通 ==="
input long   InpMagic = 951402;
input int    InpSlippagePoints = 10;
input bool   InpNotify = true;
input string InpLogFile = "chien_nakane_domestic.csv";

#define MAXP 6
string g_sym[MAXP]; int g_n=0;
string g_doneDay[MAXP];          // 建て(または見送り)を済ませた JST 日付
ulong  g_crossUs=0; string g_crossDay="";   // 09:55:00 をまたいだ瞬間の GetMicrosecondCount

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
string Ymd(datetime t){ MqlDateTime u; TimeToStruct(t,u); return StringFormat("%04d.%02d.%02d",u.year,u.mon,u.day); }
bool IsBusinessDay(datetime jstDay)
{
   MqlDateTime u; TimeToStruct(jstDay,u);
   if(u.day_of_week==0 || u.day_of_week==6) return false;
   return (StringFind(InpJpBankHolidays,Ymd(jstDay))<0);
}
bool IsNominalGotobi(datetime jstDay)
{
   MqlDateTime u; TimeToStruct(jstDay,u);
   if(u.day%5==0 && u.day<=25) return true;
   MqlDateTime n; TimeToStruct(jstDay+86400,n);
   return (n.mon!=u.mon);   // 月末
}
// 営業日 d がゴトー日か: d から次の営業日の前日までに、名目のゴトー日が 1 つでもあれば真
bool IsGotobi(datetime jstDay)
{
   if(!IsBusinessDay(jstDay)) return false;
   datetime x=jstDay;
   for(int k=0;k<10;k++){
      if(IsNominalGotobi(x)) return true;
      x+=86400; if(IsBusinessDay(x)) break;
   }
   return false;
}
double PipOf(string s){ return (StringFind(s,"JPY")>=0)? 0.01 : 0.0001; }
double LotsFor(string sym)
{
   double cs=SymbolInfoDouble(sym,SYMBOL_TRADE_CONTRACT_SIZE); if(cs<=0) return 0.0;
   double lots=InpUnits/cs, step=SymbolInfoDouble(sym,SYMBOL_VOLUME_STEP), vmin=SymbolInfoDouble(sym,SYMBOL_VOLUME_MIN);
   if(step>0) lots=MathFloor(lots/step+1e-9)*step;
   return (lots<vmin? 0.0 : lots);
}
void Log(string kind,string sym,double lots,double req,double fill,double spreadPip,double msAfter,double rtMs,string note)
{
   int h=FileOpen(InpLogFile,FILE_READ|FILE_WRITE|FILE_CSV|FILE_ANSI|FILE_SHARE_READ,',');
   if(h==INVALID_HANDLE) return;
   if(FileSize(h)==0) FileWrite(h,"jst","kind","symbol","lots","requested","filled","slip_pip","spread_pip","ms_after_target","roundtrip_ms","note");
   FileSeek(h,0,SEEK_END);
   double pip=PipOf(sym); double slip=(req>0&&fill>0)? (fill-req)/pip : 0.0;
   FileWrite(h,TimeToString(TimeGMT()+9*3600,TIME_DATE|TIME_SECONDS),kind,sym,DoubleToString(lots,2),DoubleToString(req,5),DoubleToString(fill,5),
             DoubleToString(slip,2),DoubleToString(spreadPip,2),DoubleToString(msAfter,0),DoubleToString(rtMs,0),note);
   FileClose(h);
}
void Notify(string s){ Print(s); if(InpNotify && !MQLInfoInteger(MQL_TESTER)) SendNotification("[仲値] "+s); }

int OnInit()
{
   string p[]; int k=StringSplit(InpPairs,',',p); g_n=0;
   for(int i=0;i<k && g_n<MAXP;i++){ string s=p[i]; StringTrimLeft(s); StringTrimRight(s); if(s=="") continue;
      string r=ResolveSymbol(s); if(r==""){ Print("⚠ 銘柄 '",s,"' が見つからない"); continue; }
      g_sym[g_n]=r; g_doneDay[g_n]=""; g_n++; }
   if(g_n==0) return INIT_FAILED;
   trade.SetExpertMagicNumber(InpMagic); trade.SetDeviationInPoints(InpSlippagePoints);
   datetime jst=TimeGMT()+9*3600; datetime d0=jst-(jst%86400);
   string nx=""; for(int i=0;i<40;i++){ datetime d=d0+i*86400; if(IsGotobi(d)){ nx=Ymd(d); break; } }
   PrintFormat("[INIT 仲値 国内版 v1.00] 銘柄 %d 本・各 %.0f 通貨・発注=%s・スプレッド上限 %.1f pip・次のゴトー日 %s(JST)",g_n,InpUnits,(InpTradeEnable?"する":"しない(記録のみ)"),InpMaxSpreadPips,nx);
   EventSetMillisecondTimer(100);
   return INIT_SUCCEEDED;
}
void OnDeinit(const int r){ EventKillTimer(); }

void OnTimer()
{
   datetime jst=TimeGMT()+9*3600; datetime day=jst-(jst%86400); string ds=Ymd(day);
   int sec=(int)(jst-day);
   int tIn=InpEntryHour*3600+InpEntryMin*60, tOut=InpExitHour*3600+InpExitMin*60;
   if(sec>=tOut) ManageExit(day+tOut);
   if(sec<tIn || sec>=tIn+InpEntryWindowSec) return;
   if(!IsGotobi(day)) return;
   if(g_crossDay!=ds){ g_crossDay=ds; g_crossUs=GetMicrosecondCount(); }
   double msAfter=(GetMicrosecondCount()-g_crossUs)/1000.0 + (sec-tIn)*0.0;   // 09:55:00 をまたいでからの経過(タイマーの粒度 100ms)
   for(int i=0;i<g_n;i++){
      if(g_doneDay[i]==ds) continue;
      string sym=g_sym[i]; double bid=SymbolInfoDouble(sym,SYMBOL_BID), ask=SymbolInfoDouble(sym,SYMBOL_ASK);
      if(bid<=0||ask<=0) continue;
      double sp=(ask-bid)/PipOf(sym);
      if(!InpTradeEnable){ g_doneDay[i]=ds; Log("RECORD",sym,0,bid,0,sp,msAfter,0,"記録のみ"); continue; }
      if(sp>InpMaxSpreadPips){ if(sec>=tIn+InpEntryWindowSec-1){ g_doneDay[i]=ds; Log("SKIP",sym,0,bid,0,sp,msAfter,0,"スプレッド超過"); Notify(StringFormat("見送り %s スプレッド %.1f pip",sym,sp)); } continue; }
      double lots=LotsFor(sym); if(lots<=0){ g_doneDay[i]=ds; Print("⚠ 数量が最小単位未満: ",sym); continue; }
      int dg=(int)SymbolInfoInteger(sym,SYMBOL_DIGITS);
      double sl=(InpDisasterSLPips>0? NormalizeDouble(ask+InpDisasterSLPips*PipOf(sym),dg) : 0.0);
      ulong t0=GetMicrosecondCount();
      bool ok=trade.Sell(lots,sym,0.0,sl,0.0,"Nakane_"+ds);
      double rt=(GetMicrosecondCount()-t0)/1000.0;
      if(ok){ g_doneDay[i]=ds; double fill=trade.ResultPrice();
         Log("ENTRY",sym,lots,bid,fill,sp,msAfter,rt,StringFormat("ret=%d",(int)trade.ResultRetcode()));
         Notify(StringFormat("売り %s %.2f @%.3f(スプレッド %.1f・+%.0f ms)",sym,lots,fill,sp,msAfter+rt)); }
      else { Log("FAIL",sym,lots,bid,0,sp,msAfter,rt,StringFormat("ret=%d",(int)trade.ResultRetcode())); }
   }
}
void ManageExit(datetime exitJst)
{
   for(int i=PositionsTotal()-1;i>=0;i--){ ulong tk=PositionGetTicket(i); if(tk==0||!posinfo.SelectByTicket(tk)) continue;
      if(posinfo.Magic()!=InpMagic) continue;
      string sym=posinfo.Symbol(); double lots=posinfo.Volume(), open=posinfo.PriceOpen();
      double ask=SymbolInfoDouble(sym,SYMBOL_ASK), bid=SymbolInfoDouble(sym,SYMBOL_BID); double sp=(ask-bid)/PipOf(sym);
      double msAfter=(double)(TimeGMT()+9*3600-exitJst)*1000.0;
      ulong t0=GetMicrosecondCount();
      if(trade.PositionClose(tk)){ double fill=trade.ResultPrice(); double pips=(open-fill)/PipOf(sym);
         Log("EXIT",sym,lots,ask,fill,sp,msAfter,(GetMicrosecondCount()-t0)/1000.0,StringFormat("pips=%+.1f",pips));
         Notify(StringFormat("買い戻し %s @%.3f(%+.1f pip)",sym,fill,pips)); }
   }
}
//+------------------------------------------------------------------+
