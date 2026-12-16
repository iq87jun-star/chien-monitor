//+------------------------------------------------------------------+
//| 【FTMO100k_1Step_口座531466484】決済専用_金の買い v1.00              |
//| 2026-12-16 ユーザー「切替」(docs/241 §1ck): EA9 v1.10 を外した後に   |
//| 残った金の買い(Hold XAUUSD・Magic 944703)を 1 回だけ決済する。     |
//| 新しい建ては一切しない。対象 = 銘柄と Magic が一致する建玉だけ。     |
//+------------------------------------------------------------------+
#property copyright "chien-monitor research"
#property version   "1.00"
#property strict
#property description "[CLOSE ONLY] 1-Step: close the leftover Hold XAUUSD position (Magic 944703) once. Never opens trades."

#include <Trade/Trade.mqh>

input string InpSymbol = "XAUUSD";   // 決済する銘柄
input long   InpMagic  = 944703;     // EA9 の Hold の Magic(InpMagicBase 944700 + 3)
input int    InpDeviationPoints = 500; // 許容すべり(ポイント)

CTrade   trade;
bool     g_done = false;
datetime g_lastWarn = 0;

void Log(string s){ Print("[HOLD CLOSE] ", s); }   // 記録プログラムが拾う印([HOLD CLOSE)

void TryClose()
{
   if(g_done) return;
   int left = 0;
   for(int i = PositionsTotal() - 1; i >= 0; i--)
   {
      ulong t = PositionGetTicket(i);
      if(t == 0) continue;
      if(PositionGetString(POSITION_SYMBOL) != InpSymbol) continue;
      if(PositionGetInteger(POSITION_MAGIC) != InpMagic) continue;
      left++;
      if(!TerminalInfoInteger(TERMINAL_TRADE_ALLOWED) || !MQLInfoInteger(MQL_TRADE_ALLOWED))
      {
         if(TimeCurrent() - g_lastWarn > 600){ Log("アルゴリズム取引が無効のため決済できない(待機)"); g_lastWarn = TimeCurrent(); }
         continue;
      }
      double vol = PositionGetDouble(POSITION_VOLUME);
      double pr  = PositionGetDouble(POSITION_PROFIT) + PositionGetDouble(POSITION_SWAP);
      long   typ = PositionGetInteger(POSITION_TYPE);
      if(trade.PositionClose(t))
         Log(StringFormat("決済 ticket=%I64u %s %s lots=%.2f 含み損益(スワップ込み)=%.2f retcode=%u price=%.2f",
             t, InpSymbol, (typ == POSITION_TYPE_BUY ? "BUY" : "SELL"), vol, pr, trade.ResultRetcode(), trade.ResultPrice()));
      else if(TimeCurrent() - g_lastWarn > 300)
      {
         Log(StringFormat("決済失敗 ticket=%I64u retcode=%u %s(再試行する)", t, trade.ResultRetcode(), trade.ResultRetcodeDescription()));
         g_lastWarn = TimeCurrent();
      }
   }
   if(left == 0)
   {
      g_done = true;
      EventKillTimer();
      Log(StringFormat("対象(%s・Magic %I64d)の建玉なし・完了。新しい建ては行わない", InpSymbol, InpMagic));
   }
}

int OnInit()
{
   trade.SetExpertMagicNumber(InpMagic);
   trade.SetDeviationInPoints(InpDeviationPoints);
   Print(StringFormat("[INIT CloseOnly v1.00] 口座=%I64d 対象=%s Magic=%I64d(決済のみ)", (long)AccountInfoInteger(ACCOUNT_LOGIN), InpSymbol, InpMagic));
   if(AccountInfoInteger(ACCOUNT_LOGIN) != 531466484)
   {
      Log("口座番号が違うため何もしない");
      g_done = true;
      return(INIT_SUCCEEDED);
   }
   EventSetTimer(15);
   TryClose();
   return(INIT_SUCCEEDED);
}

void OnDeinit(const int reason){ EventKillTimer(); }
void OnTimer(){ TryClose(); }
void OnTick(){ TryClose(); }
