#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""theoption 本番メニューの自動発注 v1.5(既定はお試し口座。実口座は to_config.json の二重オプトインが要る)。
メニュー: theoption_validation/README.md 追補31裁定(事前登録4脚 + AUDJPY 02:00 プール脚、DD予算40万円換算、月期待 +61,160円)。
      上位10セル(v1.3)はウォークフォワードで選抜バイアス≈61%と判明したため実口座メニューから外し、紙上追跡に戻した。
      v1.5(追補34裁定): 仲値脚 = ゴトー日(5・10・15・20・25・月末、土日・銀行休業日は前倒し)の 09:55:00 JST に USDJPY/EURJPY/GBPJPY の
      FE|15M LOW(判定 10:10)を各 7,000 円。建て遅延に敏感(1 分遅れで −3pp)なので、09:54:35 から契約を先読みし 09:55:01 に 1.2 秒間隔で発注する。
      v1.8(追補46): 仲値脚に CHFJPY・CADJPY(各 7,000 円)を追加して 5 本(1 日 35,000 円、25 日 52,500 円)。追加 2 本は demo_legs 既定でお試しから。
      v1.9(追補48): 15M 枠は開場 +17 秒まで配信されないため、09:55 枠ではなく 09:50 開場の枠(判定 10:05)を 09:55:01 に買う。建て時刻の精度が勝率の源泉なので判定を 5 分早める。
動作(タスク chien_theoption_live_*: 月 06:58/09:58/12:58/13:58/15:58/17:58/20:58、火 00:58/23:58、水 01:58、毎日 22:58 に起動 → 直後の定刻の脚だけ実行して終了。
      日付をまたぐ定刻(火 23:58 起動 → 水 00:00 建て)は翌日の脚として扱う):
  0. 起動タスクに 毎日 09:54(live_0955)を追加。ゴトー日でなければ「脚は無い」で終了。
  1. ガード: 口座種別に合うキー(お試し= JWT iss が TheOptionDemo)。health → 残高 ≥ 今回のベット合計。
  2. 定刻(HH:MM:10 JST)に contracts ストリームを 20 秒集め、「銘柄 | FE | * | HIGHLOW | HIGH/LOW」で判定時刻が一致する契約を選ぶ
     (期間ラベルは問わない。無ければ「契約なし」で見送り=判定時刻が未確認の脚を安全に扱う)。
  3. 倍率規則(追補17): 1H・15M は 1.85 未満・22H/23H は 1.90 未満なら見送り、2.0 以上ならベット 1.5 倍(上限 20 万円)。
  4. 成行で購入(/trading/buy)。1 秒に 1 回。_diag/live_state.json で同じ日・同じ脚の二重発注を防ぐ。
  5. 記録: out/live_<口座>_<日付>.jsonl、out/live_entries_<口座>.csv(date,strategy_id,pair,direction,payout_actual,stake,trade_id,strike,note)。
     --settle で /history/trades を引いて out/live_trades_<口座>.csv に結果(income 等)を追記(週次突合用)。
      v1.23(追補119): 実口座で買えた脚と同じ商品を、実口座の発注がすべて終わった後にお試し口座でも 1,000 円だけ買う(判定・建てレートの突き合わせ用)。to_config.json の "shadow_demo": false で止められる。
      v1.24(追補127): 50 万円版に戻す(STAKE_SCALE 1.67、1 日上限 300,000)。ユーザー決定「資金余力的に。来週の月曜日から」。
      v1.25(追補141): 仲値の発注を定刻の 4 秒前から始める(FAST_BUY_DELAY −4.0、先読み −35 秒)。間隔 1.2 秒は変えない。
      v1.26(追補150): USDJPY 02:00 HIGH を追加(火〜金、基準額 5,000。直前 4 時間に USDJPY が下げた日だけ。他の日・取得失敗は見送り)。
      v1.27(追補155): 仲値の強弱を 3 段に(直前の上げ + 前の米国の取引日の S&P500 の上げ = ×1.5 / 1 つ ×1.0 / 無し 見送り)。S&P が取れない日は従来の 2 段。
      v1.28(追補157): 100 万円版のまま(STAKE_SCALE 3.51、1 日上限 600,000)。v1.24 の 50 万円版への変更は取り消し。
      v1.29(追補165): USDJPY 00:00 HIGH と USDJPY 05:00 HIGH を追加(火〜金、各 基準額 5,000、直前 4 時間に下げた日だけ)。05:00 用に 04:58 のタスク(to_probe が自動登録)。
      v1.30(追補170): 50 万円版に戻す(STAKE_SCALE 1.67、1 日上限 300,000)+ USDJPY 00:00・02:00・05:00 の基準額を 2 倍(10,000)。
      v1.31(追補178・179): USDJPY 00:00・02:00・05:00 に強弱。下げの主因が円高なら ×1.25、ドル安なら ×0.75(EURJPY・GBPJPY・AUDUSD の時間足で判定。取れない日は ×1.0)。
      v1.32(追補147・185): 月末の脚に USDCHF を追加(基準額 15,000)。S&P500 が月間プラスなら LOW、マイナスなら HIGH(他の 3 本と違い、株安の月も建てる)。取得失敗は見送り。
      v1.33(追補186・188): 配分の見直し。月曜 3 本 ×0.75、仲値 5 本 ×1.25、全体の倍率 1.67 → 2.02、1 日上限 400,000。10 年の最大DD は v1.32 と同じ約 51.5 万円。
      v1.34(追補193・195): EURAUD 08:00 LOW を追加(火〜木、基準額 10,000。04:00 → 08:00 に EURAUD が上げ、かつ AUDUSD が下げた日だけ。他の日・取得失敗は見送り)。07:58 のタスク(to_probe が自動登録)。
      v1.35(追補199・200): 記録のみ。仲値で実口座が買えた通貨について、お試し口座でスプレッド型(2.0 倍)の LOW も 1,000 円買い、権利行使価格のずれと勝敗を記録する。実口座の発注は変えない。
      v1.36(追補201): 条件を読む外部の価格を、業者のレートと突き合わせる。20bp を超えて食い違う日は「取得失敗」と同じ扱い(USDJPY 3 本・EURAUD は見送り、AUDJPY 02:00 と USDJPY の強弱は ×1.0)。
      v1.37(追補203・204): 仲値の発注の開始を定刻の 4 秒前 → 8 秒前に(FAST_BUY_DELAY −8.0)。5 本とも定刻の約 3 秒前までに出し終える。間隔・再試行・賭け金は変えない。
      v1.38(追補208・209): USDJPY 05:00 を定刻ちょうどに発注する(定刻の 30 秒前から契約と条件を読んでおく)。これまでは定刻の +30〜45 秒。他の脚は変えない。
      v1.64(追補420): 同じ回が 2 つ起動した時に、発注するのを 1 つだけにする(火曜 23:58 はタスクが 2 つあり、水曜 00:00 の脚を 2 回買う形だった)。
              あわせて、仲値の注文で返事が届かなかった時に同じ注文を出し直さない(買えているかもしれない)。返事が無い・商品の一覧が読めない・印を作れない時は知らせる。
      v1.65(追補455・ユーザー決定 2027-01-02「おすすめで」): 50 万円版への切り替えを取りやめ、30 万円版のまま(V50_ON = False)。脚・条件・強弱・仲値の額・お試し口座の額は変えない。
              1/2 正午からこの版が入るまでの間に 50 万円版の大きさで保存された落ち込みの累計(状態の版 4)は、30 万円版の大きさ(版 3)に直して引き継ぐ。
使い方: python to_live.py            # 定刻の脚を実行(タスクから)
        python to_live.py --settle   # 直近 3 日の取引結果を取り込む(毎日 06:40 のタスク)
        python to_live.py --plan     # 今日これから実行する脚を表示して終了(発注しない)
"""
import argparse, asyncio, base64, csv, datetime as dt, json, os, random, sys, time, urllib.request, urllib.error
VERSION = "1.65"
HERE = os.path.dirname(os.path.abspath(__file__))
UTC = dt.timezone.utc; JST = dt.timezone(dt.timedelta(hours=9))
HOSTS = {"demo": ("https://apidemo.theoption.com/v1", "wss://gatewaydemo.theoption.com/v1/ws"),
         "real": ("https://api.theoption.com/v1", "wss://gateway.theoption.com/v1/ws")}
MAX_STAKE = 200000; SCAN_SECS = 20; DAILY_STAKE_CAP = 600000   # 1 日のベット合計の上限(v1.8: 月曜 72,700 + ゴトー日の仲値 35,000、25 日なら 52,500 = 125,200。月曜 ×1.5 と 25 日が重なる 161,550 も収める)
FAST_MAX_ATTEMPTS = 3; FAST_RETRY_UNTIL_S = 30.0; FAST_RETRY_ROUND_S = 2.4; FAST_RETRY_HARD_MAX = 20; FAST_PRESCAN_SECS = 35; FAST_BUY_DELAY = -8.0; FAST_GAP = 1.2   # v1.5: 15M 脚は定刻の 25 秒前から契約を先読みし、定刻 +1 秒に 1.2 秒間隔で発注
# v1.25(追補141・ユーザー決定 2026-12-01「進めて」): 仲値の発注を定刻の 4 秒前(09:54:56)から始める(間隔 1.2 秒は同じ = API の 1 秒 1 回の制限内)。先読みは定刻 −35 秒から。
#   10 年のティック: 定刻の前 10 秒は勝率が平ら(約 65%)、定刻 +2 秒から落ちる(63%)。5 本の時刻割り +1,+2,+4,+6,+7 秒 64.1% → −4,−3,−1,0,+1 秒 65.6%。
# v1.37(追補203 Q085・ユーザー決定 2026-12-04「進めて」): 開始を定刻の 8 秒前(09:54:52)に。実口座 4 日分の発注 47 回で、定刻の 1.5 秒以上前は 2/2 約定、
#   定刻の −0.7 秒以降は 13/45(213 の拒否が集中)。1 日 5 本のうち平均 25% が買えず、買えた脚も +5〜+20 秒が多い。ティック: −12〜−1.6 秒は 64〜65% で平ら、
#   時刻割り −8.0・−6.8・−5.6・−4.4・−3.2 秒は 64.8%(現行の理想形 65.1%、実際に近い形 63.8%)。先読みは −35 秒のまま(発注まで 27 秒の余裕)。
FAST_LATE_SCAN_SECS = 20   # v1.6a: 枠が定刻ちょうどに出る場合に備え、定刻 +20 秒まで購読を続ける(そろった瞬間に打ち切るので通常は 1 秒以内)
STALE_RETRY_SECS = 15; STALE_RETRY_DEADLINE_MIN = 30   # v1.5a: 週明け 07:00 は業者のレート配信が数分〜10 分以上凍結し buy が 216 で拒否される(11/2 実測)。15 秒おきに 07:20 まで再試行
# v1.43(追補227、ユーザー決定 2026-12-07「進めて」): 12/7 の月曜は 216 が 20 分続き EURJPY を買えなかった。打ち切りを 20 → 30 分に延ばす(23H の脚は 30 分遅れても基準を上回る: Q030)。
#   遅れに弱い脚は短く切る: 月末の値決めの直後(1H)は 2 分(+3 分で 60% に落ちる: Q092)、ほかの 1H は 10 分(Q045)。
def stale_deadline_min(leg): return 2 if leg.get("me_post") else (10 if leg.get("kind") == "1H" else STALE_RETRY_DEADLINE_MIN)
# 実口座が一時的な拒否で保留になった時、お試し口座で同じ商品を 1 回だけ 1,000 円買ってみる(業者全体の停止か、実口座だけかの記録。失敗は無視)
REJECT_PROBE = True
def reject_probe(account, leg, c, day, out_dir, log, codes, stake=1000):
    """v1.47: お試し口座でも実口座と同じ金額で試す(拒否の原因が金額か口座かを見分ける。12/8 EURAUD は実口座 40,000 円が 3 回拒否の間に、お試し口座 1,000 円は 1 回で約定)。"""
    if not REJECT_PROBE or account != "real": return None
    try:
        k = key_for("demo")
        if not k or not key_matches_account("demo", k): return None
        amt = int(stake) if stake and stake > 0 else 1000
        st, resp = rest(HOSTS["demo"][0], "/trading/buy", k, buy_body(c["name"], c["expiration_time"], amt), timeout=8); resp = resp or {}
        d = resp.get("data") or {}; op = d.get("order_properties") or {}; ok = resp.get("status") == "success"
        log.write("reject_probe", {"leg": leg["id"], "amount": amt, "real_codes": codes, "demo_ok": ok, "demo_codes": err_codes(resp), "demo_trade": d.get("trade"), "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3]})
        append_csv(os.path.join(out_dir, "live_entries_demo.csv"), ["date", "strategy_id", "pair", "direction", "payout_actual", "stake", "trade_id", "strike", "contract", "note"],
                   [str(day), leg["id"] + "_RP", leg["pair"], leg["sel"], c["payout"], amt if ok else 0, d.get("trade") if ok else "", op.get("strike") if ok else "", c["name"], f"reject_probe(実口座は拒否 {codes}、同じ金額 {amt} 円で試す)" + ("お試し口座は約定" if ok else f"お試し口座も拒否 {err_codes(resp)}")])
        return ok
    except Exception as e: log.write("error", "reject_probe " + repr(e)[:200]); return None
TRANSIENT_CODES = {224, 213, 214, 216, 999}   # 再試行する一時的な拒否コード(216 = Unable to process your request: レート未配信など)
# 確定メニュー(追補18)。entry = JST の定刻、judge = 判定時刻 JST(next=翌日)、wds = 曜日(0=月)、months = 対象月(None=全月)
MENU = [
 # v1.4 (2026-10-31 追補31裁定): 事前登録4脚(追補18・23、10年フルのミッド再判定) + AUDJPY 02:00 プール脚(追補29、曜日・ペア横断で成立する因子)。
 #   DD予算40万円換算(追補23のDD30万配分 ×1.33、100円丸め)。v1.3 の勝率上位10はウォークフォワードで実力がインサンプルの約4割と判明し、紙上追跡に降格。
 #   next=False の脚は同日 06:00 判定(深夜建て)。wds は「建てる日」の曜日(火〜金 02:00 建て = 月〜木セッション末尾)。
 dict(id="EURJPY_N6",   pair="EURJPY", sel="HIGH", entry="07:00", judge="06:00", next=True,  stake=21300, wds=[0], months=None, kind="23H", skip_jp_holiday=True),
 dict(id="AUDJPY_N6",   pair="AUDJPY", sel="HIGH", entry="07:00", judge="06:00", next=True,  stake=22700, wds=[0], months=None, kind="23H", skip_jp_holiday=True),
 dict(id="NZDJPY_N6",   pair="NZDJPY", sel="HIGH", entry="07:00", judge="06:00", next=True,  stake=18700, wds=[0], months=None, kind="23H", skip_jp_holiday=True),
 dict(id="EURGBP_N6L",  pair="EURGBP", sel="LOW",  entry="23:00", judge="06:00", next=True,  stake=10000, wds=[0,1,2,4], months=[1,4,5,7,8,9,10,11], kind="23H"),
 dict(id="AUDJPY_02",   pair="AUDJPY", sel="HIGH", entry="02:00", judge="06:00", next=False, stake=4800,  wds=[1,2,3,4], months=None, kind="23H"),   # 火〜金 02:00 建て→同日 06:00(月〜木セッション)
 dict(id="USDJPY_02",   pair="USDJPY", sel="HIGH", entry="02:00", judge="06:00", next=False, stake=10000,  wds=[1,2,3,4], months=None, kind="23H"),   # v1.26(追補150): 火〜金 02:00。直前 4 時間に USDJPY が下げた日だけ(下の UJ_LEG)
 dict(id="USDJPY_00",   pair="USDJPY", sel="HIGH", entry="00:00", judge="06:00", next=False, stake=10000,  wds=[1,2,3,4], months=None, kind="23H"),   # v1.29(追補165): 火〜金 00:00。直前 4 時間(20:00 → 00:00)に下げた日だけ
 dict(id="USDJPY_05",   pair="USDJPY", sel="HIGH", entry="05:00", judge="06:00", next=False, stake=10000,  wds=[1,2,3,4], months=None, kind="23H"),   # v1.29(追補165): 火〜金 05:00。直前 4 時間(01:00 → 05:00)に下げた日だけ。購入の締め切りは 05:45
 # v1.61(追補349・350、ユーザー決定 2026-12-18「2通貨半額でお願いします」): 夜の円の戻りを EURJPY・GBPJPY にも(USDJPY の半額、00:00・02:00・05:00、直前 4 時間にその通貨が下げた日だけ。強弱なし)。下の XJ_LEGS
 dict(id="EURJPY_00",   pair="EURJPY", sel="HIGH", entry="00:00", judge="06:00", next=False, stake=5000,   wds=[1,2,3,4], months=None, kind="23H"),
 dict(id="EURJPY_02",   pair="EURJPY", sel="HIGH", entry="02:00", judge="06:00", next=False, stake=5000,   wds=[1,2,3,4], months=None, kind="23H"),
 dict(id="EURJPY_05",   pair="EURJPY", sel="HIGH", entry="05:00", judge="06:00", next=False, stake=5000,   wds=[1,2,3,4], months=None, kind="23H"),
 dict(id="GBPJPY_00",   pair="GBPJPY", sel="HIGH", entry="00:00", judge="06:00", next=False, stake=5000,   wds=[1,2,3,4], months=None, kind="23H"),
 dict(id="GBPJPY_02",   pair="GBPJPY", sel="HIGH", entry="02:00", judge="06:00", next=False, stake=5000,   wds=[1,2,3,4], months=None, kind="23H"),
 dict(id="GBPJPY_05",   pair="GBPJPY", sel="HIGH", entry="05:00", judge="06:00", next=False, stake=5000,   wds=[1,2,3,4], months=None, kind="23H"),
 dict(id="EURAUD_08",   pair="EURAUD", sel="LOW",  entry="08:00", judge="06:00", next=True,  stake=10000,  wds=[1,2,3], months=None, kind="23H"),   # v1.34(追補193): 火〜木 08:00 → 翌 06:00。豪ドル安が主因で EURAUD が上げた日だけ(下の EA_LEG)
 # v1.5 (2026-10-31 追補34裁定): 仲値後の反落。ゴトー日(gotobi=True: 土日・銀行休業日は直前の営業日に前倒し)の 09:55 建て→10:10 判定 LOW、15M FE 1.85。
 #   10年ミッド(FXCM M1) USDJPY 62.6 / EURJPY 64.8 / GBPJPY 62.8%(両期間合格、年別BE割れ0〜1)。3 本の相関 +0.63〜0.71。v1.4 と合算で 月+81,294 / 最大DD 344k。
 dict(id="USDJPY_NK",   pair="USDJPY", sel="LOW",  entry="09:55", judge="10:05", next=False, stake=7000,  wds=[0,1,2,3,4], months=None, kind="15M", gotobi=True),
 dict(id="EURJPY_NK",   pair="EURJPY", sel="LOW",  entry="09:55", judge="10:05", next=False, stake=7000,  wds=[0,1,2,3,4], months=None, kind="15M", gotobi=True),
 dict(id="GBPJPY_NK",   pair="GBPJPY", sel="LOW",  entry="09:55", judge="10:05", next=False, stake=7000,  wds=[0,1,2,3,4], months=None, kind="15M", gotobi=True),
 # v1.9 (2026-11-05 追補48): 判定 10:10 → 10:05(= 09:50 開場の 15M 枠を 09:55:01 に買う)。15M の枠は開場 +17 秒にならないと contracts ストリームに出ない
 #   (10/26 プローブで全枠 +17〜18 秒、11/5 デモは 5 本とも 09:55:28〜35 約定)。09:55 枠を待つと建てが 30 秒遅れ、1 分遅れの近似で勝率 −2〜5pp(CADJPY 57.2 で合格線)。
 #   09:50 枠は 09:50:17 から Open なので先読みで即見つかり、09:55:01 に建てられる。09:55→10:05 LOW の 10 年: USDJPY 64.3 / EURJPY 64.1 / GBPJPY 63.6 / CHFJPY 67.0 / CADJPY 63.1(10:10 判定と同等以上)、全体合算 月+104,073 / 最大DD 351,960。
 # v1.8 (2026-11-05 追補46・ユーザー決定「進めて下さい」): 仲値脚に CHFJPY・CADJPY を追加(Dukascopy M1 BID、10 年)。CHFJPY 66.4%(63.9/68.6、BE割れ 0/11)、CADJPY 62.1%(60.0/63.9、0/11)。
 #   既存 3 本との相関 +0.58〜0.74。全体合算で 月+100,609 / 最大DD 409,610(資金増額が前提)。建て遅延は最初の 1 分で −5〜6pp なので、発注順は既存 3 本の後(定刻 +4.6 秒・+5.8 秒)。
 dict(id="CHFJPY_NK",   pair="CHFJPY", sel="LOW",  entry="09:55", judge="10:05", next=False, stake=7000,  wds=[0,1,2,3,4], months=None, kind="15M", gotobi=True),
 dict(id="CADJPY_NK",   pair="CADJPY", sel="LOW",  entry="09:55", judge="10:05", next=False, stake=7000,  wds=[0,1,2,3,4], months=None, kind="15M", gotobi=True),
]
MIN_PAYOUT = {"1H": 1.85, "15M": 1.85, "23H": 1.90}; BOOST_PAYOUT = 2.0; BOOST_MULT = 1.5
# v1.18 (追補102・ユーザー決定「10万円は入金するので50万円版で」): MENU の stake は基準額(10 年の最大DD 約 33.6 万円の配分)。実際の発注額 = 基準額 × STAKE_SCALE(100 円単位)。
#   1.49 = 月末脚込み・強弱オフの形で 10 年の最大DD が 50 万円になる倍率(月期待 +163 千円、最悪月 −228 千円)。強弱(RUNUP_SIZING など)をオンにする版で見直す。
#   1 日上限は 170,000 → 240,000(最大の日 = 月曜 93,400 + 25 日の仲値 78,000 + EURGBP 14,900、または月末の月曜 93,400 + 仲値 39,000 + EURGBP 14,900 + 月末脚 44,700 = 192,000)。
# v1.19 (追補104・ユーザー決定「オン版で良い。本番で検証」): 強弱を 2 つともオン。オンの形は 10 年の最大DD が小さい(素で 298,274)ので、同じ DD 50 万円で倍率 1.67
#   (月期待 +200 千円、最悪月 −238 千円)。1 日上限 300,000(最大の日 = 金曜下落の月曜 130,900 + 25 日の仲値が全通貨上げ 123,000 + EURGBP 16,700 = 270,600)。
# v1.21 (追補115・ユーザー決定「100万版です」「50万円振込みました」): 100 万円版。現在の形(強弱 3 つ・月末脚)の 10 年の最大DD 285,194 → 100 万円になる倍率 3.51
#   (月期待 +42 万円、最悪月 −52 万円)。資金は週ごとに追加する運用(1 週間の発注の最大合計 約 80 万円)。残高が足りない時間帯は残高ガードで発注が止まる。
#   1 日上限 600,000(最大の日 = 金曜下落の月曜 274,900 + 25 日の仲値が全通貨上げ 258,500 + EURGBP 35,100 = 568,500)。1 脚の上限 MAX_STAKE 200,000 は変えない(最大 99,500)。
# v1.24 (追補127・ユーザー決定 2026-12-01「50万円に変更。資金余力的に。来週の月曜日から」): 50 万円版に戻す。倍率 1.67・1 日上限 300,000(v1.19 と同じ)。
#   現在の形の 10 年: 最大DD 約 48 万円、月期待 +20 万円、最悪月 −25 万円。月曜 3 本 35,600 / 37,900 / 31,200、仲値 11,700、EURGBP 16,700、AUDJPY 02:00 8,000、月末脚 16,700。
# v1.28 (追補157・ユーザー決定 2026-12-01「100万円でマージしてください」): 100 万円版のまま(v1.24 の 50 万円版への変更を取り消し)。倍率 3.51・1 日上限 600,000。
#   新しい形(USDJPY 02:00・仲値 3 段込み)の最大の日 = 金曜下落の月曜 275,100 + 25 日の仲値が全通貨 ×1.5 277,000 + EURGBP 35,100 = 587,200。
# v1.30 (追補170・ユーザー決定 2026-12-02「50万円はリスク無いなので2倍版で作成してください」): 50 万円版(倍率 1.67・1 日上限 300,000)に戻し、USDJPY 00:00・02:00・05:00 の基準額を 5,000 → 10,000(2 倍)。
#   10 年(〜2026-08、月末 USDCHF 追加前): 月平均 約 +27.6 万円、最大DD 約 45 万円。USDJPY 1 本 16,700 円、最大の日 = 金曜下落の月曜 130,900 + 25 日の仲値 ×1.5 131,500 + EURGBP 16,700 = 279,100。
# v1.33 (追補186 Q074・188、ユーザー決定 2026-12-03「1.33をマージしましょう」): 配分の見直し。10 年の最大DD(2024-07〜08 の円の急騰)は円クロスを買う脚(月曜・USDJPY・AUDJPY)が
#   まとめて負けた局面で、仲値(円クロスの売り)は逆に勝っていた。月曜 3 本を 0.75 倍、仲値 5 本を 1.25 倍にし、最大DD が v1.32 と同じ約 51.5 万円になるよう全体を 2.02 倍に。
#   10 年(〜2026-08、4 秒早い開始の上乗せなし): 月平均 約 +36.0 万円(v1.32 は 29.7 万円)、最悪月 −16.5 万円。後知恵の配分なので見込みは月 33〜34 万円。
#   賭け金: 月曜 32,300 / 34,400 / 28,300、仲値 17,700、EURGBP・USDJPY・月末 3 本 20,200、AUDJPY 02:00 9,700、月末 USDCHF 30,300。
#   1 日上限 400,000(最大の日 = 金曜下落の月曜 118,800 + 25 日の仲値が全通貨 ×1.5 199,000 + EURGBP 20,200 = 338,000)。
# v1.48 (追補256・ユーザー決定 2026-12-09「進めて」): 15 年(2012〜2026)の答え合わせ(追補248〜255)を受けて、合格の 10 本だけ・全体 × 0.62。
#   15 年で合格線を全期間で超えた脚だけを実口座に残す: 仲値 5 本、USDJPY 00:00・02:00・05:00、AUDJPY 02:00(下げた日だけ)、EURAUD 08:00、月末の直前 4 本・直後 5 本。
#   月曜 3 本と EURGBP 23:00 はお試し口座へ(DEMO_LEGS_FORCED)。AUDJPY 02:00 の「下げていない日・取得失敗」は見送り(お試し口座が _SK で記録)。
#   全体の倍率は「10 本の 15 年の落ち込みの 2 位(81.2 万円)を 50 万円に合わせる」= 2.67 × 0.616 = 1.64。15 年の計算: 月 約 25 万円・最大の落ち込み 約 56 万円・最悪の月 約 −40 万円。
# v1.49 (追補271・ユーザー決定 2026-12-09「候補の形で進めて。1.47 はデモで採用してください」):
#   実口座 = 合格の 10 本 × 全体 2.23(v1.48 の 1.36 倍)+ 落ち込みで半分にする決まり(下の DD_RULE)。15 年の計算: 月 約 32 万円・落ち込み 1 位 53 万 / 2 位 50 万円・最悪の月 約 −37 万円。
#   お試し口座 = v1.47 の形(13 本・全体 2.67、決まりなし)を実額で動かす(DEMO_V147)。実口座と同じ商品を v1.47 の額で買い、月曜 3 本・EURGBP・AUDJPY 02:00 の下げていない日も v1.47 の額で買う。
# v1.54(追補306・ユーザー決定 2026-12-15「30万版に出来ますか」「進めて」): 30 万円版。全体 2.23 → 1.34(0.6 倍)。脚・条件・強弱は変えない。
#   残高 約 32 万円に対して 50 万円版の落ち込みの見積もり(約 53 万円)が大きすぎるため。落ち込みの決まりの線も 0.6 倍(下の DD_HALF_AT)。お試し口座(v1.47 の額)は変えない。
STAKE_SCALE = 1.34
DEMO_V147 = True; DEMO_STAKE_SCALE = 2.67   # お試し口座に回した脚(DEMO_LEGS_FORCED)と、実口座の写し(shadow)の額の基準
# v1.40(追補217 Q105・ユーザー決定 2026-12-06「②で進めて」): 月曜 0.75 → 0.5625、USDJPY 3 本 ×1.25、全体 2.02 → 2.14、月末の値決め直後の 5 本を追加。
#   10 年の計算: 月 37.6 → 43.9 万円、最大の落ち込み 51.7 万円のまま、最悪月 −15.7 → −8.8 万円。1 日の上限は 400,000 → 600,000(月末の夜 + 深夜の脚 + 月曜が重なる日)。
# v1.41(追補220・221 Q107・ユーザー決定 2026-12-06「最良配分で進めて」): 月曜 0.5625 → 0.28125、EURGBP ×0.5、EURAUD 08:00 ×1.5、AUDJPY 02:00 ×1.5、全体 2.14 → 2.67。
#   10 年の計算: 月 44.0 → 52.1 万円、最大の落ち込み 51.8 万円のまま。39 万通りの総当たりで選んだ配分(過去への合わせ込みを含む)。1 日の上限 600,000 → 700,000。
MON_MULT = 0.28125; NK_MULT = 1.25; UJG_MULT = 1.25; XJ_IDS = tuple(f"{p}_{h}" for p in ("EURJPY", "GBPJPY") for h in ("00", "02", "05"))   # v1.61: 夜の EURJPY・GBPJPY(USDJPY の夜と同じ群の倍率)
GRP_MULT = {"EURGBP_N6L": 0.5, "EURAUD_08": 1.5, "AUDJPY_02": 1.5}   # グループごとの配分(月曜 3 本 = id が _N6 で終わる脚 / 仲値 = gotobi の脚)
def group_mult(leg): return GRP_MULT[leg["id"]] if leg["id"] in GRP_MULT else MON_MULT if leg["id"].endswith("_N6") else (NK_MULT if leg.get("gotobi") else (UJG_MULT if leg["id"] in ("USDJPY_00", "USDJPY_02", "USDJPY_05") or leg["id"] in XJ_IDS else 1.0))
# v1.63(追補387・ユーザー決定 2026-12-23「仲値は据え置きでお願いします」): 年始に 50 万円版へ切り替えた後も、仲値の脚(gotobi)だけは 30 万円版の額のまま。(切り替えそのものは v1.65 で取りやめた。下の V50_ON)
#   理由: 仲値の 2026 年 1〜8 月に理由の分からない落ち込みがあった(追補381・382)。NK_SCALE は apply_schedule が切り替えの時に入れる(None = 全体と同じ)。戻す時は NK_HOLD を False に。
NK_HOLD = True; NK_SCALE = None
def real_scale(leg): return NK_SCALE if (NK_SCALE and leg is not None and leg.get("gotobi")) else STAKE_SCALE
def base_stake(leg): return int(round(leg["stake"] * (DEMO_STAKE_SCALE if (DEMO_V147 and leg["id"] in DEMO_LEGS_FORCED) else real_scale(leg)) * group_mult(leg) / 100) * 100)
# v1.18 (追補99〜102・ユーザー決定「月末は採用」): 月末の値決め脚。月の最終営業日(ロンドンの日付、土日は前倒し)のロンドン 15:00 建て → 16:00 判定の 1H(1.90)。
#   その月の S&P500 が前営業日までプラスのときだけ EURUSD・GBPUSD・AUDUSD を HIGH(10 年 63.3%、前後半とも 63%)。マイナスの月・取得失敗の月は見送り(株安の月は 51.6% で損益分岐未満)。
#   建ては JST で夏時間 23:00(同日)/ 冬時間 00:00(翌日)。向きは発注の直前に決めるので sel は None。既存 10 脚との月次相関 +0.03。
#   戻すルール(追補102): 3 か月連続マイナス、または累計 −100,000 円、または 36 本時点で勝率 52.63% 未満 → お試し(demo_legs)へ。
ME_LEGS = [dict(id=f"{p}_ME", pair=p, sel=None, stake=10000, wds=[0,1,2,3,4], months=None, kind="1H", month_end=True) for p in ("EURUSD", "GBPUSD", "AUDUSD")]
# v1.32 (追補147 Q047・185、ユーザー決定 2026-12-03「3つ入れて下さい」): 月末の USDCHF。S&P500 の月間騰落の逆にドルを売買 = 株高の月は LOW、株安の月は HIGH(10 年 70.8%・113 日)。
#   株安の月も建てる点が他の 3 本と違う(me_both)。取得失敗の月は見送り。足すと月平均 +3%、最大DD は約 4% 減(追補185)。
ME_LEGS.append(dict(id="USDCHF_ME", pair="USDCHF", sel=None, stake=15000, wds=[0,1,2,3,4], months=None, kind="1H", month_end=True, me_both=True))
# v1.40(追補212〜217 Q091〜Q105): 月末の値決めの「直後」の 1H(ロンドン 16:00 → 17:00)。直前のドル売りが戻る向き = EURUSD・GBPUSD・AUDUSD LOW、USDCHF・USDJPY HIGH。
#   S&P500 の月間上昇が ME_POST_MIN(2.5%)を超えた月だけ建てる(10 年 46 回: 4 通貨 77.7%、USDJPY 71.7%。それ以下の株高の月は 42〜56%)。取得失敗・それ以外の月は見送り。
#   建ては値決めから 2 分以内(+0 分 64.6 / +1 分 66.3 / +2 分 65.0 / +3 分 60.2%)。直前の脚(_ME)は値決めの時刻に満期なので、同じ通貨の両建てにはならない。
ME_POST_MIN = 2.5
MP_LEGS = [dict(id=f"{p}_MP", pair=p, sel=sel, stake=20000, wds=[0,1,2,3,4], months=None, kind="1H", month_end=True, me_post=True)
           for p, sel in (("EURUSD", "LOW"), ("GBPUSD", "LOW"), ("AUDUSD", "LOW"), ("USDCHF", "HIGH"), ("USDJPY", "HIGH"))]

def jwt_iss(key):
    try:
        p = key.split(".")[1]; p += "=" * (-len(p) % 4)
        return json.loads(base64.urlsafe_b64decode(p).decode("utf-8")).get("iss")
    except Exception: return None

def rest(base, path, key, body=None, timeout=15):
    data = json.dumps(body or {}).encode("utf-8")
    req = urllib.request.Request(base + path, data=data, method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"})
    if path == "/trading/buy": req.redirect_dict = dict.fromkeys(range(10))   # v1.64: 注文だけは転送(302 など)を追わない(追った先の失敗が「送れていない・拒否」に見えて、届いた注文をもう一度出してしまうため)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r: return r.status, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as e:
        try: b = e.read().decode("utf-8", "ignore")
        except Exception as x: return e.code, {"error": repr(x)}   # v1.64: 本文の途中で切れても、起動ごと落とさない
        try: return e.code, json.loads(b)
        except ValueError: return e.code, {"raw": b[:500]}
    except Exception as e: return None, {"error": repr(e)}

# v1.44(追補228、2026-12-07): 12/7 の 13:58・16:04・17:58 の起動が「接続先の名前を引けない」(getaddrinfo failed)で失敗した(スリープ復帰の直後とみられる)。
#   起動の直後に、業者のサーバー名が引けるようになるまで最大 NET_WAIT_SECS 秒待つ(2 秒おき)。待っても引けなければそのまま進む(従来どおり、通信できない回は発注しない)。
NET_WAIT_SECS = 25
SCAN_RETRIES = 2   # v1.45: 契約の購読が通信の失敗で落ちた時の取り直しの回数
def wait_network(account, log):
    if NET_WAIT_SECS <= 0: return True
    import socket
    host = HOSTS[account][0].split("//", 1)[1].split("/", 1)[0]; t0 = time.time(); n = 0
    while True:
        n += 1
        try: socket.getaddrinfo(host, 443); ok = True
        except Exception as e: ok = False; err = repr(e)[:120]
        if ok or time.time() - t0 + 2 > NET_WAIT_SECS: break
        time.sleep(2)
    if n > 1 or not ok: log.write("netwait", {"host": host, "ok": ok, "tries": n, "secs": round(time.time() - t0, 1), "error": None if ok else err}); log.say("通信の待ち:", "つながった" if ok else "つながらない", f"({n} 回・{time.time() - t0:.0f} 秒)")
    return ok

# ---- v1.50 (追補275・ユーザー決定 2026-12-10「進めて」): 通信の診断の記録 ----
# 発注のたびに、裏で (1) 業者の名前を引く時間 (2) 別の有名なサイトの名前を引けるか (3) 名前を使わない直接の接続の時間 を測って netdiag の行に残す。
# 12/7・12/8・12/10 に PC 側の通信の不調で発注できなかった。原因が DNS か回線かを切り分けるため。発注とは別の糸で動かし、発注を遅らせない。
NET_DIAG = True; NET_DIAG_TIMEOUT = 4
NET_DIAG_NAMES = ("www.google.com", "www.cloudflare.com"); NET_DIAG_IPS = (("1.1.1.1", 443), ("8.8.8.8", 53))
def net_diag(account):
    """通信の状態を測って dict で返す(失敗は error に入れ、例外は出さない)。"""
    import socket
    host = HOSTS[account][0].split("//", 1)[1].split("/", 1)[0]; out = {"t_jst": dt.datetime.now(JST).strftime("%H:%M:%S"), "dns": {}, "tcp": {}}
    for name in (host,) + tuple(NET_DIAG_NAMES):
        t0 = time.time()
        try: ip = socket.getaddrinfo(name, 443)[0][4][0]; out["dns"][name] = {"ms": round((time.time() - t0) * 1000), "ip": ip}
        except Exception as e: out["dns"][name] = {"ms": round((time.time() - t0) * 1000), "error": repr(e)[:80]}
    targets = list(NET_DIAG_IPS) + ([(out["dns"][host]["ip"], 443)] if out["dns"][host].get("ip") else [])
    for ip, port in targets:
        t0 = time.time()
        try: socket.create_connection((ip, port), timeout=NET_DIAG_TIMEOUT).close(); out["tcp"][f"{ip}:{port}"] = {"ms": round((time.time() - t0) * 1000)}
        except Exception as e: out["tcp"][f"{ip}:{port}"] = {"ms": round((time.time() - t0) * 1000), "error": repr(e)[:80]}
    dns_ok = "ip" in out["dns"][host]; other_dns = any("ip" in out["dns"][n] for n in NET_DIAG_NAMES); line_ok = any("error" not in out["tcp"][f"{ip}:{port}"] for ip, port in NET_DIAG_IPS)
    out["verdict"] = "正常" if (dns_ok and line_ok) else "回線が不通" if not line_ok else "DNS の不調(回線は生きている)" if not other_dns else "業者の名前だけ引けない"
    return out
def start_net_diag(account, log):
    """診断を裏の糸で始める。戻り値の糸は main の最後で少しだけ待つ。"""
    if not NET_DIAG: return None
    import threading
    def work():
        try: log.write("netdiag", net_diag(account))
        except Exception as e:
            try: log.write("error", "netdiag " + repr(e)[:200])
            except Exception: pass
    th = threading.Thread(target=work, daemon=True); th.start(); return th

# ---- v1.50 (追補276・ユーザー決定 2026-12-10「進めて」): 通信の不調の自動回避 ----
# (1) 業者の名前が引けない時は、前に引けた接続先(_diag/dns_cache.json)を使う。無ければ公開の DNS(1.1.1.1 の HTTPS)で引き直す。
#     つなぐ相手の確認(証明書の検証)は名前で行うので、覚えた接続先が古くても別の相手につながることは無い(つながらないだけ)。
# (2) 残高が読めない時は、最後に読めた残高(買った分は引いてある)が新しく、必要額の BAL_FALLBACK_MARGIN 倍以上なら発注に進む。足りなければ業者が拒否する。
DNS_FALLBACK = True; DNS_DOH_URL = "https://1.1.1.1/dns-query?name={}&type=A"; DNS_DOH_TIMEOUT = 3
DNS_HOSTS = tuple(sorted({u.split("//", 1)[1].split("/", 1)[0] for pair in HOSTS.values() for u in pair}))
DNS_EVENTS = []   # この起動で回避が働いた記録(main の最後に書き出す)
BAL_FALLBACK = True; BAL_FALLBACK_MARGIN = 1.2; BAL_FALLBACK_MAX_HOURS = 12
def dns_cache_path(out_dir): return os.path.join(out_dir, "_diag", "dns_cache.json")
def dns_cache_load(out_dir):
    try: c = json.load(open(dns_cache_path(out_dir), encoding="utf-8")); return c if isinstance(c, dict) else {}
    except Exception: return {}
def dns_cache_save(out_dir, host, ip):
    try:
        c = dns_cache_load(out_dir)
        if (c.get(host) or {}).get("ip") == ip and str((c.get(host) or {}).get("t", ""))[:10] == dt.datetime.now(UTC).strftime("%Y-%m-%d"): return
        c[host] = {"ip": ip, "t": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        os.makedirs(os.path.dirname(dns_cache_path(out_dir)), exist_ok=True); json.dump(c, open(dns_cache_path(out_dir), "w", encoding="utf-8"))
    except Exception: pass
def doh_lookup(host, orig_getaddrinfo=None):
    """公開の DNS(HTTPS、IP で直接つなぐ)で A レコードを 1 つ引く。失敗は None。"""
    try:
        req = urllib.request.Request(DNS_DOH_URL.format(host), headers={"Accept": "application/dns-json"})
        with urllib.request.urlopen(req, timeout=DNS_DOH_TIMEOUT) as r: j = json.loads(r.read().decode("utf-8", "replace"))
        for a in j.get("Answer") or []:
            if a.get("type") == 1 and str(a.get("data", "")).count(".") == 3: return a["data"]
    except Exception: pass
    return None
def install_dns_fallback(out_dir):
    """socket.getaddrinfo を包む。業者の名前(DNS_HOSTS)が引けた時は接続先を覚え、引けない時は覚えた接続先 → 公開の DNS の順で代わりを返す。"""
    import socket
    if not DNS_FALLBACK or getattr(socket, "_chien_orig_getaddrinfo", None): return False
    orig = socket.getaddrinfo; socket._chien_orig_getaddrinfo = orig
    def patched(host, port, *a, **k):
        try:
            res = orig(host, port, *a, **k)
            if host in DNS_HOSTS and res: dns_cache_save(out_dir, host, res[0][4][0])
            return res
        except socket.gaierror as e:
            if host not in DNS_HOSTS: raise
            ip = (dns_cache_load(out_dir).get(host) or {}).get("ip"); via = "cache"
            if not ip: ip = doh_lookup(host); via = "doh"
            if not ip: DNS_EVENTS.append({"host": host, "via": None, "error": repr(e)[:80]}); raise
            if via == "doh": dns_cache_save(out_dir, host, ip)
            if len(DNS_EVENTS) < 50: DNS_EVENTS.append({"host": host, "via": via, "ip": ip, "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S")})
            return orig(ip, port, *a, **k)
    socket.getaddrinfo = patched; return True
def uninstall_dns_fallback():
    import socket
    o = getattr(socket, "_chien_orig_getaddrinfo", None)
    if o: socket.getaddrinfo = o; socket._chien_orig_getaddrinfo = None
def bal_path(out_dir): return os.path.join(out_dir, "_diag", "last_balance.json")
def bal_note(out_dir, account, balance=None, spent=0):
    """残高が読めたら覚える(balance)。買えたらその分を引く(spent)。"""
    try:
        try: c = json.load(open(bal_path(out_dir), encoding="utf-8"))
        except Exception: c = {}
        if balance is not None: c[account] = {"balance": float(balance), "t": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")}
        elif spent and account in c: c[account]["balance"] = float(c[account]["balance"]) - float(spent)
        else: return
        os.makedirs(os.path.dirname(bal_path(out_dir)), exist_ok=True); json.dump(c, open(bal_path(out_dir), "w", encoding="utf-8"))
    except Exception: pass
def bal_fallback(out_dir, account, need):
    """残高が読めない時の代わりの値。新しく(BAL_FALLBACK_MAX_HOURS 以内)、必要額 × BAL_FALLBACK_MARGIN 以上なら返す。そうでなければ None。"""
    if not BAL_FALLBACK: return None
    try:
        r = json.load(open(bal_path(out_dir), encoding="utf-8")).get(account) or {}
        age = (dt.datetime.now(UTC) - dt.datetime.strptime(r["t"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)).total_seconds() / 3600
        return float(r["balance"]) if (0 <= age <= BAL_FALLBACK_MAX_HOURS and float(r["balance"]) >= need * BAL_FALLBACK_MARGIN) else None
    except Exception: return None

# ---- v1.50 (追補276): 環境の定時の測定(30 分ごと。発注しない)----
# 通信(名前を引く時間・直接の接続・業者の応答)、時計のずれ、PC の状態(起動からの時間・空き容量・メモリ・CPU・電源・無線の強さ)を測り、
# out の env_health.csv に 1 行足す。劣っている点は warn の列に書く。Drive に同期され、Claude 側の定時の確認が読んで知らせる。
ENV_LIMITS = {"dns_ms": 1000, "tcp_ms": 500, "health_ms": 3000, "clock_s": 2.0, "disk_gb": 2.0, "mem_pct": 90, "cpu_pct": 90, "wifi_pct": 50, "uptime_days": 14}
ENV_HDR = ["t_jst", "version", "verdict", "dns_ms", "dns_other_ok", "tcp_ms", "broker_tcp_ms", "health_ms", "health_http", "clock_s", "uptime_h", "disk_gb", "mem_pct", "cpu_pct", "ac_power", "battery_pct", "wifi_pct", "dns_fallback", "warn"]
def sys_state():
    """PC の状態(Windows だけ。取れない項目は None)。"""
    out = {"uptime_h": None, "disk_gb": None, "mem_pct": None, "cpu_pct": None, "ac_power": None, "battery_pct": None, "wifi_pct": None}
    try:
        import shutil; out["disk_gb"] = round(shutil.disk_usage(HERE).free / 1e9, 1)
    except Exception: pass
    if os.name != "nt": return out
    try:
        import ctypes
        from ctypes import wintypes
        k32 = ctypes.windll.kernel32
        try: k32.GetTickCount64.restype = ctypes.c_ulonglong; out["uptime_h"] = round(k32.GetTickCount64() / 3600000, 1)
        except Exception: pass
        try:
            class MS(ctypes.Structure): _fields_ = [("dwLength", wintypes.DWORD), ("dwMemoryLoad", wintypes.DWORD)] + [(n, ctypes.c_ulonglong) for n in ("a", "b", "c", "d", "e", "f", "g")]
            m = MS(); m.dwLength = ctypes.sizeof(MS)
            if k32.GlobalMemoryStatusEx(ctypes.byref(m)): out["mem_pct"] = int(m.dwMemoryLoad)
        except Exception: pass
        try:
            class FT(ctypes.Structure): _fields_ = [("lo", wintypes.DWORD), ("hi", wintypes.DWORD)]
            def snap():
                i, k, u = FT(), FT(), FT(); k32.GetSystemTimes(ctypes.byref(i), ctypes.byref(k), ctypes.byref(u)); f = lambda x: (x.hi << 32) + x.lo; return f(i), f(k) + f(u)
            i0, t0 = snap(); time.sleep(1.0); i1, t1 = snap()
            if t1 > t0: out["cpu_pct"] = int(round(100 * (1 - (i1 - i0) / (t1 - t0))))
        except Exception: pass
        try:
            class PS(ctypes.Structure): _fields_ = [("ac", ctypes.c_ubyte), ("flag", ctypes.c_ubyte), ("pct", ctypes.c_ubyte), ("r", ctypes.c_ubyte), ("life", wintypes.DWORD), ("full", wintypes.DWORD)]
            ps = PS()
            if k32.GetSystemPowerStatus(ctypes.byref(ps)): out["ac_power"] = {0: False, 1: True}.get(ps.ac); out["battery_pct"] = None if ps.pct == 255 else int(ps.pct)
        except Exception: pass
    except Exception: pass
    try:
        import subprocess, re
        r = subprocess.run(["netsh", "wlan", "show", "interfaces"], capture_output=True, timeout=6); txt = r.stdout.decode("cp932", "replace")
        m = re.search(r"(?:Signal|シグナル)\s*:\s*(\d+)\s*%", txt)
        if m: out["wifi_pct"] = int(m.group(1))
    except Exception: pass
    return out
def env_warnings(row):
    """測った値から、劣っている点の一覧を作る。"""
    L_ = ENV_LIMITS; w = []; g = row.get
    if g("verdict") and g("verdict") != "正常": w.append("通信: " + str(g("verdict")))
    if g("dns_ms") is not None and g("dns_ms") > L_["dns_ms"]: w.append(f"名前を引くのが遅い({g('dns_ms')}ms)")
    if g("tcp_ms") is not None and g("tcp_ms") > L_["tcp_ms"]: w.append(f"回線が遅い({g('tcp_ms')}ms)")
    if g("health_http") != 200: w.append(f"業者の応答なし({g('health_http')})")
    elif g("health_ms") is not None and g("health_ms") > L_["health_ms"]: w.append(f"業者の応答が遅い({g('health_ms')}ms)")
    if g("clock_s") is not None and abs(g("clock_s")) > L_["clock_s"]: w.append(f"時計のずれ({g('clock_s')}秒)")
    if g("disk_gb") is not None and g("disk_gb") < L_["disk_gb"]: w.append(f"空き容量が少ない({g('disk_gb')}GB)")
    if g("mem_pct") is not None and g("mem_pct") > L_["mem_pct"]: w.append(f"メモリの使用が多い({g('mem_pct')}%)")
    if g("cpu_pct") is not None and g("cpu_pct") > L_["cpu_pct"]: w.append(f"CPU の使用が多い({g('cpu_pct')}%)")
    if g("ac_power") is False: w.append(f"電源が外れている(電池 {g('battery_pct')}%)")
    if g("wifi_pct") is not None and g("wifi_pct") < L_["wifi_pct"]: w.append(f"無線が弱い({g('wifi_pct')}%)")
    if g("uptime_h") is not None and g("uptime_h") > 24 * L_["uptime_days"]: w.append(f"再起動から {int(g('uptime_h') / 24)} 日")
    if g("dns_fallback"): w.append("名前が引けず、覚えた接続先で回避")
    return w
def run_envcheck(account, key, out_dir, log):
    base, _ = HOSTS[account]; host = base.split("//", 1)[1].split("/", 1)[0]; n0 = len(DNS_EVENTS)
    d = net_diag(account); row = {"t_jst": dt.datetime.now(JST).strftime("%Y-%m-%d %H:%M:%S"), "version": VERSION, "verdict": d["verdict"]}
    row["dns_ms"] = d["dns"][host]["ms"]; row["dns_other_ok"] = any("ip" in d["dns"][n] for n in NET_DIAG_NAMES)
    line = [v["ms"] for k_, v in d["tcp"].items() if "error" not in v and any(k_.startswith(ip + ":") for ip, _p in NET_DIAG_IPS)]; row["tcp_ms"] = min(line) if line else None
    br = [v for k_, v in d["tcp"].items() if not any(k_.startswith(ip + ":") for ip, _p in NET_DIAG_IPS)]; row["broker_tcp_ms"] = br[0]["ms"] if br and "error" not in br[0] else None
    t0 = time.time(); st, h = rest(base, "/trading/health", key, timeout=10) if key else (None, None); t1 = time.time()
    row["health_ms"] = round((t1 - t0) * 1000); row["health_http"] = st; row["clock_s"] = None
    try:
        ts = dt.datetime.strptime(str((h or {}).get("timestamp"))[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
        row["clock_s"] = round((dt.datetime.fromtimestamp((t0 + t1) / 2, UTC) - ts).total_seconds(), 1)
    except Exception: pass
    row.update(sys_state()); row["dns_fallback"] = len(DNS_EVENTS) > n0; warn = env_warnings(row); row["warn"] = " / ".join(warn)
    try: append_csv(os.path.join(out_dir, "env_health.csv"), ENV_HDR, [row.get(c, "") if row.get(c) is not None else "" for c in ENV_HDR])
    except Exception as e: log.write("error", "envcheck csv " + repr(e)[:200])
    log.write("envcheck", dict(row, diag=d)); log.say("環境の測定:", "異常なし" if not warn else row["warn"]); return 0
def ensure_env_task():
    """30 分ごとの測定のタスク(毎時 20 分・50 分)を、無ければ登録する(Windows だけ・1 日 1 回だけ確かめる)。発注の時刻(毎時 54〜58 分・28〜38 分)と重ならない。"""
    if os.name != "nt" or not ENV_TASK: return None
    mark = os.path.join(HERE, "envtask_checked.txt"); today = dt.datetime.now(JST).strftime("%Y-%m-%d")
    try:
        if open(mark, encoding="utf-8").read().strip() == today: return None
    except Exception: pass
    import subprocess
    try:
        runner = os.path.join(HERE, "to_run.ps1"); name = "chien_theoption_envcheck"
        if subprocess.run(["schtasks", "/Query", "/TN", name], capture_output=True, timeout=20).returncode != 0:
            tr = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{runner}" -Mode live_envcheck'
            r = subprocess.run(["schtasks", "/Create", "/SC", "MINUTE", "/MO", "30", "/ST", "00:20", "/TN", name, "/TR", tr, "/F"], capture_output=True, text=True, timeout=30); made = r.returncode == 0
        else: made = None
        open(mark, "w", encoding="utf-8").write(today); return made
    except Exception: return False
ENV_TASK = True

# ---- v1.51 (追補280・ユーザー決定 2026-12-10「進めて」): 発注の前の点検・Discord の通知・本番と予備の役割 ----
# 役割(to_config.json の "role"): "primary"(本番。既定)/ "standby"(予備。発注・取り込みをせず、点検と見張りだけ。記録は out\standby に分ける)。
# 発注の前の点検(--preflight): 発注の 10〜20 分前に、通信・業者の稼働確認・時計のずれ・残高・その時刻の商品・PC の状態を確かめ、
#   だめな点があれば Discord に送る。本番は生きている印(_diag/heartbeat_primary.json)を残し、予備はそれが古くなっていないかを見る。
# Discord のウェブフックはユーザー環境変数 THEOPTION_DISCORD_WEBHOOK(to_setdiscord.bat で設定)。discord.com のウェブフック以外には送らない。
PREFLIGHT_TIMES = ("23:50", "00:50", "01:50", "04:50", "07:50", "09:45"); PREFLIGHT_LEAD_MIN = 20
HEARTBEAT_STALE_MIN = 50; DISCORD_ENV = "THEOPTION_DISCORD_WEBHOOK"; DISCORD_DEDUP_MIN = 60
DISCORD_PREFIXES = ("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/", "https://ptb.discord.com/api/webhooks/", "https://canary.discord.com/api/webhooks/")
def machine_role(cfg=None):
    r = str((load_config() if cfg is None else cfg).get("role", "primary")).strip().lower(); return r if r in ("primary", "standby") else "primary"
def host_name():
    import socket
    try: return socket.gethostname()[:40]
    except Exception: return "?"
def heartbeat_path(base_out): return os.path.join(base_out, "_diag", "heartbeat_primary.json")
def write_heartbeat(base_out, what, claim_t=None):
    try:
        if claim_t is None: claim_t = str(load_config().get("claim_t", ""))
        if claimed_by_other(base_out, claim_t): return   # v1.55: 別の機械が後から本番を宣言していたら、その印を消さない
        os.makedirs(os.path.dirname(heartbeat_path(base_out)), exist_ok=True)
        json.dump({"host": host_name(), "t": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "version": VERSION, "what": what, "claim_t": claim_t, "demo": bool(key_for("demo"))}, open(heartbeat_path(base_out), "w", encoding="utf-8"), ensure_ascii=False)
    except Exception: pass
# v1.55(追補312・ユーザー決定 2026-12-16「Aです」): 本番の切り替えを 1 か所の操作にする。to_role_primary.bat(--claim)は宣言の時刻(claim_t)を
#   to_config.json と生きている印に書く。印は記録用のリポジトリで両方の機械に届く(to_sync は宣言の新しい印を優先)。本番の機械は動くたびに印を読み、
#   別の機械の宣言が自分の宣言より新しければ、自分で予備に下がる(to_config.json の role = standby)。戻す時はもう 1 台で to_role_primary.bat。
def save_config(cfg):
    p = os.path.join(HERE, "to_config.json"); tmp = p + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f: json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, p)
def standby_demo_ok(cfg, base_out):
    """予備の機械がお試し口座の脚を動かしてよいか(v1.57)。本番がお試しを動かしている(印に demo = true)なら動かさない。"""
    if not cfg.get("demo_on_standby") or not key_for("demo"): return False
    try: hb = json.load(open(heartbeat_path(base_out), encoding="utf-8"))
    except Exception: hb = {}
    return not (isinstance(hb, dict) and hb.get("demo") is True)
def claimed_by_other(base_out, my_claim_t):
    """別の機械が自分より新しく本番を宣言していれば、その印(dict)。そうでなければ None。"""
    try: hb = json.load(open(heartbeat_path(base_out), encoding="utf-8"))
    except Exception: return None
    if not isinstance(hb, dict) or not hb.get("host") or hb.get("host") == host_name(): return None
    return hb if str(hb.get("claim_t", "")) > str(my_claim_t or "") else None
def heartbeat_age_min(base_out):
    try:
        h = json.load(open(heartbeat_path(base_out), encoding="utf-8"))
        return round((dt.datetime.now(UTC) - dt.datetime.strptime(h["t"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)).total_seconds() / 60, 1), h
    except Exception: return None, None
# v1.52(追補285・ユーザー決定 2026-12-12「進めて」): 二重の発注の防止。本番の機械は動くたびに生きている印(記録先の _diag/heartbeat_primary.json、Drive で同期)に
#   自分の名前を書く。発注の前に印を読み、別の機械が DUP_GUARD_MIN 分以内に本番として書いていたら、発注せずに Discord で知らせる(2 台とも本番になっている)。
#   役割の切り替え(to_role_primary.bat)は --claim で印を自分の名前に書き換える。印が読めない(Drive が無い)機械では働かない。
DUP_GUARD = True; DUP_GUARD_MIN = 45
def other_primary_active(base_out):
    """別の機械が最近、本番として動いていれば (その名前, 何分前)。そうでなければ None。"""
    if not DUP_GUARD: return None
    age, hb = heartbeat_age_min(base_out)
    if age is None or not isinstance(hb, dict): return None
    other = str(hb.get("host", ""))
    return (other, age) if other and other != host_name() and age < DUP_GUARD_MIN else None
# v1.64(追補420): 1 台の中での二重の発注の防止。火曜の 23:58 には同じ回のタスクが 2 つある(chien_theoption_live_0000 = 火曜だけ、chien_theoption_live_0000_daily = 毎日)。
#   2 つとも水曜 00:00 の脚(USDJPY・EURJPY・GBPJPY)を見るので、条件がそろった水曜は同じ注文を 2 回出す形だった(12/9〜12/30 の水曜は条件・商品・通信のどれかで発注が無く、2 重に買ったことは無い)。
#   業者の稼働と残高の確認が通った後、発注の準備に入る前に、回(口座・建てる日・定刻)ごとの印のファイルを「無ければ作る」。作れなければ別の起動が先に受け持っている → 発注しない。
#   お試し口座だけの脚(v1.47)と同じ仕組み。印を作れない(フォルダに書けない等)時は、従来どおり進む(発注を止めない)。
SLOT_GUARD = True; RC_DUP = 5
def take_slot(out_dir, account, legs, log):
    """この回を受け持つなら True。同じ回を別の起動が先に受け持っていれば False(発注してはいけない)。"""
    if not SLOT_GUARD: return True
    slot = f"{account}_{legs[0]['_day']}_{legs[0]['entry'].replace(':', '')}"; d = os.path.join(out_dir, "_diag", "locks")
    def go_on(what, e):   # 印を作れない → 守りが効かないまま進む。知らせる(実口座だけ)
        log.write("error", what + repr(e)[:200])
        if account == "real": notify_fail(out_dir, "slot_lock", f"二重の発注を防ぐ印のファイルを作れませんでした({slot})。発注はそのまま進めます")
        return True
    try: os.makedirs(d, exist_ok=True)
    except Exception as e: return go_on("slot_lock dir ", e)
    try: os.close(os.open(os.path.join(d, f"live_{slot}.lock"), os.O_CREAT | os.O_EXCL | os.O_WRONLY)); return True
    except FileExistsError: pass
    except Exception as e: return go_on("slot_lock ", e)
    log.say(f"同じ回({slot})を別の起動が受け持っている → この起動は発注しない(二重の発注の防止)"); log.write("guard", {"dup_run": slot, "legs": [l["id"] for l in legs]}); return False
def discord_notify(text, out_dir=None, kind=None):
    """Discord のウェブフックに送る。同じ kind は DISCORD_DEDUP_MIN 分に 1 回まで。設定が無い・送れない時は False(発注には影響させない)。"""
    url = os.environ.get(DISCORD_ENV, "").strip()
    if not url.startswith(DISCORD_PREFIXES): return False
    st_path = os.path.join(out_dir, "_diag", "discord_sent.json") if out_dir else None
    if kind and st_path:
        try:
            sent = json.load(open(st_path, encoding="utf-8"))
            last = dt.datetime.strptime(sent.get(kind, "2000-01-01T00:00:00Z"), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
            if (dt.datetime.now(UTC) - last).total_seconds() < DISCORD_DEDUP_MIN * 60: return False
        except Exception: sent = {}
    try:
        body = json.dumps({"content": str(text)[:1900]}).encode("utf-8")
        req = urllib.request.Request(url, data=body, method="POST", headers={"Content-Type": "application/json", "User-Agent": "chien-theoption/" + VERSION})
        with urllib.request.urlopen(req, timeout=8) as r: ok = 200 <= r.status < 300
    except Exception: return False
    if ok and kind and st_path:
        try:
            try: sent = json.load(open(st_path, encoding="utf-8"))
            except Exception: sent = {}
            sent[kind] = dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"); os.makedirs(os.path.dirname(st_path), exist_ok=True); json.dump(sent, open(st_path, "w", encoding="utf-8"))
        except Exception: pass
    return ok
def notify_fail(out_dir, kind, text):
    """発注の失敗を Discord に知らせる(本番の機械だけ)。"""
    try:
        if machine_role() == "primary": discord_notify(f"🚨 theoption({host_name()}): {text}", out_dir, kind)
    except Exception: pass
def preflight_legs(now_jst, account, cfg):
    legs = [l for l in legs_for_slot(now_jst, window_min=PREFLIGHT_LEAD_MIN) if (jst(l["_day"], l["entry"]) - now_jst).total_seconds() > 0]
    return [l for l in legs if account_for_leg(l, account, cfg) == account]
def run_preflight(account, key, out_dir, base_out, log, now_jst, cfg):
    """発注の前の点検。だめな点を返し、あれば Discord に送る。"""
    role = machine_role(cfg); legs = preflight_legs(now_jst, account, cfg); problems = []; info = {"role": role, "host": host_name(), "legs": [l["id"] for l in legs]}
    if role == "standby":
        age, hb = heartbeat_age_min(base_out); info["primary_age_min"] = age
        if age is None: problems.append("本番の機械の生きている印が見つからない")
        elif age > HEARTBEAT_STALE_MIN: problems.append(f"本番の機械の記録が {age:.0f} 分途絶えている(最後: {(hb or {}).get('host')})")
    if legs:
        base, wss = HOSTS[account]
        try:
            d = net_diag(account); info["net"] = d["verdict"]
            if d["verdict"] != "正常": problems.append("通信: " + d["verdict"])
        except Exception as e: problems.append("通信の診断に失敗 " + repr(e)[:60])
        t0 = time.time(); st, h = rest(base, "/trading/health", key, timeout=10) if key else (None, None); t1 = time.time()
        if st != 200 or (h or {}).get("status") == "fail": problems.append(f"業者の稼働確認に失敗({st})")
        else:
            try:
                ts = dt.datetime.strptime(str(h.get("timestamp"))[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC); skew = (dt.datetime.fromtimestamp((t0 + t1) / 2, UTC) - ts).total_seconds(); info["clock_s"] = round(skew, 1)
                if abs(skew) > ENV_LIMITS["clock_s"]: problems.append(f"PC の時計が {skew:+.1f} 秒ずれている")
            except Exception: pass
            st2, b = rest(base, "/wallet/balance", key, timeout=10); bal = deep_find(b, "balance")
            need = sum(base_stake(l) * BOOST_MULT for l in legs) * 1.25; info.update(balance=bal, need=round(need))
            if bal is None: problems.append("残高が読めない")
            elif float(bal) < need: problems.append(f"残高 {float(bal):,.0f} 円が次の発注の目安 {need:,.0f} 円に足りない")
            l23 = [l for l in legs if l.get("kind") == "23H"]
            if l23:
                try:
                    frames = asyncio.run(scan_contracts(wss, key, 8)); miss = [l["id"] for l in l23 if not pick_contract(frames, l, l["_day"])]
                    if miss: problems.append("商品が見つからない: " + ", ".join(miss))
                except Exception as e: problems.append("商品の読み取りに失敗 " + repr(e)[:60])
        try:
            sysd = sys_state(); info.update(sysd)
            if sysd.get("ac_power") is False: problems.append(f"電源が外れている(電池 {sysd.get('battery_pct')}%)")
            if sysd.get("disk_gb") is not None and sysd["disk_gb"] < ENV_LIMITS["disk_gb"]: problems.append(f"空き容量 {sysd['disk_gb']}GB")
            if sysd.get("mem_pct") is not None and sysd["mem_pct"] > ENV_LIMITS["mem_pct"]: problems.append(f"メモリ {sysd['mem_pct']}%")
        except Exception: pass
    info["problems"] = problems; log.write("preflight", info); log.say("発注の前の点検:", "異常なし" if not problems else " / ".join(problems))
    try: append_csv(os.path.join(out_dir, "preflight_log.csv"), ["t_jst", "host", "role", "legs", "problems"], [now_jst.strftime("%Y-%m-%d %H:%M:%S"), info["host"], role, " ".join(info["legs"]), " / ".join(problems)])
    except Exception: pass
    if role == "primary": write_heartbeat(base_out, "preflight")
    if problems:
        nxt = ", ".join(f"{l['entry']} {l['id']}" for l in legs) or "(この時刻の発注なし)"
        discord_notify(f"⚠️ theoption 発注前の点検({'本番' if role == 'primary' else '予備'}・{info['host']}・{now_jst:%m/%d %H:%M})\n次の発注: {nxt}\n" + "\n".join("- " + x for x in problems), out_dir, "preflight_" + role + "_" + "|".join(sorted(problems))[:60])
    return problems
TASKS_V151 = [("chien_theoption_preflight_" + t.replace(":", ""), t) for t in PREFLIGHT_TIMES]
def ensure_tasks_v151():
    """v1.50 の測定(30 分ごと)と v1.51 の発注の前の点検(1 日 6 回)のタスクを、無ければ登録する(Windows だけ・1 日 1 回だけ確かめる)。"""
    if os.name != "nt" or not ENV_TASK: return None
    mark = os.path.join(HERE, "tasks_checked_v151.txt"); today = dt.datetime.now(JST).strftime("%Y-%m-%d")
    try:
        if open(mark, encoding="utf-8").read().strip() == today: return None
    except Exception: pass
    import subprocess; made = []
    runner = os.path.join(HERE, "to_run.ps1")
    jobs = [("chien_theoption_envcheck", ["/SC", "MINUTE", "/MO", "30", "/ST", "00:20"], "live_envcheck")] + [(n, ["/SC", "DAILY", "/ST", t], "live_preflight") for n, t in TASKS_V151]
    for name, sc, mode in jobs:
        try:
            if subprocess.run(["schtasks", "/Query", "/TN", name], capture_output=True, timeout=20).returncode == 0: continue
            tr = f'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "{runner}" -Mode {mode}'
            r = subprocess.run(["schtasks", "/Create"] + sc + ["/TN", name, "/TR", tr, "/F"], capture_output=True, text=True, timeout=30); made.append((name, r.returncode))
        except Exception as e: made.append((name, repr(e)[:60]))
    try: open(mark, "w", encoding="utf-8").write(today)
    except Exception: pass
    return made

def err_codes(resp):   # v1.64: 番号の無い errors・一覧でない errors は「番号なし」とみなす(1.63 までは、番号なしを拒否と数えてもう一度出す・errors が null だと起動ごと落ちる形だった)
    e = resp.get("errors") if isinstance(resp, dict) else None
    return [x["errorCode"] for x in (e if isinstance(e, list) else []) if isinstance(x, dict) and isinstance(x.get("errorCode"), (int, str))]
# v1.64(追補420): 注文は送ったのに、買えたかどうかが分からない返事か(時間切れ・途中で切れた・業者の側の障害 5xx・読めない返事)。
#   業者の拒否の番号がある時と、HTTP 4xx(受け付けていない)、接続できずに送れていない時(URLError)は「買えていない」と分かる → False。
#   これまでに実口座へ出した注文の返事は全部、約定か拒否の番号のどちらかだった(この場面はまだ起きていない)。
def no_answer(st, resp):
    r = resp if isinstance(resp, dict) else {}
    if r.get("status") == "success" or err_codes(r): return False
    if isinstance(st, int) and 400 <= st < 500: return False
    return not str(r.get("error") or "").startswith("URLError(")

# ---- v1.11 (追補59): SKEW 門の「記録のみ」----
# 前金曜(建て日 − 3 日、無ければ直前営業日)の CBOE SKEW 終値が直近 252 営業日の 80 分位「超」かどうかを、月曜 07:00 の 3 本を建てる前に記録する。
# 発注は変えない(門が ON でも建てる)。取得・計算に失敗しても記録に error を残すだけで、発注には影響しない。分位の定義はプロップ側 q173 と同じ。
SKEW_URL = "https://cdn.cboe.com/api/global/us_indices/daily_prices/SKEW_History.csv"
SKEW_WIN = 252; SKEW_Q = 0.8; SKEW_LEGS = ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6")
def fetch_skew_csv(timeout=12):
    req = urllib.request.Request(SKEW_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: return r.read().decode("utf-8", "replace")
def skew_gate_state(text, day):
    """CSV(DATE,SKEW)と建て日から {ref_date, skew, pct, on} を返す。ref = day−3 日以前で最も新しい行。直前 251 営業日のうち当日値より小さい割合が pct。"""
    rows = []
    for line in text.splitlines()[1:]:
        p = line.strip().split(",")
        try: rows.append((dt.datetime.strptime(p[0], "%m/%d/%Y").date(), float(p[1])))
        except Exception: continue
    rows.sort(); cut = day - dt.timedelta(days=3)
    idx = max((i for i, (d, _) in enumerate(rows) if d <= cut), default=None)
    if idx is None or idx < SKEW_WIN - 1: raise ValueError("SKEW の履歴が足りない")
    d, v = rows[idx]; w = [x for _, x in rows[idx - (SKEW_WIN - 1):idx]]
    pct = sum(1 for x in w if x < v) / len(w)
    return {"ref_date": str(d), "skew": v, "pct": round(pct, 4), "on": pct > SKEW_Q, "stale_days": (cut - d).days}
def record_skew_gate(day, legs, out_dir, log):
    if not any(l["id"] in SKEW_LEGS for l in legs): return None
    try: st = skew_gate_state(fetch_skew_csv(), day)
    except Exception as e: st = {"error": repr(e)[:200]}
    log.write("skew_gate", dict(st, day=str(day), mode="record_only"))
    log.say("SKEW 門(記録のみ):", st)
    try: append_csv(os.path.join(out_dir, "skew_gate_log.csv"), ["date", "ref_date", "skew", "pct", "on", "error"],
                    [str(day), st.get("ref_date", ""), st.get("skew", ""), st.get("pct", ""), st.get("on", ""), st.get("error", "")])
    except Exception as e: log.write("error", repr(e))
    return st

# ---- v1.17 (追補96): 月曜 3 本の「前の金曜の騰落」の「記録のみ」----
# 10 年検証(追補40・96): 前の金曜(木 21:00 UTC → 金 21:00 UTC)が下落だった週の月曜 HIGH は 64.8%、上昇だった週は 58.8%(年度別 10/10 で同じ向き)。
# 配分(下落 ×1.25 / 上昇 ×0.75)に使う前に、月曜 07:00 の発注前に外部の 1 時間足から騰落を記録する。発注は変えない。取得に失敗しても error を残すだけ。
FRI_PAIRS = {"EURJPY_N6": "EURJPY", "AUDJPY_N6": "AUDJPY", "NZDJPY_N6": "NZDJPY"}
def fetch_hourly(pair, timeout=12):
    """外部の 1 時間足を [(UTC の datetime, open, close)] で返す(直近 10 日)。"""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{pair}=X?range=10d&interval=1h"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: res = json.loads(r.read().decode("utf-8", "replace"))["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    return [(dt.datetime.fromtimestamp(t, UTC).replace(tzinfo=None), o, c) for t, o, c in zip(res["timestamp"], q["open"], q["close"]) if o is not None and c is not None]
def friday_state(bars, day):
    """1 時間足と建て日(月曜)から {thu, fri, ret_bp, down}。thu = 木曜 21:00 UTC 時点、fri = 金曜 21:00 UTC 時点(その時刻の足の始値。無ければ直前 6 時間以内の最後の足の終値)。"""
    def at(t):
        for ts, o, c in bars:
            if ts == t: return o
        prev = [(ts, c) for ts, o, c in bars if t - dt.timedelta(hours=6) <= ts < t]
        if not prev: raise ValueError(f"{t} 付近の足が無い")
        return max(prev)[1]
    fri = dt.datetime(day.year, day.month, day.day, 21) - dt.timedelta(days=3); thu = fri - dt.timedelta(days=1)
    a = at(thu); b = at(fri); ret = (b / a - 1) * 10000
    return {"thu": round(a, 5), "fri": round(b, 5), "ret_bp": round(ret, 1), "down": ret < 0}
# v1.19: 配分に使う。下落 ×1.25 / 上昇・変わらず ×0.75 / 取得失敗や異常値(|騰落| > 5%)は ×1.0。
FRI_SIZING = True; FRI_MULT_DOWN = 1.25; FRI_MULT_UP = 0.75; FRI_MAX_BP = 500
def fri_mult(st):
    if not isinstance(st, dict) or "error" in st or st.get("ret_bp") is None or abs(st["ret_bp"]) > FRI_MAX_BP: return 1.0
    return FRI_MULT_DOWN if st.get("down") else FRI_MULT_UP
def record_friday(day, legs, out_dir, log):
    out = {}
    for l in legs:
        pair = FRI_PAIRS.get(l["id"])
        if not pair: continue
        try: st = friday_state(fetch_hourly(pair), day)
        except Exception as e: st = {"error": repr(e)[:200]}
        out[l["id"]] = st; log.write("fri_down", dict(st, leg=l["id"], day=str(day), mode="sizing" if FRI_SIZING else "record_only", mult=fri_mult(st)))
        try: append_csv(os.path.join(out_dir, "fri_down_log.csv"), ["date", "pair", "thu", "fri", "ret_bp", "down", "error"],
                        [str(day), pair, st.get("thu", ""), st.get("fri", ""), st.get("ret_bp", ""), st.get("down", ""), st.get("error", "")])
        except Exception as e: log.write("error", repr(e))
    if out: log.say("金曜の騰落:", {k: (v.get("ret_bp"), v.get("down")) if "error" not in v else "error" for k, v in out.items()})
    return out

# ---- v1.20 (追補107〜109・ユーザー決定「Cでお願いします」): AUDJPY 02:00 の強弱 ----
# 建てる直前の 4 時間(22:00 → 02:00 JST = 13:00 → 17:00 UTC)に AUDJPY が下げていた日は ×1.25、それ以外は ×0.75。
# 10 年: 下げた日 60.2% / 他 53.2%(日単位 z 3.19、9/10 年)。外部の 1 時間足(fetch_hourly)で判定し、取得失敗・異常値(|騰落| > 3%)は ×1.0。
AJ_SIZING = True; AJ_LEG = "AUDJPY_02"; AJ_MULT_DOWN = 1.25; AJ_MULT_OTHER = 0.0; AJ_MULT_ERR = 0.0; AJ_MAX_BP = 300; AJ_HOURS = 4
# ---- v1.36 (追補201・ユーザー決定 2026-12-04「4をお願いします」): 外部の価格(1 時間足)の「いまの値」を、業者のレートと突き合わせる ----
# 条件(直前 4 時間の騰落)は外部の 1 か所から読んでいる。値が誤っていても気づけなかったので、発注の直前に業者のレートを読み、XCHK_MAX_BP を超えて食い違えば
# その通貨の読み取りを「取得失敗」と同じ扱いにする(見送り、または強弱なしの ×1.0)。業者のレートが取れない時は突き合わせをせずに続ける(発注を止めない)。記録は jsonl の xcheck。
# 突き合わせられるのは「いまの値」だけ(4 時間前の基準値と S&P500 は対象外)。
XCHK = True; XCHK_MAX_BP = 20.0; XCHK_SECS = 3.0
_XCHK = None   # run_entries が発注の前に設定する関数(pairs_now: {通貨: 外部のいまの値}) → {通貨: 食い違い(bp)}
def make_xchk(wss, key, log):
    cache = {}
    def chk(pairs_now):
        need = [p for p in pairs_now if p not in cache]
        if need:
            r = snap_rates_sync(wss, key, need, XCHK_SECS)
            for p in need:
                v = r.get(p) if isinstance(r, dict) else None
                cache[p] = v.get("rate") if isinstance(v, dict) else None
        out = {}
        for p, now in pairs_now.items():
            b = cache.get(p)
            if b and now: out[p] = round(abs(now / b - 1) * 10000, 1)
        try: log.write("xcheck", {"ext": pairs_now, "broker": {p: cache.get(p) for p in pairs_now}, "diff_bp": out, "max_bp": XCHK_MAX_BP})
        except Exception: pass
        return out
    return chk
def xchk_states(sts):
    """sts = {通貨: ny_state の結果}。業者のレートと XCHK_MAX_BP を超えて食い違う通貨の結果を {"error": ...} に置き換えて返す。突き合わせできない時はそのまま。"""
    if not XCHK or _XCHK is None: return sts
    try: diff = _XCHK({p: st["now"] for p, st in sts.items() if isinstance(st, dict) and "error" not in st and st.get("now")})
    except Exception: return sts
    out = dict(sts)
    for p, dbp in (diff or {}).items():
        if dbp > XCHK_MAX_BP: out[p] = {"error": f"外部の価格が業者のレートと {dbp}bp 食い違う(外部 {sts[p].get('now')})"}
    return out
def ny_state(bars, entry_utc):
    """1 時間足 [(UTC, open, close)] と建て時刻(UTC・tz なし)から {ref, now, ret_bp, down}。ref = 建ての AJ_HOURS 時間前の足の始値。
    now = 建て時刻の足の始値(まだ無ければ、直前 2 時間以内の最後の足の終値)。"""
    e = entry_utc.replace(minute=0, second=0, microsecond=0); t0 = e - dt.timedelta(hours=AJ_HOURS)
    ref = next((o for ts, o, c in bars if ts == t0), None)
    if ref is None: raise ValueError(f"{t0} の足が無い")
    now = next((o for ts, o, c in bars if ts == e), None)
    if now is None:
        prev = [(ts, c) for ts, o, c in bars if e - dt.timedelta(hours=2) <= ts < e]
        if not prev: raise ValueError(f"{e} 付近の足が無い")
        now = max(prev)[1]
    ret = (now / ref - 1) * 10000
    return {"ref": round(ref, 5), "now": round(now, 5), "ret_bp": round(ret, 1), "down": ret < 0}
def aj_mult(st):
    if not isinstance(st, dict) or "error" in st or st.get("ret_bp") is None or abs(st["ret_bp"]) > AJ_MAX_BP: return AJ_MULT_ERR   # v1.48: 取得失敗は見送り(分からない日は賭けない。v1.47 までは ×1.0)
    return AJ_MULT_DOWN if st.get("down") else AJ_MULT_OTHER
# ---- v1.26 (追補150・ユーザー決定 2026-12-01「進めて」): USDJPY 02:00 HIGH。建てる直前の 4 時間(13:00 → 17:00 UTC)に USDJPY が下げた日だけ発注する ----
# 10 年(FXCM 1 分足の中値): 下げた日 60.5%(926 本、前半 58.1 / 後半 63.2)/ 下げていない日 51.0%(損益分岐未満 → 見送り)。別データ(時間足 bid)では 56.7%。
# AUDJPY 02:00 との同日の勝ち負けの一致は 64%。取得失敗・異常値(|騰落| > 3%)も見送る(分からない日は賭けない)。記録は uj_ny_log.csv。
UJ_LEG = "USDJPY_02"
# v1.29 (追補165・ユーザー決定 2026-12-02「進めて」): 同じ条件(建ての前 4 時間に下げた日だけ HIGH)を 00:00 と 05:00 にも。10 年(Dukascopy の中値): 00:00 58.2% / 05:00 63.2%(FXCM 57.3 / 62.9)。
#   02:00 との同じ日の勝ち負けの一致は 74% / 58%。現行 + 02:00 に 2 本を足すと、最大DD を揃えた月平均 +14.2%。記録は uj00_ny_log.csv / uj05_ny_log.csv。
UJ_LEGS = {"USDJPY_02", "USDJPY_00", "USDJPY_05"}
# v1.61(追補349・350・ユーザー決定 2026-12-18「2通貨半額でお願いします」): 同じ条件(建ての前 4 時間にその通貨が下げた日だけ HIGH)を EURJPY・GBPJPY の 00:00・02:00・05:00 にも。額は USDJPY の半分、下げの主因の強弱は付けない。
#   15 年(落ち込みで半分にする決まり込み): USDJPY はそのままで 2 通貨を半額ずつ足すと、最大の落ち込み 31.6 → 33.6 万円、年の利益 +26%(中値の計算。拒否・業者の値の差は入らない)。置き換えは悪くなるので、しない。
#   この時刻の商品の倍率・約定は本番で初めて確かめる(契約なし・倍率が下限未満なら見送り)。記録は eurjpy00_ny_log.csv など。
XJ_LEGS = set(XJ_IDS); NY_COND_LEGS = UJ_LEGS | XJ_LEGS
def uj_csv(leg): return f"{leg['pair'].lower()}{leg['entry'][:2]}_ny_log.csv" if leg["id"] in XJ_LEGS else "uj_ny_log.csv" if leg["id"] == UJ_LEG else f"uj{leg['entry'][:2]}_ny_log.csv"
def uj_ok(st):
    return isinstance(st, dict) and "error" not in st and st.get("ret_bp") is not None and abs(st["ret_bp"]) <= AJ_MAX_BP and st.get("down") is True
# ---- v1.31 (追補178・179・ユーザー決定 2026-12-03「進めてください」→「両方」): USDJPY の 3 本に強弱。下げの主因が円高なら ×1.25、ドル安なら ×0.75 ----
# 円高の大きさ = EURJPY・GBPJPY・AUDJPY の平均の下げ、ドル安の大きさ = EURUSD・GBPUSD・AUDUSD の平均の上げ(USDJPY・EURJPY・GBPJPY・AUDUSD の時間足から合成、建ての前 4 時間)。
# 10 年(Dukascopy の中値): 円高が主因 63.9% / ドル安が主因 57.4%(日単位 z 2.98、全年で同じ向き)。月平均 +1.7%、最大DD +2.9%。取得失敗・異常値は ×1.0。記録は uj_driver_log.csv。
UJ_SIZING = True; UJ_MULT_YEN = 1.25; UJ_MULT_USD = 0.75; UJ_DRIVER_PAIRS = ("EURJPY", "GBPJPY", "AUDUSD")
def uj_driver_state(sts):
    """sts = {通貨ペア: ny_state の結果}(USDJPY・EURJPY・GBPJPY・AUDUSD)。{yen_bp, usd_bp, yen_driven} を返す。"""
    r = {}
    for p in ("USDJPY",) + UJ_DRIVER_PAIRS:
        st = sts.get(p)
        if not isinstance(st, dict) or "error" in st or st.get("ret_bp") is None or abs(st["ret_bp"]) > AJ_MAX_BP: raise ValueError(f"{p} の騰落が取れない")
        r[p] = st["ret_bp"]
    u = r["USDJPY"]; yen = -(r["EURJPY"] + r["GBPJPY"] + (r["AUDUSD"] + u)) / 3; usd = ((r["EURJPY"] - u) + (r["GBPJPY"] - u) + r["AUDUSD"]) / 3
    return {"yen_bp": round(yen, 1), "usd_bp": round(usd, 1), "yen_driven": yen > usd}
def uj_mult(dr):
    if not isinstance(dr, dict) or "error" in dr or dr.get("yen_driven") is None: return 1.0
    return UJ_MULT_YEN if dr["yen_driven"] else UJ_MULT_USD
def record_uj_driver(day, leg, st_uj, out_dir, log, deadline=None):
    """USDJPY の脚で、下げの主因を記録して返す。失敗しても {"error": ...} を返すだけ(発注は ×1.0 で続ける)。"""
    try:
        e = jst(day, leg["entry"]).astimezone(UTC).replace(tzinfo=None); sts = {"USDJPY": st_uj}
        for p in UJ_DRIVER_PAIRS:
            to = 5
            if deadline is not None:   # v1.47: 準備の時間が残っていなければ読まない(×1.0 で定刻に発注するほうを優先)
                rem = (deadline - dt.datetime.now(JST)).total_seconds()
                if rem < 1.5: raise TimeoutError("準備の時間切れ(定刻の発注を優先)")
                to = max(1.0, min(5.0, rem - 0.5))
            sts[p] = ny_state(fetch_hourly(p, timeout=to), e)
        if deadline is not None and (deadline - dt.datetime.now(JST)).total_seconds() < XCHK_SECS + 1: raise TimeoutError("準備の時間切れ(照合の前。定刻の発注を優先)")
        chk = xchk_states({p: sts[p] for p in UJ_DRIVER_PAIRS}); sts.update(chk)   # v1.36: USDJPY 自身は record_ny で突き合わせ済み
        dr = uj_driver_state(sts)
    except Exception as e2: dr = {"error": repr(e2)[:200]}
    m = uj_mult(dr); log.write("uj_driver", dict(dr, leg=leg["id"], day=str(day), mult=m, sizing=UJ_SIZING)); log.say(leg["id"], "下げの主因:", dr, "×", m)
    try: append_csv(os.path.join(out_dir, "uj_driver_log.csv"), ["date", "leg", "yen_bp", "usd_bp", "yen_driven", "mult", "error"],
                    [str(day), leg["id"], dr.get("yen_bp", ""), dr.get("usd_bp", ""), dr.get("yen_driven", ""), m, dr.get("error", "")])
    except Exception as e2: log.write("error", repr(e2))
    return dr
# ---- v1.34 (追補193 Q082・195、ユーザー決定 2026-12-03「Aで」): EURAUD 08:00 LOW(23H、翌 06:00 判定)。建ての前 4 時間(19:00 → 23:00 UTC = 04:00 → 08:00 JST)に ----
# EURAUD が上げ、かつ AUDUSD が下げた日(豪ドル安が主因)だけ発注する。10 年: 59.2%(FXCM、前半 56.5 / 後半 62.3、573 本)/ 59.0%(Dukascopy)。ユーロ高が主因の日は 49.7%。
# 既存の脚との月次相関 −0.08、月 約 5 本。直近 12 か月は 51.2% と弱い(紙上追跡の予定だったが、ユーザーの判断で小さく採用)。火〜木だけ(月曜は基準の時刻が週末、金曜は未検証)。
# 撤退の目安: 30 本時点で 51.28% 未満、または 3 か月連続マイナス → お試し口座へ。取得失敗・異常値(|騰落| > 3%)は見送り。記録は ea08_log.csv。
EA_LEG = "EURAUD_08"
def ea_ok(st_ea, st_au):
    for st in (st_ea, st_au):
        if not isinstance(st, dict) or "error" in st or st.get("ret_bp") is None or abs(st["ret_bp"]) > AJ_MAX_BP: return False
    return st_ea["ret_bp"] > 0 and st_au["ret_bp"] < 0
def record_ea(day, leg, out_dir, log):
    """EURAUD 08:00 の条件を読んで (発注するか, 記録) を返す。失敗は見送り。"""
    e = jst(day, leg["entry"]).astimezone(UTC).replace(tzinfo=None); sts = {}
    for p in ("EURAUD", "AUDUSD"):
        try: sts[p] = ny_state(fetch_hourly(p, timeout=6), e)
        except Exception as e2: sts[p] = {"error": repr(e2)[:200]}
    sts = xchk_states(sts)   # v1.36
    ok = ea_ok(sts["EURAUD"], sts["AUDUSD"])
    log.write("ea08", {"leg": leg["id"], "day": str(day), "euraud": sts["EURAUD"], "audusd": sts["AUDUSD"], "ok": ok}); log.say(leg["id"], "直前 4 時間:", {k: v.get("ret_bp", "error") for k, v in sts.items()}, "→", "発注" if ok else "見送り")
    try: append_csv(os.path.join(out_dir, "ea08_log.csv"), ["date", "euraud_bp", "audusd_bp", "ok", "error"],
                    [str(day), sts["EURAUD"].get("ret_bp", ""), sts["AUDUSD"].get("ret_bp", ""), ok, sts["EURAUD"].get("error", "") or sts["AUDUSD"].get("error", "")])
    except Exception as e2: log.write("error", repr(e2))
    return ok
def record_ny(day, leg, out_dir, log):
    try: st = ny_state(fetch_hourly(leg["pair"], timeout=6), jst(day, leg["entry"]).astimezone(UTC).replace(tzinfo=None))
    except Exception as e: st = {"error": repr(e)[:200]}
    st = xchk_states({leg["pair"]: st})[leg["pair"]]   # v1.36: 業者のレートと食い違えば取得失敗の扱い
    uj = leg["id"] in NY_COND_LEGS; mult = (1.0 if uj_ok(st) else 0.0) if uj else aj_mult(st)
    log.write("uj_ny" if uj else "aj_ny", dict(st, leg=leg["id"], day=str(day), mult=mult, sizing=AJ_SIZING)); log.say(leg["pair"], "02:00 直前 4 時間:", st)
    try: append_csv(os.path.join(out_dir, uj_csv(leg) if uj else "aj_ny_log.csv"), ["date", "ref", "now", "ret_bp", "down", "mult", "error"],
                    [str(day), st.get("ref", ""), st.get("now", ""), st.get("ret_bp", ""), st.get("down", ""), mult, st.get("error", "")])
    except Exception as e: log.write("error", repr(e))
    return st

# ---- v1.12 (追補64): 仲値の run-up(09:30 → 発注直前の上げ)の記録。v1.17 (追補96): 配分に使う仕組みを追加(既定は OFF = 記録のみ)----
# RUNUP_SIZING = True にすると、09:30 → 発注直前に上げた通貨は ×1.4、上げなかった通貨は ×0.4(レートが取れなかった通貨は ×1.0)。10 年: 上げ 67.3% / 他 59.0%。
# OFF の間は発注額を変えず、「ON ならいくらだったか」(shadow)だけを記録する。ON にするのは、記録したレートが外部と合うことを 3 回確認してから(別の版)。
RUNUP_SIZING = True; RUNUP_MULT_UP = 1.4; RUNUP_MULT_OTHER = 0.4; RUNUP_MAX_PIP = 150   # v1.19: オン。25 分で 150pip 超の差は読み取り異常とみなして ×1.0
def runup_mult(pair, rows):
    """run-up の行 [(pair, r0, r1, pip, up)] から、その通貨の倍率を返す。行が無ければ 1.0。"""
    for p, _, _, pip, up in rows or []:
        if p == pair: return 1.0 if abs(pip) > RUNUP_MAX_PIP else (RUNUP_MULT_UP if up else RUNUP_MULT_OTHER)
    return 1.0
# ---- v1.27 (追補155・ユーザー決定 2026-12-01「進めて」): 仲値の強弱を 3 段にする。信号 = (a) 直前の上げ(run-up)、(b) 前の米国の取引日に S&P500 が上げた ----
# 2 つそろえば ×1.5、どちらか 1 つは ×1.0、どちらも無ければ見送り(×0)。10 年: 上げ×株高 70〜73% / 1 つ 62〜70% / どちらも無し 52〜53%(損益分岐 54.05% 未満)。
# 賭け金あたりの期待値は 2 段(×1.4 / ×0.4)の 22.0〜23.8% → 24.2〜27.8%(分足 10 年・ティックとも前半 / 後半で上回る)。
# S&P500 が取れない日・古い日は従来の 2 段に戻す。run-up が読めなかった通貨(レート無し・異常値)は ×1.0 のまま。
NK_SPX_SIZING = True; NK3_BOTH = 1.5; NK3_ONE = 1.0; NK3_NONE = 0.0; NK_SPX_MAX_AGE_DAYS = 5
def spx_prev_state(bars, day):
    """S&P500 の日足 [(米国の日付, 終値)] と仲値の日(JST)から {ref, prev, ret_pct, up}。ref = day より前の最後の取引日(仲値の時刻には確定済み)、prev = その 1 つ前。"""
    done = sorted((d, c) for d, c in bars if d < day)
    if len(done) < 2: raise ValueError("S&P500 の日足が足りない")
    (pd_, pc), (rd, rc) = done[-2], done[-1]
    if (day - rd).days > NK_SPX_MAX_AGE_DAYS: raise ValueError("S&P500 の日足が古い")
    return {"ref": str(rd), "prev": str(pd_), "ret_pct": round((rc / pc - 1) * 100, 2), "up": rc > pc}
def record_spx_prev(day, out_dir, log):
    try: st = spx_prev_state(fetch_spx_daily(timeout=6), day)
    except Exception as e: st = {"error": repr(e)[:200]}
    log.write("nk_spx", dict(st, day=str(day), sizing=NK_SPX_SIZING)); log.say("仲値: 前の米国の取引日の S&P500:", st)
    try: append_csv(os.path.join(out_dir, "nk_spx_log.csv"), ["date", "ref", "prev", "ret_pct", "up", "error"], [str(day), st.get("ref", ""), st.get("prev", ""), st.get("ret_pct", ""), st.get("up", ""), st.get("error", "")])
    except Exception as e: log.write("error", repr(e))
    return st
def nk_mult(runup_m, spx):
    """run-up の倍率(×1.4 / ×0.4 / ×1.0 = 不明)と S&P の状態から、仲値の倍率を返す。S&P が無ければ run-up の 2 段のまま。"""
    if not NK_SPX_SIZING or not isinstance(spx, dict) or "error" in spx or spx.get("up") is None: return runup_m
    if runup_m not in (RUNUP_MULT_UP, RUNUP_MULT_OTHER): return runup_m
    n = int(runup_m == RUNUP_MULT_UP) + int(bool(spx["up"]))
    return NK3_BOTH if n == 2 else NK3_ONE if n == 1 else NK3_NONE
# ゴトー日の 09:30:00 と 09:54:50 頃に、仲値 5 通貨の業者レート(contract_data の asset.rate)を記録し、差(pip)と上げ/下げを残す。発注は変えない。
# 10 年検証(追補64): 上げた日の LOW 68.3% / 上げなかった日 58.9%。配分に使うかは、このレートが外部ミッドと合うことを確認してから別の版で決める。
RUNUP_PAIRS = ("USDJPY", "EURJPY", "GBPJPY", "CHFJPY", "CADJPY")
async def snap_rates(wss, key, pairs, secs):
    import websockets
    hdr = {"Authorization": "Bearer " + key}; out = {}
    try: conn = websockets.connect(wss, additional_headers=hdr, open_timeout=10, ping_interval=20, max_size=None)
    except TypeError: conn = websockets.connect(wss, extra_headers=hdr, open_timeout=10, ping_interval=20, max_size=None)
    async with conn as ws:
        first = json.loads(await asyncio.wait_for(ws.recv(), 10))
        if first.get("type") != "ready": return out
        for i, p in enumerate(pairs): await ws.send(json.dumps({"type": "subscribe", "reqId": str(i + 1), "stream": "contract_data", "contract": f"{p}|FE|23H|HIGHLOW|HIGH"}))
        t_end = time.time() + secs
        while time.time() < t_end and len(out) < len(pairs):
            try: fr = json.loads(await asyncio.wait_for(ws.recv(), max(0.2, t_end - time.time())))
            except (asyncio.TimeoutError, ValueError): continue
            pair = str(fr.get("key", "")).split("|")[0]; v = fr.get("values") or {}; a = v.get("asset")
            if isinstance(a, str):
                try: a = json.loads(a)
                except ValueError: a = None
            if pair in pairs and isinstance(a, dict) and a.get("rate") is not None and pair not in out:
                try: out[pair] = {"rate": float(a["rate"]), "ts": a.get("timestamp")}
                except (TypeError, ValueError): pass
    return out
def snap_rates_sync(wss, key, pairs, secs):
    try: return asyncio.run(snap_rates(wss, key, pairs, secs))
    except Exception as e: return {"_error": repr(e)[:200]}
def runup_rows(r0, r1):
    """09:30 のレート r0 と発注直前のレート r1({pair: {"rate": x}})から [(pair, r0, r1, pip, up)]。片方が無い通貨は除く。JPY クロスなので 1pip = 0.01。"""
    rows = []
    for p in RUNUP_PAIRS:
        a = (r0 or {}).get(p); b = (r1 or {}).get(p)
        if not isinstance(a, dict) or not isinstance(b, dict): continue
        pip = round((b["rate"] - a["rate"]) * 100, 1); rows.append((p, a["rate"], b["rate"], pip, pip > 0))
    return rows
def runup_path(out_dir): return os.path.join(out_dir, "_diag", "nk_rates.json")
def run_ratesnap(account, key, out_dir, log, now_jst):
    """09:29 起動 → ゴトー日なら 09:30:00 のレートを記録して終了(発注しない)。"""
    day = now_jst.date()
    if not is_gotobi(day): log.say("ゴトー日でない → レート記録なし"); return 0
    sleep_until(jst(day, "09:30")); _, wss = HOSTS[account]; r = snap_rates_sync(wss, key, RUNUP_PAIRS, 12)
    log.write("nk_rate_0930", r); log.say("09:30 のレート:", {k: v.get("rate") for k, v in r.items() if isinstance(v, dict)})
    path = runup_path(out_dir); os.makedirs(os.path.dirname(path), exist_ok=True)
    try: st = json.load(open(path, encoding="utf-8"))
    except Exception: st = {}
    st = {k: v for k, v in st.items() if k >= str(day - dt.timedelta(days=40))}; st[str(day)] = r
    json.dump(st, open(path, "w", encoding="utf-8"), ensure_ascii=False); return 0
def record_runup(wss, key, day, entry0, out_dir, log):
    """発注直前(先読みの後)に余裕があればレートを取り、09:30 との差を記録する。発注の開始(entry0 = v1.25 から定刻 −4 秒)を遅らせない(残り 5 秒未満なら何もしない)。"""
    try:
        remain = (entry0 - dt.datetime.now(JST)).total_seconds()
        if remain < 5: log.write("nk_runup", {"skipped": "no_time", "remain": round(remain, 1)}); return None
        r1 = snap_rates_sync(wss, key, RUNUP_PAIRS, min(6.0, remain - 3))
        try: r0 = json.load(open(runup_path(out_dir), encoding="utf-8")).get(str(day))
        except Exception: r0 = None
        rows = runup_rows(r0, r1); log.write("nk_runup", {"r0930": r0, "pre": r1, "rows": rows, "mode": "sizing" if RUNUP_SIZING else "record_only"})
        for p, a, b, pip, up in rows: append_csv(os.path.join(out_dir, "nk_runup_log.csv"), ["date", "pair", "rate_0930", "rate_pre", "pip", "up"], [str(day), p, a, b, pip, up])
        log.say("仲値 run-up(記録のみ):", [(p, pip) for p, _, _, pip, _ in rows]); return rows
    except Exception as e:
        log.write("error", repr(e)); return None

def deep_find(obj, key):
    if isinstance(obj, dict):
        if key in obj: return obj[key]
        for v in obj.values():
            r = deep_find(v, key)
            if r is not None: return r
    elif isinstance(obj, list):
        for v in obj:
            r = deep_find(v, key)
            if r is not None: return r
    elif isinstance(obj, str) and obj[:1] in "{[":
        try: return deep_find(json.loads(obj), key)
        except ValueError: return None
    return None

def contract_json(values):
    c = (values or {}).get("contract")
    if isinstance(c, dict): return c
    try: return json.loads(c) if c else None
    except (TypeError, ValueError): return None

def jst(day, hhmm):
    h, m = map(int, hhmm.split(":")); return dt.datetime(day.year, day.month, day.day, h, m, tzinfo=JST)

def judge_utc(leg, day):
    t = jst(day, leg["judge"]) + dt.timedelta(days=1 if leg["next"] else 0); return t.astimezone(UTC)

# ---- ゴトー日と日本の銀行休業日(v1.5) ----
def _equinox(y, which):   # 春分・秋分の近似式(1980〜2099 年で実用上一致)
    return int((20.8431 if which == "spring" else 23.2488) + 0.242194 * (y - 1980) - (y - 1980) // 4)

def jp_bank_holidays(y):
    """その年の銀行休業日(祝日・振替休日・国民の休日・12/31〜1/3)。法改正は 2019〜2021 の特例まで反映。"""
    import calendar
    H = {dt.date(y, m, d) for m, d in [(1, 1), (2, 11), (4, 29), (5, 3), (5, 4), (5, 5), (8, 11), (11, 3), (11, 23)]}
    if y >= 2020: H.add(dt.date(y, 2, 23))
    if y <= 2018: H.add(dt.date(y, 12, 23))
    H.add(dt.date(y, 3, _equinox(y, "spring"))); H.add(dt.date(y, 9, _equinox(y, "autumn")))
    def nth_mon(m, n):
        d = dt.date(y, m, 1); d += dt.timedelta(days=(7 - d.weekday()) % 7); return d + dt.timedelta(days=7 * (n - 1))
    H |= {nth_mon(1, 2), nth_mon(7, 3), nth_mon(9, 3), nth_mon(10, 2)}
    if y == 2019: H |= {dt.date(2019, 4, 30), dt.date(2019, 5, 1), dt.date(2019, 5, 2), dt.date(2019, 10, 22)}
    if y == 2020: H -= {nth_mon(7, 3), nth_mon(10, 2), dt.date(2020, 8, 11)}; H |= {dt.date(2020, 7, 23), dt.date(2020, 7, 24), dt.date(2020, 8, 10)}
    if y == 2021: H -= {nth_mon(7, 3), nth_mon(10, 2), dt.date(2021, 8, 11)}; H |= {dt.date(2021, 7, 22), dt.date(2021, 7, 23), dt.date(2021, 8, 8), dt.date(2021, 8, 9)}
    for h in sorted(H):   # 振替休日
        if h.weekday() == 6:
            d = h + dt.timedelta(days=1)
            while d in H: d += dt.timedelta(days=1)
            H.add(d)
    a = nth_mon(9, 3); b = dt.date(y, 9, _equinox(y, "autumn"))
    if (b - a).days == 2: H.add(a + dt.timedelta(days=1))   # 国民の休日
    H |= {dt.date(y, 1, 2), dt.date(y, 1, 3), dt.date(y, 12, 31)}
    return H

_HOL = {}
def is_bizday(day):
    if day.weekday() >= 5: return False
    if day.year not in _HOL: _HOL[day.year] = jp_bank_holidays(day.year)
    return day not in _HOL[day.year]

_GOTOBI = {}
def gotobi_days(y):
    """その年のゴトー日(5・10・15・20・25・月末。土日・銀行休業日は直前の営業日に前倒し)。"""
    import calendar
    if y not in _GOTOBI:
        out = set()
        for m in range(1, 13):
            for d in (5, 10, 15, 20, 25, calendar.monthrange(y, m)[1]):
                dd = dt.date(y, m, d)
                while not is_bizday(dd): dd -= dt.timedelta(days=1)
                out.add(dd)
        _GOTOBI[y] = out
    return _GOTOBI[y]

def is_gotobi(day): return day in gotobi_days(day.year) or day in gotobi_days(day.year + 1)   # 1/5 前倒しが前年 12 月末に入る場合も拾う

# v1.7 (追補43・ユーザー決定): 仲値脚のベットをゴトー日の種類で配分。25 日(給与・決済日)は 10 年で 70〜73%、月末は 58〜61%(前半が BE 近辺)。
GOTOBI_MULT = {"25": 1.5, "eom": 0.75, "other": 1.0}
def gotobi_kind(day):
    """前倒し後の営業日 day が、どの名目ゴトー日(5/10/15/20/25/月末)に対応するかを返す: '25' / 'eom' / 'other' / None(ゴトー日でない)。
    同じ営業日に複数の名目日が前倒しで重なることは無い(名目日は 5 日以上離れている)。"""
    import calendar
    for y, m in ((day.year, day.month), ((day + dt.timedelta(days=7)).year, (day + dt.timedelta(days=7)).month)):
        for d in (5, 10, 15, 20, 25, calendar.monthrange(y, m)[1]):
            dd = dt.date(y, m, d)
            while not is_bizday(dd): dd -= dt.timedelta(days=1)
            if dd == day: return "eom" if d == calendar.monthrange(y, m)[1] else ("25" if d == 25 else "other")
    return None
def gotobi_mult(leg, day):
    return GOTOBI_MULT.get(gotobi_kind(day) or "other", 1.0) if leg.get("gotobi") else 1.0

def is_jp_holiday(day): return day in jp_bank_holidays(day.year)
def is_due_today(leg, day, ignore_holiday=False):
    if leg.get("gotobi") and not is_gotobi(day): return False
    if leg.get("skip_jp_holiday") and not ignore_holiday and is_jp_holiday(day): return False   # v1.15(追補74): 日本の祝日の月曜は月曜 3 本を見送る(10 年勝率 47.5% < BE 51.3%)
    return day.weekday() in leg["wds"] and (leg["months"] is None or day.month in leg["months"])

def london_bst(d):
    """ロンドンが夏時間(3 月最終日曜 〜 10 月最終日曜の前日)か。"""
    last_sun = lambda m: max(dt.date(d.year, m, x) for x in range(25, 32) if dt.date(d.year, m, x).weekday() == 6)
    return last_sun(3) <= d < last_sun(10)
def london_last_bizday(y, m):
    import calendar
    d = dt.date(y, m, calendar.monthrange(y, m)[1])
    while d.weekday() >= 5: d -= dt.timedelta(days=1)
    return d
def month_end_legs(day):
    """JST の day に建てる月末脚。夏時間 = ロンドンの最終営業日と同じ日の 23:00 建て(判定 翌 00:00)。冬時間 = その翌日の 00:00 建て(判定 01:00)。"_ldn" にロンドンの日付を持たせる。"""
    out = []
    if london_bst(day) and day == london_last_bizday(day.year, day.month):
        out = [dict(l, entry="23:00", judge="00:00", next=True, _ldn=day) for l in ME_LEGS]
    prev = day - dt.timedelta(days=1)
    if not london_bst(prev) and prev == london_last_bizday(prev.year, prev.month):
        out = [dict(l, entry="00:00", judge="01:00", next=False, _ldn=prev) for l in ME_LEGS]
    # v1.40: 値決めの直後(ロンドン 16:00 → 17:00)。夏時間 = 最終営業日の翌日 00:00 建て(判定 01:00)、冬時間 = 翌日 01:00 建て(判定 02:00)
    if prev == london_last_bizday(prev.year, prev.month):
        e, j = ("00:00", "01:00") if london_bst(prev) else ("01:00", "02:00")
        out = out + [dict(l, entry=e, judge=j, next=False, _ldn=prev) for l in MP_LEGS]
    return out
def due_legs(day, ignore_holiday=False):
    return [l for l in MENU if is_due_today(l, day, ignore_holiday)] + month_end_legs(day)

SPX_URL = "https://query1.finance.yahoo.com/v8/finance/chart/%5EGSPC?range=3mo&interval=1d"
def fetch_spx_daily(timeout=12):
    """S&P500 の日足を [(米国の日付, 終値)] で返す。"""
    req = urllib.request.Request(SPX_URL, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=timeout) as r: res = json.loads(r.read().decode("utf-8", "replace"))["chart"]["result"][0]
    return [(dt.datetime.fromtimestamp(t, UTC).date(), c) for t, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]) if c is not None]
def spx_mtd_state(bars, ldn):
    """日足とロンドンの最終営業日から {ref, base, mtd_pct, up}。ref = ldn より前の同じ月の最後の終値、base = 前月の最後の終値(当日の途中の値は使わない)。"""
    cur = [(d, c) for d, c in bars if d < ldn and (d.year, d.month) == (ldn.year, ldn.month)]
    prv = [(d, c) for d, c in bars if d < dt.date(ldn.year, ldn.month, 1)]
    if not cur or not prv: raise ValueError("S&P500 の日足が足りない")
    (rd, rc), (bd, bc) = max(cur), max(prv)
    if (ldn - rd).days > 5 or (dt.date(ldn.year, ldn.month, 1) - bd).days > 7: raise ValueError("S&P500 の日足が古い")
    mtd = rc / bc - 1
    return {"ref": str(rd), "base": str(bd), "mtd_pct": round(mtd * 100, 2), "up": mtd > 0}

def legs_for_slot(now_jst, window_min=5, ignore_holiday=False):
    """今から window_min 分以内に定刻が来る(または定刻から 3 分以内の)脚。日付をまたぐ定刻(23:58 起動→00:00 建て)は翌日の脚として拾う。
    返す脚には "_day"(建てる日)が付く(同じ時間帯の脚は同じ日)。"""
    out = []
    for day in (now_jst.date(), now_jst.date() + dt.timedelta(days=1)):
        for leg in due_legs(day, ignore_holiday):
            t = jst(day, leg["entry"]); d = (t - now_jst).total_seconds()
            if -180 <= d <= window_min * 60: out.append(dict(leg, _day=day))
    return out

SHADOW_DEMO = True; SHADOW_STAKE = 1000   # v1.23(追補119): 実口座で買えた脚と同じ商品を、後からお試し口座でも 1,000 円だけ買う(判定レート・建てレートを実口座と突き合わせるため)
# v1.35(追補199 Q084・200、ユーザー決定 2026-12-04「進めて」): 仲値のスプレッド型(2.0 倍)の「不利の幅」を実測する。記録のみ。
#   お試し口座で同じ商品(HIGH/LOW)を買った直後に、同じ通貨・同じ満期のスプレッド型 LOW も 1,000 円買う。HIGH/LOW の権利行使価格 = その時点の現在値なので、
#   2 本の権利行使価格の差がずれ(pip)になる(1.2 秒の間の値動きは 10〜15 本の平均でならす)。ずれが 0.4 pip 以下なら切り替えを提案する(損益が逆転するのは約 0.65 pip)。
SPREAD_SHADOW = True
# v1.39(追補210、ユーザー決定 2026-12-05「進めて」): 2 本を買う間(約 1.2 秒)の値動きが、ずれの測定に片寄りとして乗る(下げている最中は「後に買った方」の権利行使価格が低く出る)。
#   買う順番を通貨ごと・日ごとに入れ替えて、平均で打ち消す。お試し口座だけ。記録に順番(order)を残す。
def spread_first(day, idx): return (day.toordinal() + idx) % 2 == 1
def spread_name(contract): return contract.replace("|HIGHLOW|", "|SPREAD|") if "|HIGHLOW|" in contract else None
def shadow_amount(rec, leg=None):
    """実口座で買えた脚の、お試し口座での額。DEMO_V147 なら v1.47 の額(100 円単位、上限 MAX_STAKE)、そうでなければ 1,000 円。"""
    if not DEMO_V147: return SHADOW_STAKE
    try: return int(min(MAX_STAKE, max(1000, round(float(rec["stake"]) / float(rec.get("dd_mult") or 1.0) * DEMO_STAKE_SCALE / real_scale(leg) / 100) * 100)))
    except Exception: return SHADOW_STAKE
def run_shadow(out_dir, log, now_jst, ids):
    """実口座の発注がすべて終わった後に呼ぶ。失敗しても何もしない(実口座の発注には影響しない)。再試行なし・1 脚 1 回。"""
    k = key_for("demo")
    if not k or not key_matches_account("demo", k): return 0
    legs = [l for l in legs_for_slot(now_jst) if l["id"] in (ids or ())]
    if not legs: return 0
    day = legs[0]["_day"]; diag = os.path.join(out_dir, "_diag"); sh_path = os.path.join(diag, "live_shadow.json")
    try: done = json.load(open(os.path.join(diag, "live_state.json"), encoding="utf-8")).get(str(day), {})
    except Exception: return 0
    try: sh = json.load(open(sh_path, encoding="utf-8"))
    except Exception: sh = {}
    got = sh.get(str(day), {}); base, _ = HOSTS["demo"]; n = 0
    hdr = ["date", "strategy_id", "pair", "direction", "payout_actual", "stake", "trade_id", "strike", "contract", "note"]
    nk_ids = [x["id"] for x in legs_for_slot(now_jst) if x.get("gotobi")]
    for l in legs:
        rec = done.get(l["id"]) or {}
        if l["id"] in got or not rec.get("stake") or not rec.get("exp") or not rec.get("contract"): continue
        sp = spread_name(rec["contract"]) if (SPREAD_SHADOW and l.get("gotobi")) else None
        if sp and (l["id"] + "_SP") in got: sp = None
        first = bool(sp) and spread_first(day, nk_ids.index(l["id"]) if l["id"] in nk_ids else 0); sp_res = None   # v1.39: 買う順番を通貨ごと・日ごとに入れ替える
        def buy_sp():
            try: st2, r2 = rest(base, "/trading/buy", k, buy_body(sp, rec["exp"], SHADOW_STAKE), timeout=10); return st2, (r2 or {})
            except Exception as e: log.write("error", "shadow_spread " + repr(e)[:200]); return None
        if first: sp_res = buy_sp(); time.sleep(FAST_GAP)
        amt = shadow_amount(rec, l)   # v1.49: お試し口座は v1.47 の額(実口座の額 ÷ 落ち込みの倍率 × 2.67 ÷ 2.23)
        st, resp = rest(base, "/trading/buy", k, buy_body(rec["contract"], rec["exp"], amt), timeout=10); resp = resp or {}
        if resp.get("status") != "success" and amt != SHADOW_STAKE and not (set(err_codes(resp)) & TRANSIENT_CODES):   # 残高不足などで通らなければ 1,000 円で記録だけ残す
            log.write("shadow_fallback", {"leg": l["id"], "amount": amt, "codes": err_codes(resp)}); time.sleep(FAST_GAP); amt = SHADOW_STAKE
            st, resp = rest(base, "/trading/buy", k, buy_body(rec["contract"], rec["exp"], amt), timeout=10); resp = resp or {}
        d = resp.get("data") or {}; op = d.get("order_properties") or {}; ok = resp.get("status") == "success"
        log.write("shadow", {"leg": l["id"], "http": st, "real_trade": rec.get("trade"), "real_strike": rec.get("strike"), "demo_trade": d.get("trade"), "demo_strike": op.get("strike"), "codes": err_codes(resp), "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3]})
        got[l["id"]] = {"trade": str(d.get("trade")) if ok else "", "strike": op.get("strike"), "real_trade": rec.get("trade")}
        append_csv(os.path.join(out_dir, "live_entries_demo.csv"), hdr, [str(day), l["id"], l["pair"], rec["contract"].rsplit("|", 1)[-1], rec.get("payout"), amt if ok else 0, d.get("trade") if ok else "", op.get("strike") if ok else "", rec["contract"], f"shadow(実口座 trade {rec.get('trade')})" + ("" if ok else " 拒否 " + str(err_codes(resp)))])
        n += ok; sh[str(day)] = got; json.dump(sh, open(sh_path, "w", encoding="utf-8"), ensure_ascii=False); time.sleep(FAST_GAP)
        if sp and not first: sp_res = buy_sp()
        if sp and sp_res:   # v1.35: スプレッド型の記録(お試し口座だけ。失敗しても続ける)
            try:
                st2, r2 = sp_res
                d2 = r2.get("data") or {}; op2 = d2.get("order_properties") or {}; ok2 = r2.get("status") == "success"
                pip = 0.01 if l["pair"].endswith("JPY") else 0.0001
                try: gap = round((float(op.get("strike")) - float(op2.get("strike"))) / pip, 2) if ok and ok2 else None   # LOW: スプレッド型の権利行使価格は現在値より下 → 正の値が不利の幅
                except Exception: gap = None
                log.write("shadow_spread", {"leg": l["id"], "http": st2, "contract": sp, "hl_strike": op.get("strike") if ok else None, "sp_strike": op2.get("strike"), "gap_pip": gap, "order": "SP→HL" if first else "HL→SP", "demo_trade": d2.get("trade"), "payout": d2.get("payout_multiplier") or op2.get("payout_multiplier"), "codes": err_codes(r2), "data": d2, "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3]})
                got[l["id"] + "_SP"] = {"trade": str(d2.get("trade")) if ok2 else "", "strike": op2.get("strike"), "gap_pip": gap}
                append_csv(os.path.join(out_dir, "live_entries_demo.csv"), hdr, [str(day), l["id"] + "_SP", l["pair"], sp.rsplit("|", 1)[-1], 2.0, SHADOW_STAKE if ok2 else 0, d2.get("trade") if ok2 else "", op2.get("strike") if ok2 else "", sp, f"スプレッド型の記録(ずれ {gap} pip)" + ("" if ok2 else " 拒否 " + str(err_codes(r2)))])
                try: append_csv(os.path.join(out_dir, "nk_spread_log.csv"), ["date", "leg", "hl_strike", "sp_strike", "gap_pip", "demo_trade", "ok", "order"], [str(day), l["id"], op.get("strike") if ok else "", op2.get("strike") if ok2 else "", gap if gap is not None else "", d2.get("trade") if ok2 else "", ok2, "SP_HL" if first else "HL_SP"])
                except Exception as e: log.write("error", repr(e))
                sh[str(day)] = got; json.dump(sh, open(sh_path, "w", encoding="utf-8"), ensure_ascii=False)
            except Exception as e: log.write("error", "shadow_spread " + repr(e)[:200])
            time.sleep(FAST_GAP)
    log.say("お試し口座の突き合わせ用の購入:", n, "本")
    return n

# ---- v1.42(追補225、ユーザー決定 2026-12-06「進めて」): お試し口座だけで買う脚(各 1,000 円)。実口座の発注は変えない ----
# 目的: 期間別の最適版(10 年・5 年・3 年・1 年)を、同じお試し口座の記録に配分を掛けて比べる(research/version_scores.py)。
#   (a) 未採用の候補: EURJPY・NZDJPY 02:00 HIGH、USDCHF 05:00 HIGH(条件は付けずに買い、直前 4 時間の騰落を note に残す)、仲値の AUDJPY LOW、
#       仲値の直前 09:40 → 09:55 HIGH(3 通貨)、水曜 07:00 HIGH(円クロス 6 通貨)。
#   (b) 実口座が条件で見送った脚(USDJPY が下げていない日・EURAUD・仲値の見送り・月末の直後の 2.5% 以下)を、同じ向きで買う(id の末尾に _SK)。
# 実口座の発注とお試し口座の突き合わせ(run_shadow)より後ではなく、実口座の発注の直後に走る。失敗しても何もしない。1 脚 1 回・再試行なし。
DEMO_EXTRA = True; DEMO_EXTRA_STAKE = 1000
def _dl(i, pair, sel, entry, judge, nxt, wds, kind, **kw): return dict(id=i, pair=pair, sel=sel, entry=entry, judge=judge, next=nxt, stake=0, wds=wds, months=None, kind=kind, demo_only=True, **kw)
DEMO_LEGS = [_dl("EURJPY_02D", "EURJPY", "HIGH", "02:00", "06:00", False, [1,2,3,4], "23H", cond4h=True), _dl("NZDJPY_02D", "NZDJPY", "HIGH", "02:00", "06:00", False, [1,2,3,4], "23H", cond4h=True),
             _dl("USDCHF_05D", "USDCHF", "HIGH", "05:00", "06:00", False, [1,2,3,4], "23H", cond4h=True), _dl("AUDJPY_NKD", "AUDJPY", "LOW", "09:55", "10:05", False, [0,1,2,3,4], "15M", gotobi=True)]
DEMO_LEGS += [_dl(f"{p}_NPD", p, "HIGH", "09:40", "09:55", False, [0,1,2,3,4], "15M", gotobi=True) for p in ("USDJPY", "EURJPY", "GBPJPY")]
DEMO_LEGS += [_dl(f"{p}_W7D", p, "HIGH", "07:00", "06:00", True, [2], "23H") for p in ("USDJPY", "EURJPY", "GBPJPY", "AUDJPY", "CHFJPY", "CADJPY")]
# v1.53(追補299 Q154・ユーザー決定 2026-12-15「木曜08:00の記録を進めて」): 木曜 08:00 → 08:15 の 15M LOW(冬だけ・お試し口座だけ・各 1,000 円)。
#   NY 水曜 17:00 の日替わりの後の値下がりが、業者の開始値と判定値で実際に取れるかを記録で確かめる。EURJPY は金利差 2pp 未満の対照。実口座の発注は変えない。
DEMO_LEGS += [dict(_dl(f"{p}_R8D", p, "LOW", "08:00", "08:15", False, [3], "15M"), months=[11, 12, 1, 2, 3]) for p in ("USDJPY", "GBPJPY", "EURJPY")]
# v1.56(追補314 Q157・ユーザー決定 2026-12-16「進めて」): 月曜 16:00 → 火曜 06:00 の EURJPY HIGH(23H・お試し口座だけ・1,000 円)。
#   プロップ側で値幅が小さく却下された形(東京の時間を過ぎてから上がる)。15 年の買値で 57.6%。この時刻に 23H が買えるか・倍率が 1.95 かを記録で確かめる。
#   USDJPY・GBPJPY は不合格だったが対照として同じ形で記録する。実口座の発注は変えない。起動は既存の月曜 15:58 のタスク。
DEMO_LEGS += [_dl(f"{p}_M16D", p, "HIGH", "16:00", "06:00", True, [0], "23H", skip_jp_holiday=True) for p in ("EURJPY", "USDJPY", "GBPJPY")]   # 日本の祝日の月曜は見送り(追補315 Q160: 48.5% 対 59.0%)
# v1.58(追補322 Q163・ユーザー決定 2026-12-17「進めて」): 月曜 10:00 → 11:00 の AUDUSD HIGH(1H・お試し口座だけ・1,000 円)。
#   総当たりを 2012〜2019 で見つけ 2020〜2026 で答え合わせして両方を通った 1 本(58.5% → 58.8%)。10:00 だけの山で仕組みの説明は無いので、
#   その時刻に 1H の商品があるか・倍率・約定を記録で確かめるだけ。実口座の発注は変えない。起動は既存の月曜 09:58 のタスク。
DEMO_LEGS += [_dl("AUDUSD_M10D", "AUDUSD", "HIGH", "10:00", "11:00", False, [0], "1H", skip_jp_holiday=False)]
# v1.60 でお試し口座に足した EURJPY・GBPJPY の夜の 5 本は、v1.61 で実口座に入れたので外した(条件で見送った日は _SK が同じ向きで記録する)。
SKIP_MIRROR_EXCLUDE = ("契約なし", "buy 拒否", "日次ベット上限", "倍率 ", "定刻 +")
def demo_legs_for_slot(now_jst, window_min=5):
    out = []
    for day in (now_jst.date(), now_jst.date() + dt.timedelta(days=1)):
        for leg in DEMO_LEGS:
            if not is_due_today(leg, day): continue
            d = (jst(day, leg["entry"]) - now_jst).total_seconds()
            if -180 <= d <= window_min * 60: out.append(dict(leg, _day=day))
    return out
V147_AJ_OTHER = 0.75   # v1.47 までの AUDJPY 02:00: 下げていない日は ×0.75
def demo_extra_amount(leg):
    """お試し口座だけの脚の額。v1.47 で実口座が買っていた「AUDJPY 02:00 の下げていない日」(AUDJPY_02_SK)だけ v1.47 の額、他は 1,000 円。"""
    if DEMO_V147 and leg["id"] == AJ_LEG + "_SK" and str(leg.get("_why", "")).startswith("AUDJPY 02:00"):
        return int(round(leg["stake"] * DEMO_STAKE_SCALE * GRP_MULT.get(AJ_LEG, 1.0) * V147_AJ_OTHER / 100) * 100)
    return DEMO_EXTRA_STAKE
def run_demo_extra(out_dir, log, now_jst):
    k = key_for("demo")
    if not DEMO_EXTRA or not k or not key_matches_account("demo", k): return 0
    legs = demo_legs_for_slot(now_jst); diag = os.path.join(out_dir, "_diag"); os.makedirs(diag, exist_ok=True)
    try: state = json.load(open(os.path.join(diag, "live_state.json"), encoding="utf-8"))
    except Exception: state = {}
    for l in legs_for_slot(now_jst):   # (b) 実口座が条件で見送った脚
        rec = state.get(str(l["_day"]), {}).get(l["id"]); note = (rec or {}).get("note") or ""
        if rec and not rec.get("stake") and l.get("sel") and note and not note.startswith(SKIP_MIRROR_EXCLUDE): legs.append(dict(l, id=l["id"] + "_SK", demo_only=True, _why=note[:60]))
    ex_path = os.path.join(diag, "live_demo_extra.json")
    try: ex = json.load(open(ex_path, encoding="utf-8"))
    except Exception: ex = {}
    legs = [l for l in legs if l["id"] not in ex.get(str(l["_day"]), {})]
    if not legs: return 0
    base, wss = HOSTS["demo"]; fast = any(l["kind"] == "15M" for l in legs); entry0 = max(jst(l["_day"], l["entry"]) for l in legs)
    sleep_until(entry0 + dt.timedelta(seconds=-2 if fast else 12))
    frames = []
    for scan_try in range(SCAN_RETRIES + 1):   # v1.45: 通信の失敗は 2 秒おいて取り直す(12/8 02:00 は実口座と同時にここも失敗した)
        try: frames = asyncio.run(scan_contracts(wss, k, SCAN_SECS, lambda fr: all(pick_contract(fr, l, l["_day"]) for l in legs))); break
        except Exception as e:
            log.write("error", "demo_extra scan " + repr(e)[:200])
            if scan_try < SCAN_RETRIES: time.sleep(2)
    hdr = ["date", "strategy_id", "pair", "direction", "payout_actual", "stake", "trade_id", "strike", "contract", "note"]; n = 0
    lock_dir = os.path.join(diag, "locks"); os.makedirs(lock_dir, exist_ok=True)
    for l in legs:
        try:   # v1.47: 脚ごとの印のファイルを「無ければ作る」。作れなければ別の起動が先に取っている → 飛ばす(12/9 の USDJPY_00_SK が 2 行になった)
            os.close(os.open(os.path.join(lock_dir, f"demo_extra_{l['_day']}_{l['id']}.lock"), os.O_CREAT | os.O_EXCL | os.O_WRONLY))
        except FileExistsError: continue
        except Exception as e: log.write("error", "demo_extra lock " + repr(e)[:120])
        day = l["_day"]; c = pick_contract(frames, l, day); note = "demo_only" + (f"(実口座は見送り: {l['_why']})" if l.get("_why") else "")
        if l.get("cond4h"):   # 直前 4 時間の騰落(記録のみ。買うかどうかには使わない)
            try: st4 = ny_state(fetch_hourly(l["pair"], timeout=6), jst(day, l["entry"]).astimezone(UTC).replace(tzinfo=None)); note += f" down4h={int(bool(st4.get('down')))} ret_bp={st4.get('ret_bp')}"
            except Exception as e: note += " down4h=na"
        if not c:
            log.write("demo_extra", {"leg": l["id"], "skip": "契約なし"}); append_csv(os.path.join(out_dir, "live_entries_demo.csv"), hdr, [str(day), l["id"], l["pair"], l["sel"], "", 0, "", "", "", note + " 契約なし"])
            ex.setdefault(str(day), {})[l["id"]] = {"trade": "", "note": "契約なし"}; json.dump(ex, open(ex_path, "w", encoding="utf-8"), ensure_ascii=False); continue
        amt = demo_extra_amount(l)   # v1.49: AUDJPY 02:00 の下げていない日は v1.47 の額(お試し口座 = v1.47 の形)。他は 1,000 円
        st, resp = rest(base, "/trading/buy", k, buy_body(c["name"], c["expiration_time"], amt), timeout=10); resp = resp or {}
        if resp.get("status") != "success" and amt != DEMO_EXTRA_STAKE and not (set(err_codes(resp)) & TRANSIENT_CODES):
            time.sleep(FAST_GAP); amt = DEMO_EXTRA_STAKE; st, resp = rest(base, "/trading/buy", k, buy_body(c["name"], c["expiration_time"], amt), timeout=10); resp = resp or {}
        d = resp.get("data") or {}; op = d.get("order_properties") or {}; ok = resp.get("status") == "success"
        log.write("demo_extra", {"leg": l["id"], "amount": amt, "http": st, "contract": c["name"], "demo_trade": d.get("trade"), "strike": op.get("strike"), "codes": err_codes(resp), "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3]})
        append_csv(os.path.join(out_dir, "live_entries_demo.csv"), hdr, [str(day), l["id"], l["pair"], l["sel"], c["payout"], amt if ok else 0, d.get("trade") if ok else "", op.get("strike") if ok else "", c["name"], note + ("" if ok else " 拒否 " + str(err_codes(resp)))])
        ex.setdefault(str(day), {})[l["id"]] = {"trade": str(d.get("trade")) if ok else "", "strike": op.get("strike")}; json.dump(ex, open(ex_path, "w", encoding="utf-8"), ensure_ascii=False)
        n += ok; time.sleep(FAST_GAP)
    log.say("お試し口座だけの脚:", n, "本"); return n

def stake_for(leg, payout, day=None):
    """倍率規則: 下限未満は 0(見送り)、BOOST 以上は 1.5 倍(上限 MAX_STAKE)。v1.7: 仲値脚はゴトー日の種類で ×1.5/×0.75(100 円単位に丸め)。"""
    try: p = float(payout)
    except (TypeError, ValueError): return 0
    if p < MIN_PAYOUT[leg["kind"]]: return 0
    s = base_stake(leg) * (BOOST_MULT if p >= BOOST_PAYOUT else 1.0)
    if day is not None: s = round(s * gotobi_mult(leg, day) / 100) * 100
    return int(min(MAX_STAKE, s))

def pick_contract(frames, leg, day):
    """contracts フレーム列から、銘柄・HIGH/LOW・判定時刻(UTC)が一致する Open の HIGHLOW 契約を選ぶ。期間ラベルは問わない。
    15M 脚は定刻前に先読みするため、開場前の status(Unknown 等)も許す(Closed/Expired だけ除く)。"""
    want = judge_utc(leg, day); best = None; fast = leg["kind"] == "15M"
    for fr in frames:
        if fr.get("type") != "update": continue
        c = contract_json(fr.get("values")) or {}
        name = c.get("name") or str(fr.get("key", "")).split("|20")[0]; parts = name.split("|")
        if len(parts) < 5 or parts[0] != leg["pair"] or parts[1] != "FE" or parts[3] != "HIGHLOW" or parts[4] != leg["sel"]: continue
        if fast:
            if str(c.get("status", "Open")) in ("Closed", "Expired", "Settled", "Cancelled"): continue
        elif c.get("status", "Open") not in ("Open", "Opened"): continue
        try: t = dt.datetime.fromisoformat(str(c.get("expiration_time")).replace("Z", "+00:00"))
        except Exception: continue
        if abs((t - want).total_seconds()) <= 60:
            best = {"name": name, "expiration_time": c.get("expiration_time"), "payout": c.get("payout_multiplier"), "cutoff": c.get("cutoff_time")}
    return best

def buy_body(name, expiration_time, amount):
    return {"contract": name, "amount": int(amount), "order_type": "market", "order_properties": {"expiration_time": expiration_time}}

async def scan_contracts(wss, key, secs, done=None):
    """contracts ストリームを secs 秒購読。done(frames) が True を返したらその時点で打ち切る(v1.6a: 15M 脚は目的の契約が出た瞬間に発注へ進む)。"""
    import websockets
    hdr = {"Authorization": "Bearer " + key}; frames = []
    try: conn = websockets.connect(wss, additional_headers=hdr, open_timeout=20, ping_interval=20, max_size=None)
    except TypeError: conn = websockets.connect(wss, extra_headers=hdr, open_timeout=20, ping_interval=20, max_size=None)
    async with conn as ws:
        first = json.loads(await asyncio.wait_for(ws.recv(), 30)); frames.append(first)
        if first.get("type") != "ready": return frames
        await ws.send(json.dumps({"type": "subscribe", "reqId": "1", "stream": "contracts"}))
        t_end = time.time() + secs
        while time.time() < t_end:
            try: raw = await asyncio.wait_for(ws.recv(), max(1, t_end - time.time()))
            except asyncio.TimeoutError: break
            try: frames.append(json.loads(raw))
            except ValueError: continue
            if done is not None and done(frames): break
    return frames

def keep_awake():
    """実行中は Windows をスリープさせない(ES_CONTINUOUS | ES_SYSTEM_REQUIRED)。"""
    if os.name != "nt": return
    try:
        import ctypes; ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)
    except Exception: pass

class Log:
    def __init__(self, path): self.path = path; os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    def write(self, kind, obj):
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps({"recv_utc": dt.datetime.now(UTC).isoformat(), "kind": kind, "frame": obj}, ensure_ascii=False) + "\n")
    def say(self, *a): print(dt.datetime.now(JST).strftime("%m/%d %H:%M:%S"), *a, flush=True)

def append_csv(path, header, row):
    new = not os.path.exists(path)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if new: w.writerow(header)
        w.writerow(row)

# v1.6 (追補37・ユーザー裁定 B): 実口座に切り替えても、未検証の脚はお試し口座に残す。既定は月曜 07:00 の 3 本(11/9 の再試行経路の確認待ち)と仲値 3 本(11/5・11/10・11/13 のデモ検証待ち)。
# to_config.json の "demo_legs": [...] で上書き([] なら全脚が実口座)。検証が済んだ脚から外す。
DEMO_LEGS_DEFAULT = []   # v1.13 (追補65・ユーザー「試運転後は本番に」): 仲値 5 本は 11/10・11/13 の v1.9 経路で 10/10 本が 09:55:01〜08 に約定・行使価格も市場と整合 → 実口座へ。全脚が実口座(お試しに戻す脚は to_config.json の demo_legs に書く)

# ---- v1.49 (追補266〜271): 落ち込みで半分にする決まり ----
# 実口座の「等倍に直した損益」の累計が最高値から DD_HALF_AT 円を超えて下がったら、実口座の全部の脚を DD_MULT 倍にする。落ち込みが DD_RESTORE_AT 円以内に戻ったら元に戻す。
# 15 年(合格の 10 本): 境目を 10〜35 万円(等倍 1.0 のとき)のどこに置いても、月平均 ÷ 最大の落ち込みが 3 期間とも改善。止める(0 倍)より半分のほうが安定。27.2 万 = 20 万 × 1.36。
# 損益は --settle が取り込む実口座の取引履歴から数える(半分で買った取引は等倍に直す)。DD_START より前に建てた取引は数えない。状態は _diag/dd_rule.json。
DD_RULE = True; DD_HALF_AT = 163200; DD_RESTORE_AT = 81600; DD_MULT = 0.5
DD_START = "2026-12-09T15:00:00"   # v1.50: 日本時間 12/10 00:00(UTC)。v1.49 は UTC の日付で比べていて、12/10 の 02:00・05:00 JST 建て(UTC では 12/9)を数えなかった
DD_STATE_VER = 3                    # 状態の版。違えば累計と「数えた取引」を作り直す(掛けた倍率の記録は残す。取引履歴は直近 3 日ぶんを読み直す)
DD_V2_SCALE_FROM = 2.23; DD_V2_SCALE_TO = 1.34   # v1.54: 状態の版 2(50 万円版)→ 3(30 万円版)の換算
# ---- v1.62(追補365・ユーザー決定 2026-12-22「年始は50版で」「1/4までにマージ」): 決めた日時から 50 万円版に戻す(v1.65 で取りやめた。すぐ下を参照) ----
# マージの日に関係なく、V50_FROM(年始の最初の発注の前。週末で持ち高の無い時刻)を過ぎた起動から、全体の倍率 1.34 → 2.23、半分にする線 163,200 → 272,000 円、
# 戻す線 81,600 → 136,000 円に切り替える。脚・条件・強弱は変えない。落ち込みの累計と最高値は 2.23 / 1.34 倍に直して引き継ぐ(状態の版 3 → 4)。
# 15 年の計算(v1.61 の形・決まり込み)は 30 万円版の 1.66 倍: 最大の落ち込み 約 56 万円(幅 40〜70 万円)。お試し口座の額は変えない。それまでは今の 30 万円版のまま。
# ---- v1.65(追補455・ユーザー決定 2027-01-02「おすすめで」): 上の切り替えを取りやめ、30 万円版のまま ----
# V50_ON を False にした(仕組みと数字は残す。理由は追補454・455)。全体の倍率 1.34、半分にする線 163,200 円、戻す線 81,600 円、仲値の額、お試し口座の額のどれも変えない。
# 1/2 正午からこの版が入るまでの起動(v1.64)は 50 万円版の数字で動くので、その間に保存された落ち込みの状態(版 4)は、dd_load が 1.34 / 2.23 倍に直して引き継ぐ(版 4 → 3)。
# 入れるのは 1/4 23:58 の起動より前(余裕を見て 22:00 まで)。過ぎたら、夜の発注の前から朝の取り込みまで(23:40〜翌 06:45)を避ける。50 万円版の額で買った夜の脚が未判定のうちにこの版に替わり、同じ通貨の次の脚(同じ商品・
# 同じ判定時刻)を買うと、倍率の控えが上書きされ、その夜の分だけ累計がずれる。50 万円版の間に取り込みまで済んだ仲値の分も、4 割小さく数える(どちらも追補455)。
# 上げ直す時は、V50_FROM を決め直して版を上げる(V50_ON を True に戻すだけだと、次の起動からすぐ 50 万円版になる)。
V50_ON = False; V50_FROM = "2027-01-02T12:00:00+09:00"; V50_SCALE = 2.23; V50_HALF_AT = 272000; V50_RESTORE_AT = 136000; V50_DD_VER = 4; V30_SCALE = 1.34; V30_DD_VER = 3
def apply_schedule(now=None):
    """決めた日時を過ぎていれば 50 万円版の数字に切り替える(起動ごとに 1 回、main の最初で呼ぶ)。切り替えたら True。"""
    global STAKE_SCALE, DD_HALF_AT, DD_RESTORE_AT, DD_STATE_VER, NK_SCALE
    now = now or dt.datetime.now(JST)
    if not (V50_ON and now >= dt.datetime.fromisoformat(V50_FROM)): return False
    STAKE_SCALE, DD_HALF_AT, DD_RESTORE_AT, DD_STATE_VER = V50_SCALE, V50_HALF_AT, V50_RESTORE_AT, V50_DD_VER; NK_SCALE = V30_SCALE if NK_HOLD else None; return True
BALANCE_RETRIES = 2; BALANCE_RETRY_SECS = 4
def dd_path(out_dir): return os.path.join(out_dir, "_diag", "dd_rule.json")
def dd_load(out_dir):
    try: st = json.load(open(dd_path(out_dir), encoding="utf-8"))
    except Exception: st = {}
    st = st if isinstance(st, dict) else {}
    if st.get("ver") == 2:   # v1.54: 50 万円版(2.23)の累計を 30 万円版(1.34)の大きさに直して引き継ぐ。まだ判定されていない 2.23 の取引も、取り込む時に同じ割合で直す
        k = DD_V2_SCALE_TO / DD_V2_SCALE_FROM
        st = dict(st, ver=DD_STATE_VER, cum=float(st.get("cum") or 0) * k, peak=float(st.get("peak") or 0) * k, mults={a: float(b or 1.0) / k for a, b in (st.get("mults") or {}).items()})
        dd = st["peak"] - st["cum"]; st["half"] = True if dd > DD_HALF_AT else False if dd <= DD_RESTORE_AT else bool(st.get("half"))
    if st.get("ver") == V30_DD_VER and DD_STATE_VER == V50_DD_VER:   # v1.62: 30 万円版(1.34)の累計を 50 万円版(2.23)の大きさに直して引き継ぐ。切り替え前に買って未判定の取引も、取り込む時に同じ割合で直す
        k = V50_SCALE / V30_SCALE
        st = dict(st, ver=DD_STATE_VER, cum=float(st.get("cum") or 0) * k, peak=float(st.get("peak") or 0) * k, mults={a: float(b or 1.0) / k for a, b in (st.get("mults") or {}).items()})
        dd = st["peak"] - st["cum"]; st["half"] = True if dd > DD_HALF_AT else False if dd <= DD_RESTORE_AT else bool(st.get("half"))
    if st.get("ver") == V50_DD_VER and DD_STATE_VER == V30_DD_VER:   # v1.65: 切り替えを取りやめた。50 万円版(2.23)の大きさで保存された累計を 30 万円版(1.34)の大きさに戻して引き継ぐ
        k = V30_SCALE / V50_SCALE; since = dt.datetime.fromisoformat(V50_FROM).astimezone(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M")
        held = lambda a: NK_HOLD and "|15M|" in a and a.rsplit("@", 1)[-1] >= since   # 切り替えの後に買った仲値は、v1.63 の据え置きで 30 万円版の額のままだった → 倍率を直さない
        st = dict(st, ver=DD_STATE_VER, cum=float(st.get("cum") or 0) * k, peak=float(st.get("peak") or 0) * k, mults={a: float(b or 1.0) / (1.0 if held(a) else k) for a, b in (st.get("mults") or {}).items()})
        dd = st["peak"] - st["cum"]; st["half"] = True if dd > DD_HALF_AT else False if dd <= DD_RESTORE_AT else bool(st.get("half"))
    if st.get("ver") != DD_STATE_VER: st = {"mults": st.get("mults") or {}}
    return dict({"ver": DD_STATE_VER, "cum": 0.0, "peak": 0.0, "half": False, "mults": {}, "seen": []}, **st)
def dd_save(out_dir, st):
    os.makedirs(os.path.dirname(dd_path(out_dir)), exist_ok=True); json.dump(st, open(dd_path(out_dir), "w", encoding="utf-8"), ensure_ascii=False)
def dd_mult(out_dir): return DD_MULT if (DD_RULE and dd_load(out_dir).get("half")) else 1.0
def dd_key(contract, exp): return f"{contract}@{str(exp)[:16]}"
def dd_note_trade(out_dir, contract, exp, mult):
    """買えた取引に掛けていた倍率を覚える(取引履歴の id と発注の id は別なので、商品名 + 判定時刻で引く)。"""
    st = dd_load(out_dir); st["mults"][dd_key(contract, exp)] = mult
    if len(st["mults"]) > 400: st["mults"] = dict(list(st["mults"].items())[-300:])
    dd_save(out_dir, st)
def dd_step(st, pnl_full):
    st["cum"] += pnl_full; st["peak"] = max(st["peak"], st["cum"]); dd = st["peak"] - st["cum"]
    if dd > DD_HALF_AT: st["half"] = True
    elif dd <= DD_RESTORE_AT: st["half"] = False
    return dd
def dd_update(out_dir, rows, log):
    """--settle で呼ぶ。実口座の確定した取引を判定の順に読み、等倍に直した損益で状態を進める。"""
    st = dd_load(out_dir); seen = set(st["seen"]); n = 0; was = st["half"]
    for r in sorted(rows, key=lambda r: str(r.get("expiration_time"))):
        tid = str(r.get("trade_action_id"))
        if tid in seen or r.get("status") not in ("Closed", "closed"): continue
        seen.add(tid)
        if str(r.get("start_time") or "")[:19] < DD_START: continue
        try: amt = float(r.get("amount") or 0); inc = float(r.get("income") or 0)
        except (TypeError, ValueError): continue
        m = float(st["mults"].get(dd_key(r.get("contract"), r.get("expiration_time")), 1.0) or 1.0); dd_step(st, (inc - amt) / m); n += 1
    st["seen"] = sorted(seen)[-2000:]; dd_save(out_dir, st)
    info = {"new": n, "cum": round(st["cum"]), "peak": round(st["peak"]), "dd": round(st["peak"] - st["cum"]), "half": st["half"]}
    log.write("dd_rule", info); log.say("落ち込みの決まり:", info, "(半分に切り替え)" if st["half"] and not was else "(元に戻す)" if was and not st["half"] else "")
    return st

# v1.48: 15 年の答え合わせで不合格だった脚。to_config.json の内容にかかわらず、お試し口座で発注する(記録は続ける。実口座に戻すのは版を上げて行う)
DEMO_LEGS_FORCED = ("EURJPY_N6", "AUDJPY_N6", "NZDJPY_N6", "EURGBP_N6L")

def load_config():
    cfg = {}
    try: cfg = json.load(open(os.path.join(HERE, "to_config.json"), encoding="utf-8-sig"))   # v1.3a: to_setup.ps1(PS 5.1 の Set-Content UTF8)は BOM 付きで書く。utf-8 だと読めず黙ってお試しに戻っていた
    except Exception: pass
    return cfg if isinstance(cfg, dict) else {}

def load_account(out_dir):
    """to_config.json の live_real が true かつ THEOPTION_API_KEY_REAL が有るときだけ実口座。それ以外はお試し。"""
    cfg = load_config()
    if cfg.get("live_real") is True and os.environ.get("THEOPTION_API_KEY_REAL", "").strip():
        return "real", os.environ["THEOPTION_API_KEY_REAL"].strip()
    return "demo", os.environ.get("THEOPTION_API_KEY", "").strip()

def demo_leg_ids(cfg=None):
    cfg = load_config() if cfg is None else cfg
    v = cfg.get("demo_legs")
    return (set(v) if isinstance(v, list) else set(DEMO_LEGS_DEFAULT)) | set(DEMO_LEGS_FORCED)

def account_for_leg(leg, base_account, cfg=None):
    """実口座が有効でも demo_legs に入っている脚はお試し口座で発注する(脚別口座)。"""
    return "demo" if base_account == "real" and leg["id"] in demo_leg_ids(cfg) else base_account

def key_for(account):
    return os.environ.get("THEOPTION_API_KEY_REAL" if account == "real" else "THEOPTION_API_KEY", "").strip()

def key_matches_account(account, key):
    iss = jwt_iss(key)
    return (iss == "TheOptionDemo") if account == "demo" else (iss is not None and iss != "TheOptionDemo")

def sleep_until(t):
    while True:
        s = (t - dt.datetime.now(JST)).total_seconds()
        if s <= 0: return
        time.sleep(min(s, 30))

# v1.38(追補208 Q088・ユーザー決定 2026-12-05「進めて」): USDJPY 05:00 は遅れに弱い(定刻 62.0% → +1 分 59.4%、+10 分 58.3%。早めても上がらない)。
#   これまでの 23H の脚は「定刻 +10 秒から契約を 20 秒読む → 条件を読む → 発注」で、約定は定刻の +30〜45 秒だった。PREP_LEGS の脚だけの時間帯は、定刻の PREP_SECS 秒前から
#   契約(前日から開いている)と条件(外部の 1 時間足・業者のレートとの照合・下げの主因)を読み、定刻まで待って発注する。準備が定刻を過ぎたら、終わり次第すぐ発注(従来と同じ)。
#   00:00・02:00 の脚は ±10 分で差が無いので対象外。月曜(開場待ち)・月末(契約が定刻に始まる)も対象外。
PREP_LEGS = {"USDJPY_05", "EURJPY_05", "GBPJPY_05"}; PREP_SECS = 45   # v1.47: 30 → 45 秒。12/8 は外部の価格の読み込みが 9 秒止まり、約定が 05:00:29 になった
def run_entries(account, key, out_dir, log, now_jst, only_ids=None):
    global _XCHK
    base, wss = HOSTS[account]; legs = legs_for_slot(now_jst); _XCHK = make_xchk(wss, key, log) if XCHK else None
    if only_ids is not None: legs = [l for l in legs if l["id"] in only_ids]   # v1.6: 脚別口座(main が口座ごとに呼ぶ)
    if not legs:
        hs = [l for l in legs_for_slot(now_jst, ignore_holiday=True) if l.get("skip_jp_holiday") and is_jp_holiday(l["_day"]) and (only_ids is None or not only_ids or l["id"] in only_ids)]
        if hs: log.say("日本の祝日の月曜 → 見送り:", [l["id"] for l in hs]); log.write("skip", {"legs": [l["id"] for l in hs], "reason": "日本の祝日(月曜脚は見送り)", "day": str(hs[0]["_day"])})
        else:
            log.say("この時間帯に実行する脚は無い")
            try:   # v1.22: 脚が無い起動でも残高だけ記録する(入金の反映を Drive の記録で確認できるように。発注はしない)
                st, b = rest(base, "/wallet/balance", key); log.write("balance", {"http": st, "body": b, "note": "no_legs"}); log.say("balance:", deep_find(b, "balance"))
                if deep_find(b, "balance") is not None: bal_note(out_dir, account, balance=deep_find(b, "balance"))
            except Exception as e: log.write("error", repr(e))
        return 0
    day = legs[0]["_day"]   # v1.2: 建てる日(深夜の脚は起動日の翌日)。state/CSV/契約照合はすべてこの日で扱う
    state_path = os.path.join(out_dir, "_diag", "live_state.json"); os.makedirs(os.path.dirname(state_path), exist_ok=True)
    try: state = json.load(open(state_path, encoding="utf-8"))
    except Exception: state = {}
    done = state.get(str(day), {}); legs = [l for l in legs if l["id"] not in done]
    if not legs: log.say("この時間帯の脚は実行済み"); return 0
    st, h = rest(base, "/trading/health", key)
    for _ in range(2):   # v1.44: 通信の失敗(応答なし)は 3 秒おいて 2 回まで取り直す。業者が返した失敗はそのまま
        if st is not None: break
        time.sleep(3); st, h = rest(base, "/trading/health", key)
    log.write("health", {"http": st, "body": h})
    if st != 200 or h.get("status") == "fail":
        log.say("health 失敗 → 発注しない"); notify_fail(out_dir, "health_" + account, f"業者の稼働確認に失敗し、{', '.join(l['id'] for l in legs)} を発注できませんでした({account})"); return 1
    st, b = rest(base, "/wallet/balance", key); bal = deep_find(b, "balance"); log.write("balance", {"http": st, "body": b}); log.say("balance:", bal)
    for _ in range(BALANCE_RETRIES if bal is None else 0):   # v1.50: 残高が読めなかったら数秒おいて読み直す(12/9 23:58: 1 回の読み取り失敗で 00:00 の USDJPY を発注しなかった)
        time.sleep(BALANCE_RETRY_SECS); st, b = rest(base, "/wallet/balance", key); bal = deep_find(b, "balance"); log.write("balance", {"http": st, "body": b, "note": "retry"}); log.say("balance(読み直し):", bal)
        if bal is not None: break
    need = sum(base_stake(l) * (1.0 if l.get("me_post") else BOOST_MULT) * (max(RUNUP_MULT_UP, NK3_BOTH if NK_SPX_SIZING else 0) if RUNUP_SIZING and l.get("gotobi") else 1.0) * (FRI_MULT_DOWN if FRI_SIZING and l["id"] in FRI_PAIRS else 1.0) * (AJ_MULT_DOWN if AJ_SIZING and l["id"] == AJ_LEG else 1.0) * (UJ_MULT_YEN if UJ_SIZING and l["id"] in UJ_LEGS else 1.0) for l in legs)   # v1.39: USDJPY の ×1.25 も必要額に入れる。v1.40: 値決めの直後(1H・1.90 倍)は 1.5 倍の割り増しが起きないので等倍で見積もる
    if bal is not None: bal_note(out_dir, account, balance=bal)
    else:   # v1.50: 読めない時は、最後に読めた残高が新しく十分なら発注に進む(12/10 の仲値は残高の読み取り失敗だけで 5 本とも発注しなかった)
        fb = bal_fallback(out_dir, account, need)
        if fb is not None: bal = fb; log.say(f"残高が読めない → 最後に読めた残高 {fb:.0f} で進む"); log.write("balance_fallback", {"balance": fb, "need": need})
    if bal is None or float(bal) < need:
        log.say(f"残高 {bal} < 必要 {need:.0f} → 発注しない"); log.write("guard", {"balance": bal, "need": need})
        notify_fail(out_dir, "guard_" + account, f"残高{'が読めず' if bal is None else f' {float(bal):,.0f} 円が必要額 {need:,.0f} 円に足りず'}、{', '.join(l['id'] for l in legs)} を発注できませんでした({account})"); return 1
    if not take_slot(out_dir, account, legs, log): return RC_DUP   # v1.64: 同じ回が 2 つ起動しても、発注するのは 1 つだけ(状態のファイルも書かない)
    today_total = sum(v.get("stake", 0) for v in done.values())
    me = [l for l in legs if l.get("month_end")]
    if me:   # v1.18: 月末脚の向きを決める。S&P500 が月間プラスなら HIGH、マイナス・取得失敗なら見送り(発注しない側に倒す)
        try: sig = spx_mtd_state(fetch_spx_daily(), me[0]["_ldn"])
        except Exception as e: sig = {"error": repr(e)[:200]}
        log.write("month_end", dict(sig, day=str(day), ldn=str(me[0]["_ldn"]))); log.say("月末脚の信号:", sig)
        up = sig.get("up"); skip = []
        for l in me:   # v1.32: USDCHF(me_both)は株高 LOW / 株安 HIGH。他は株高の月だけ HIGH
            if "error" in sig or up is None: skip.append(l)
            elif l.get("me_post"):   # v1.40: 値決めの直後は、月間上昇が ME_POST_MIN を超えた月だけ(向きは固定)
                if not (up and sig.get("mtd_pct", 0) > ME_POST_MIN): skip.append(l)
            elif l.get("me_both"): l["sel"] = "LOW" if up else "HIGH"
            elif up: l["sel"] = "HIGH"
            else: skip.append(l)
        if skip:
            note0 = "S&P500 の取得失敗 → 見送り" if "error" in sig or up is None else f"S&P500 が月間 {sig.get('mtd_pct')}% → 見送り(株高の月だけ建てる)"
            for l in skip:
                note = note0 if ("error" in sig or up is None or not l.get("me_post")) else f"S&P500 が月間 {sig.get('mtd_pct')}% → 見送り(値決めの直後は {ME_POST_MIN}% を超えた月だけ)"
                done[l["id"]] = {"stake": 0, "note": note}; log.write("skip", {"leg": l["id"], "reason": note})
                append_csv(os.path.join(out_dir, f"live_entries_{account}.csv"), ["date", "strategy_id", "pair", "direction", "payout_actual", "stake", "trade_id", "strike", "contract", "note"], [str(day), l["id"], l["pair"], "", "", 0, "", "", "", note])
            state[str(day)] = done; json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False)
            legs = [l for l in legs if l not in skip]
            if not legs: return 0
    record_skew_gate(day, legs, out_dir, log)   # v1.11: 記録のみ。発注は変えない
    fri = record_friday(day, legs, out_dir, log) or {}   # v1.17: 記録。v1.19: 配分に使う
    fast = legs[0]["kind"] == "15M"; entry0 = jst(day, legs[0]["entry"])
    prep = (not fast) and all(l["id"] in PREP_LEGS for l in legs); pre = {}
    spx_nk = record_spx_prev(day, out_dir, log) if fast and RUNUP_SIZING and NK_SPX_SIZING and any(l.get("gotobi") for l in legs) else None   # v1.27: 先読みの前に読む(前日の終値なので急がない)
    if fast:   # v1.5/v1.6a: 定刻 −25 秒から購読し、目的の契約が全部そろった瞬間に打ち切る(15M の枠は開場の直前〜同時にしか配信されない: 11/2 09:51 の実見で 09:55 枠は未配信)。
        sleep_until(entry0 - dt.timedelta(seconds=FAST_PRESCAN_SECS)); scan_secs = FAST_PRESCAN_SECS + FAST_LATE_SCAN_SECS
        stop_when = lambda fr: all(pick_contract(fr, l, day) for l in legs)
    elif prep:   # v1.38: 定刻の前に契約を読む(そろった瞬間に打ち切る)
        sleep_until(entry0 - dt.timedelta(seconds=PREP_SECS)); scan_secs = SCAN_SECS
        stop_when = lambda fr: all(pick_contract(fr, l, day) for l in legs)
    else:
        sleep_until(entry0 + dt.timedelta(seconds=10)); scan_secs = SCAN_SECS; stop_when = None
    frames = []; scan_err = None
    for scan_try in range(SCAN_RETRIES + 1):   # v1.45(追補229): 12/8 02:00 は契約の購読が getaddrinfo failed で失敗し、AUDJPY_02・USDJPY_02 を買えなかった。通信の失敗は 2 秒おいて取り直す
        try: frames = asyncio.run(scan_contracts(wss, key, scan_secs, stop_when)); scan_err = None; break
        except Exception as e:
            scan_err = e; log.write("error", repr(e)); log.say("contracts 購読に失敗:", repr(e), f"({scan_try + 1} 回目)")
            if scan_try < SCAN_RETRIES: time.sleep(2)
    if scan_err is not None: notify_fail(out_dir, "scan_" + account, f"商品の一覧が読めず、{', '.join(l['id'] for l in legs)} を発注できませんでした({account})")   # v1.64: これまでは「契約なし」の記録だけで、知らせが無かった
    log.write("scan", {"n": len(frames), "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3]})
    ru_rows = record_runup(wss, key, day, entry0 + dt.timedelta(seconds=FAST_BUY_DELAY), out_dir, log) if fast and any(l.get("gotobi") for l in legs) else None   # v1.12: 記録(余裕が無ければ飛ばす → 倍率 1.0)
    if prep:   # v1.38: 条件を定刻の前に読んでおき、定刻まで待つ
        for l in legs:
            if l["id"] in XJ_LEGS:   # v1.61: 時間が残っていれば先に読む(残っていなければ発注の時に読む)
                try:
                    if dt.datetime.now(JST) < entry0 - dt.timedelta(seconds=8): pre[l["id"]] = (record_ny(day, l, out_dir, log), None)
                except Exception as e: log.write("error", "prep " + repr(e)[:200])
            if l["id"] in UJ_LEGS:
                try:
                    st0 = record_ny(day, l, out_dir, log); pre[l["id"]] = (st0, record_uj_driver(day, l, st0, out_dir, log, deadline=(entry0 - dt.timedelta(seconds=1)) if dt.datetime.now(JST) < entry0 else None) if uj_ok(st0) else None)   # 定刻を過ぎて始まった時は従来どおり(終わり次第すぐ発注)
                except Exception as e: log.write("error", "prep " + repr(e)[:200])
        log.write("prep", {"legs": sorted(pre), "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3]}); sleep_until(entry0)
    if fast: sleep_until(entry0 + dt.timedelta(seconds=FAST_BUY_DELAY))   # 先読みでそろっていれば発注の開始時刻(v1.25: 定刻 −4 秒)まで待つ。その後に出たならすぐ発注
    fast_t0 = time.time()   # v1.59: 15M の発注を始めた時刻(= 定刻 + FAST_BUY_DELAY の見込み)。再試行の打ち切りはここから数える
    csv_path = os.path.join(out_dir, f"live_entries_{account}.csv")
    hdr = ["date", "strategy_id", "pair", "direction", "payout_actual", "stake", "trade_id", "strike", "contract", "note"]
    deadline = entry0 + dt.timedelta(minutes=STALE_RETRY_DEADLINE_MIN); pending = []; last_send = [0.0]
    def pace():   # 15M: 送信から次の送信まで FAST_GAP 秒あける(1 秒 1 回の制限内)。応答待ちの時間は間隔に含める
        w = FAST_GAP - (time.time() - last_send[0])
        if w > 0: time.sleep(w)
        last_send[0] = time.time()
    def try_buy(leg, c, stake, attempt):
        st, resp = rest(base, "/trading/buy", key, buy_body(c["name"], c["expiration_time"], stake), timeout=8 if fast else 15)
        log.write("buy", {"leg": leg["id"], "http": st, "req": buy_body(c["name"], c["expiration_time"], stake), "body": resp, "t_jst": dt.datetime.now(JST).strftime("%H:%M:%S.%f")[:-3], "attempt": attempt})
        resp = resp if isinstance(resp, dict) else {}
        return dict(resp, unsure=True) if no_answer(st, resp) else resp   # v1.64: unsure = 買えたかどうかが分からない
    ddm = {}   # v1.49: 脚ごとに掛けた「落ち込みの決まり」の倍率
    lost = []   # v1.64: 返事が無かった注文(まとめて知らせる。発注の合間には送らない = 残りの脚を遅らせない)
    def tell_lost():
        if not lost: return
        notify_fail(out_dir, "no_answer_" + "_".join(i for i, _ in lost), f"注文を送りましたが、返事が届きませんでした: {', '.join(f'{i}({s:,} 円)' for i, s in lost)}。買えているかもしれないので出し直していません。業者の画面で確かめてください({account})"); lost.clear()
    def finalize(leg, c, stake, resp):
        nonlocal today_total
        if resp and resp.get("status") == "success":
            d = resp.get("data") or {}; op = d.get("order_properties") or {}
            rec = {"stake": stake, "trade": str(d.get("trade")), "strike": op.get("strike"), "contract": c["name"], "payout": c["payout"], "exp": c["expiration_time"], "dd_mult": ddm.get(leg["id"], 1.0)}
            if account == "real" and DD_RULE:
                try: dd_note_trade(out_dir, c["name"], c["expiration_time"], ddm.get(leg["id"], 1.0))
                except Exception as e: log.write("error", "dd_note " + repr(e)[:200])
            bal_note(out_dir, account, spent=stake)
            today_total += stake; log.say(leg["id"], "購入", stake, "円", "trade", d.get("trade"), "strike", op.get("strike"), "倍率", c["payout"])
            append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], stake, d.get("trade"), op.get("strike"), c["name"], ""])
        else:
            rec = {"stake": 0, "note": "buy 拒否 " + str(err_codes(resp))}
            if resp and resp.get("unsure"):   # v1.64: 買えているかもしれない → 出し直さず、この起動の中の 1 日の上限と、残高の控えでは買えたものとして数え、人に知らせる
                rec["note"] = "buy 拒否 返事なし(買えたか不明)"; today_total += stake; bal_note(out_dir, account, spent=stake)
                if account == "real" and DD_RULE:
                    try: dd_note_trade(out_dir, c["name"], c["expiration_time"], ddm.get(leg["id"], 1.0))
                    except Exception as e: log.write("error", "dd_note " + repr(e)[:200])
                log.write("no_answer", {"leg": leg["id"], "contract": c["name"], "exp": c["expiration_time"], "stake": stake}); lost.append((leg["id"], stake))
            append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
        done[leg["id"]] = rec; state[str(day)] = done
        json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False)
    for leg in legs:
        c = pick_contract(frames, leg, day); rec = {"stake": 0, "note": ""}
        if not c:
            rec["note"] = "契約なし(判定時刻が一致する HIGHLOW が無い)"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
            append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], "", 0, "", "", "", rec["note"]])
            done[leg["id"]] = rec; continue
        stake = stake_for(leg, c["payout"], day)
        if leg.get("gotobi"):
            m0 = runup_mult(leg["pair"], ru_rows); m = nk_mult(m0, spx_nk); sized = int(min(MAX_STAKE, round(stake * m / 100) * 100))   # v1.17: run-up の配分。v1.27: S&P と合わせた 3 段
            log.write("gotobi", {"leg": leg["id"], "kind": gotobi_kind(day), "mult": gotobi_mult(leg, day), "stake": sized if RUNUP_SIZING else stake, "runup_mult": m0, "nk_mult": m, "spx_up": (spx_nk or {}).get("up"), "runup_sizing": RUNUP_SIZING, "stake_base": stake, "stake_if_sized": sized})
            if RUNUP_SIZING and stake > 0 and sized <= 0:   # v1.27: 直前の上げも前日の株高も無い → 見送り
                rec["note"] = "仲値: 直前の上げも前日の米国株高も無いため見送り"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
                append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
                done[leg["id"]] = rec; continue
            if RUNUP_SIZING: stake = sized
        if leg["id"] == AJ_LEG and stake > 0:
            m = aj_mult(record_ny(day, leg, out_dir, log)); sized = int(min(MAX_STAKE, round(stake * m / 100) * 100))   # v1.20: 直前 4 時間の騰落の配分(発注の直前に読む)
            if AJ_SIZING and sized <= 0:   # v1.48: 下げていない日・取得失敗は見送り(15 年: 下げた日 60.6% / それ以外 53.7%、2012〜16 年は 50.6%)
                rec["note"] = "AUDJPY 02:00: 直前 4 時間に下げていない(または取得失敗)ため見送り"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
                append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
                done[leg["id"]] = rec; continue
            if AJ_SIZING: stake = sized
        if leg["id"] == EA_LEG and stake > 0 and not record_ea(day, leg, out_dir, log):   # v1.34: 豪ドル安が主因の上げでない日・取得失敗は見送り
            rec["note"] = "EURAUD: 豪ドル安が主因の上げでない(または取得失敗)ため見送り"; log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
            append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
            done[leg["id"]] = rec; continue
        if leg["id"] in XJ_LEGS and stake > 0:   # v1.61: 下げていない日・取得失敗は見送り(強弱なし)
            st_xj = pre[leg["id"]][0] if leg["id"] in pre else record_ny(day, leg, out_dir, log)
            if not uj_ok(st_xj):
                rec["note"] = "直前 4 時間に下げていない(または取得失敗)ため見送り"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
                append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
                done[leg["id"]] = rec; continue
        if leg["id"] in UJ_LEGS and stake > 0:
            st_uj, dr_pre = pre[leg["id"]] if leg["id"] in pre else (record_ny(day, leg, out_dir, log), None)
            if not uj_ok(st_uj):   # v1.26: 下げていない日・取得失敗は見送り
                rec["note"] = "直前 4 時間に下げていない(または取得失敗)ため見送り"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
                append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
                done[leg["id"]] = rec; continue
            m = uj_mult(dr_pre if leg["id"] in pre else record_uj_driver(day, leg, st_uj, out_dir, log)); sized = int(min(MAX_STAKE, round(stake * m / 100) * 100))   # v1.31: 下げの主因の配分
            if UJ_SIZING: stake = sized
        if leg["id"] in FRI_PAIRS:
            m = fri_mult(fri.get(leg["id"])); sized = int(min(MAX_STAKE, round(stake * m / 100) * 100))   # v1.19: 金曜の騰落の配分
            log.write("fri_sizing", {"leg": leg["id"], "mult": m, "sizing": FRI_SIZING, "stake_base": stake, "stake": sized if FRI_SIZING else stake})
            if FRI_SIZING: stake = sized
        if account == "real" and DD_RULE and stake > 0:   # v1.49: 落ち込みで半分(強弱・倍率の上乗せを全部決めた後に掛ける)
            ddm[leg["id"]] = dd_mult(out_dir)
            if ddm[leg["id"]] != 1.0: stake = int(max(100, round(stake * ddm[leg["id"]] / 100) * 100)); log.write("dd_rule", {"leg": leg["id"], "mult": ddm[leg["id"]], "stake": stake})
        if stake <= 0:
            rec["note"] = f"倍率 {c['payout']} が下限未満で見送り"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"], "contract": c})
            append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
            done[leg["id"]] = rec; continue
        if today_total + stake > DAILY_STAKE_CAP:
            rec["note"] = f"日次ベット上限 {DAILY_STAKE_CAP} 超過で見送り"; log.say(leg["id"], rec["note"]); log.write("skip", {"leg": leg["id"], "reason": rec["note"]})
            append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], rec["note"]])
            done[leg["id"]] = rec; continue
        resp = None; attempt = 0; park = False
        if fast:   # v1.16(追補77): 15M は 1 巡目で全脚を 1 回ずつ試し、拒否された脚だけ後の巡回で再試行する(11/20: 前の脚の再試行で CADJPY の 1 回目が 09:55:22 まで遅れた)
            pace(); resp = try_buy(leg, c, stake, 1)
            if resp.get("status") == "success" or resp.get("unsure"): finalize(leg, c, stake, resp)   # v1.64: 返事が無かった注文は出し直さない(1.63 までは約 5〜13 秒後にもう一度出していた = 二重に買うおそれ)
            else: log.say(leg["id"], "buy 拒否", err_codes(resp), str(resp)[:160]); pending.append([leg, c, stake, 1, resp])
            continue
        while True:
            attempt += 1; resp = try_buy(leg, c, stake, attempt)
            if resp.get("status") == "success": break
            codes = err_codes(resp); log.say(leg["id"], "buy 拒否", codes, str(resp)[:160])
            if not (set(codes) & TRANSIENT_CODES): break   # 残高不足・契約無効などは再試行しない
            if attempt == 1: time.sleep(2); continue        # 従来どおり 2 秒後に 1 回
            park = True; break   # v1.14: 一時的な拒否が続く脚は保留に回し、先に次の脚を試す(11/16: EURJPY の凍結 10 分の間、AUDJPY・NZDJPY は試行されなかった)
        if park:
            reject_probe(account, leg, c, day, out_dir, log, err_codes(resp), stake)   # v1.43: お試し口座でも同じ商品を 1 回だけ試す(記録)
            pending.append([leg, c, stake, attempt, resp]); time.sleep(FAST_GAP); continue
        finalize(leg, c, stake, resp)
        time.sleep(random.uniform(4.0, 8.0))   # v1.1a: 発注を数秒ずつ分散(15M は pace() で送信間隔 1.2 秒)
    # v1.16: 15M の再試行。拒否された脚を 2 巡目・3 巡目で順に試す(送信間隔は FAST_GAP)。
    # v1.59(追補331・332 Q172・ユーザー決定 2026-12-18「進めて」): 一時的な拒否(213 = 値が動いている最中)は、3 巡で打ち切らずに定刻 +FAST_RETRY_UNTIL_S 秒まで続ける。
    #   10 年のティックで、+30 秒に遅れても勝率 61.9%(分岐 54.05%)、買える割合が約 6 割 → 9 割、予定 1 本あたりの期待値が約 3 割増。+60 秒は頭打ち。
    #   4 巡目からは 1 巡 FAST_RETRY_ROUND_S 秒以上あける(同じ脚を詰めて出し続けない)。一時的でない拒否(残高不足・契約無効)はその場で打ち切る。1 脚あたり最大 FAST_RETRY_HARD_MAX 回。
    fast_deadline = fast_t0 + (FAST_RETRY_UNTIL_S - FAST_BUY_DELAY); rounds = 1
    while fast and pending:
        rounds += 1; r0 = time.time()
        for item in list(pending):
            leg, c, stake, attempt, resp = item
            pace(); item[3] = attempt + 1; item[4] = resp = try_buy(leg, c, stake, attempt + 1)
            if resp.get("status") == "success": finalize(leg, c, stake, resp); pending.remove(item); continue
            codes = err_codes(resp); log.say(leg["id"], "buy 拒否", codes, str(resp)[:160])
            if not (set(codes) & TRANSIENT_CODES) or item[3] >= FAST_RETRY_HARD_MAX or (item[3] >= FAST_MAX_ATTEMPTS and time.time() >= fast_deadline):
                finalize(leg, c, stake, resp); pending.remove(item)
        if pending and rounds >= FAST_MAX_ATTEMPTS and time.time() - r0 < FAST_RETRY_ROUND_S: time.sleep(FAST_RETRY_ROUND_S - (time.time() - r0))
    if not any(x[0].get("me_post") for x in pending): tell_lost()   # 締め切りが 2 分の脚(月末の値決めの直後)を出し直している間は、知らせを後にする
    # v1.5a/v1.14: 保留の脚を STALE_RETRY_SECS おきに一巡ずつ再試行し、配信が戻った脚から約定させる。定刻 +STALE_RETRY_DEADLINE_MIN 分で打ち切り
    while pending:
        for item in list(pending):   # v1.43: 打ち切りは脚ごと(23H 30 分 / 1H 10 分 / 月末の値決めの直後 2 分)
            leg, c, stake, attempt, resp = item
            if dt.datetime.now(JST) + dt.timedelta(seconds=STALE_RETRY_SECS) > jst(day, leg["entry"]) + dt.timedelta(minutes=stale_deadline_min(leg)):
                log.say(leg["id"], f"定刻 +{stale_deadline_min(leg)} 分まで拒否が続いたので見送り"); finalize(leg, c, stake, resp); pending.remove(item)
        if not pending: break
        time.sleep(STALE_RETRY_SECS)
        for item in list(pending):
            leg, c, stake, attempt, resp = item
            if today_total + stake > DAILY_STAKE_CAP:
                note = f"日次ベット上限 {DAILY_STAKE_CAP} 超過で見送り"; log.say(leg["id"], note); log.write("skip", {"leg": leg["id"], "reason": note})
                append_csv(csv_path, hdr, [str(day), leg["id"], leg["pair"], leg["sel"], c["payout"], 0, "", "", c["name"], note])
                done[leg["id"]] = {"stake": 0, "note": note}; pending.remove(item); continue
            item[3] = attempt + 1; item[4] = resp = try_buy(leg, c, stake, attempt + 1)
            ok = resp.get("status") == "success"; codes = err_codes(resp)
            if not ok: log.say(leg["id"], "buy 拒否", codes, str(resp)[:160])
            if ok or not (set(codes) & TRANSIENT_CODES): finalize(leg, c, stake, resp); pending.remove(item)
            if pending and item is not pending[-1]: time.sleep(FAST_GAP)
    tell_lost()
    state[str(day)] = done; json.dump(state, open(state_path, "w", encoding="utf-8"), ensure_ascii=False)
    return 0

def run_settle(account, key, out_dir, log):
    base, _ = HOSTS[account]; t0 = dt.datetime.now(UTC) - dt.timedelta(days=3)
    st, hist = rest(base, "/history/trades", key, {"reportFromTime": t0.strftime("%Y-%m-%dT%H:%M:%SZ"), "reportToTime": dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")})
    log.write("history", {"http": st, "body": hist})
    rows = ((hist.get("data") or {}).get("results") or []) if isinstance(hist, dict) else []
    path = os.path.join(out_dir, f"live_trades_{account}.csv"); seen = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f: seen = {r.split(",")[0] for r in f.read().splitlines()[1:]}
    hdr = ["trade_action_id", "contract", "asset", "selection", "amount", "payout_multiplier", "strike", "expiration_strike", "income", "status", "state", "start_time", "expiration_time"]
    n = 0
    for r in rows:
        tid = str(r.get("trade_action_id"))
        if tid in seen or r.get("status") not in ("Closed", "closed"): continue
        append_csv(path, hdr, [tid, r.get("contract"), r.get("asset"), r.get("selection"), r.get("amount"), r.get("payout_multiplier"), r.get("strike"),
                               r.get("expiration_strike"), r.get("income"), r.get("status"), r.get("state"), r.get("start_time"), r.get("expiration_time")]); n += 1
    log.say(f"settle: 新規 {n} 件を {os.path.basename(path)} に追記(履歴 {len(rows)} 件)")
    if account == "real" and DD_RULE:   # v1.49
        try: dd_update(out_dir, rows, log)
        except Exception as e: log.write("error", "dd_update " + repr(e)[:200])
    return 0

def main(argv=None):
    ap = argparse.ArgumentParser(); ap.add_argument("--settle", action="store_true"); ap.add_argument("--plan", action="store_true"); ap.add_argument("--ratesnap", action="store_true"); ap.add_argument("--envcheck", action="store_true"); ap.add_argument("--preflight", action="store_true"); ap.add_argument("--discord-test", action="store_true"); ap.add_argument("--claim", action="store_true"); ap.add_argument("--demo-here", choices=["on", "off"])
    ap.add_argument("--out", default=os.environ.get("THEOPTION_OUT") or os.path.join(HERE, "out")); a = ap.parse_args(argv)
    apply_schedule()   # v1.62: 決めた日時を過ぎていれば 50 万円版の数字にする(v1.65: V50_ON = False なので、何も変えない)
    now = dt.datetime.now(JST); account, key = load_account(a.out); cfg = load_config()
    role = machine_role(cfg); base_out = a.out
    if role == "primary" and not a.claim and not a.plan:   # v1.55: 別の機械が後から本番を宣言していたら、自分で予備に下がる
        o = claimed_by_other(base_out, cfg.get("claim_t", ""))
        if o:
            cfg = dict(cfg, role="standby"); role = "standby"
            try: save_config(cfg)
            except Exception as e: print("save_config:", repr(e)[:200])
            msg = f"本番は {o.get('host')} に切り替わった({o.get('claim_t')} に宣言)→ この機械({host_name()})は予備に下がる"
            print(msg); os.makedirs(os.path.join(base_out, "standby"), exist_ok=True)
            Log(os.path.join(base_out, "standby", f"live_{account}_{now:%Y%m%d}.jsonl")).write("role", {"demoted_to": "standby", "by": o.get("host"), "claim_t": o.get("claim_t")})
            discord_notify(f"🔁 theoption: {msg}", base_out, "role_switch")
    if role == "standby":   # v1.51: 予備の機械は記録を分ける(本番と同じファイルを書き換えない)
        a.out = os.path.join(base_out, "standby"); os.makedirs(a.out, exist_ok=True)
    if a.demo_here:   # v1.57: お試し口座の脚を予備の機械で動かす / やめる(to_config.json の demo_on_standby)
        save_config(dict(cfg, demo_on_standby=(a.demo_here == "on"))); print(f"demo_on_standby = {a.demo_here == 'on'} (role = {role}, demo key = {'set' if key_for('demo') else 'NOT SET'})"); return 0
    if a.claim:   # v1.52: 役割の切り替えの時に、生きている印を自分の名前に書き換える(to_role.ps1 から呼ぶ)
        if role != "primary": print("standby: no claim"); return 0
        o = other_primary_active(base_out)
        if o: print(f"WARNING: another machine ({o[0]}) was running as PRIMARY {o[1]:.0f} min ago. Switch it to standby (to_role_standby.bat), or both will refuse to order.")
        claim_t = dt.datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")   # v1.55: 宣言の時刻を残す(もう 1 台はこれを見て予備に下がる)
        try: save_config(dict(cfg, role="primary", claim_t=claim_t))
        except Exception as e: print("save_config:", repr(e)[:200])
        write_heartbeat(base_out, "claim", claim_t); print("primary claimed by", host_name(), claim_t); return 0
    if a.discord_test:   # v1.51: Discord の設定の確認
        ok = discord_notify(f"✅ theoption の通知の設定ができました({'本番' if role == 'primary' else '予備'}・{host_name()}・v{VERSION})")
        print("Discord に送れました" if ok else "Discord に送れませんでした(ウェブフックの URL を確かめてください)"); return 0 if ok else 1
    if not a.plan:
        try: install_dns_fallback(a.out)   # v1.50: 業者の名前が引けない時は覚えた接続先でつなぐ
        except Exception as e: print("dns_fallback:", repr(e)[:200])
    if a.envcheck:   # v1.50: 環境の定時の測定(発注しない)
        log = Log(os.path.join(a.out, f"live_{account}_{now:%Y%m%d}.jsonl"))
        if role == "primary": write_heartbeat(base_out, "envcheck")
        try: return run_envcheck(account, key, a.out, log)
        except Exception as e: log.write("error", "envcheck " + repr(e)[:200]); return 0
    if a.preflight:   # v1.51: 発注の前の点検(発注しない)
        log = Log(os.path.join(a.out, f"live_{account}_{now:%Y%m%d}.jsonl"))
        try: run_preflight(account, key, a.out, base_out, log, now, cfg)
        except Exception as e:
            log.write("error", "preflight " + repr(e)[:200]); discord_notify(f"⚠️ theoption 発注前の点検が途中で失敗({host_name()}): {repr(e)[:120]}", a.out, "preflight_error")
        try: ensure_tasks_v151()
        except Exception as e: print("tasks:", repr(e)[:200])
        return 0
    # v1.57(ユーザー決定 2026-12-16「お試しは実pcでも良いですよ」): 本番の機械にお試し用のキーが無い間、予備の機械がお試し口座の脚だけを動かす。
    #   to_config.json の demo_on_standby が true・自分にお試し用のキーがある・本番の印に demo = true が無い(本番がお試しを動かしていない)時だけ。
    #   実口座には触らない(口座の組を demo だけにする)。実口座の写し(shadow)と「見送った脚の写し」は本番の記録が要るので動かない。記録は standby/ に分かれる。
    demo_only = bool(role == "standby" and not a.plan and standby_demo_ok(cfg, base_out))
    if role == "standby" and not a.plan and not demo_only:   # v1.51: 予備の機械は発注も取り込みもしない(切り替えは to_role_primary.bat)
        Log(os.path.join(a.out, f"live_{account}_{now:%Y%m%d}.jsonl")).say("予備の機械なので発注・取り込みはしない(本番に切り替えるには to_role_primary.bat)")
        try: ensure_tasks_v151()
        except Exception: pass
        return 0
    if a.plan:
        day = now.date(); print(f"{day} ({'月火水木金土日'[day.weekday()]}) 口座={account} {'ゴトー日' if is_gotobi(day) else ''} お試しに残す脚={sorted(demo_leg_ids(cfg)) if account == 'real' else '(全脚お試し)'}")
        for leg in due_legs(day):
            if True: print(f"  {leg['entry']} {leg['id']:14} {leg['pair']} {leg['sel']} 判定 {leg['judge']}{'(翌日)' if leg['next'] else ''} ¥{stake_for(leg, MIN_PAYOUT[leg['kind']], day):,}{'(' + (gotobi_kind(day) or '') + ' ×' + str(gotobi_mult(leg, day)) + ')' if leg.get('gotobi') else ''} [{account_for_leg(leg, account, cfg)}]")
        return 0
    if a.ratesnap:   # v1.12: 09:30 のレート記録(お試し口座のキーで読むだけ。発注しない)
        k = key_for("demo") or key; acc = "demo" if key_for("demo") else account
        log = Log(os.path.join(a.out, f"live_{acc}_{now:%Y%m%d}.jsonl")); keep_awake()
        if not k: log.say("API キーが無い → レート記録なし"); return 2
        return run_ratesnap(acc, k, a.out, log, now)
    # v1.6: 口座ごとに分けて実行。--settle は鍵のある口座をすべて、発注はこの時間帯の脚を口座別に
    if a.settle: groups = {"demo": None} if demo_only else {acc: None for acc in (("real", "demo") if account == "real" else ("demo",))}
    else:
        groups = {}
        for leg in legs_for_slot(now): groups.setdefault(account_for_leg(leg, account, cfg), set()).add(leg["id"])
        if demo_only: groups = {"demo": groups.get("demo", set())}   # 実口座の脚は捨てる(口座の振り分けは本番と同じ計算のまま)
        if not groups: groups = {account: set()}   # 脚が無くても従来どおり「この時間帯に実行する脚は無い」を記録する
    if not a.settle and not demo_only:   # v1.52: 二重の発注の防止(別の機械が本番として動いていたら発注しない)
        o = other_primary_active(base_out)
        if o:
            ids_all = sorted(i for v in groups.values() for i in (v or ()))
            log = Log(os.path.join(a.out, f"live_{account}_{now:%Y%m%d}.jsonl")); log.say(f"別の機械({o[0]})が {o[1]:.0f} 分前に本番として動いている → 発注しない(二重の発注の防止)"); log.write("guard", {"dup_primary": o[0], "age_min": o[1], "legs": ids_all})
            if ids_all: discord_notify(f"🚨 theoption({host_name()}): 本番の機械が 2 台あります(もう 1 台 = {o[0]}、{o[1]:.0f} 分前)。二重の発注を防ぐため {', '.join(ids_all)} を発注しませんでした。片方で to_role_standby.bat を実行してください。", a.out, "dup_primary")
            return 4
    rc = 0; dup = False; keep_awake(); diag_threads = []
    for acc, ids in groups.items():
        k = key_for(acc); log = Log(os.path.join(a.out, f"live_{acc}_{now:%Y%m%d}.jsonl"))
        if not k: log.say(f"API キーが無い({acc})"); rc = max(rc, 2); continue
        if not key_matches_account(acc, k): log.say(f"キーが口座種別({acc})に合わない → 終了"); log.write("guard", {"account": acc, "iss": jwt_iss(k)}); rc = max(rc, 3); continue
        log.say(f"v{VERSION} 口座={acc}" + (f" 脚={sorted(ids)}" if ids else ""))
        if not a.settle: diag_threads.append(start_net_diag(acc, log))   # v1.50: 通信の診断(裏で。発注は待たせない)
        if not a.settle:
            try:
                if wait_network(acc, log) is False and ids: notify_fail(a.out, "netwait_" + acc, f"通信がつながらないまま {', '.join(sorted(ids))} の発注に進みます({acc})")   # v1.51
            except Exception as e: log.write("error", "netwait " + repr(e)[:200])
        r = run_settle(acc, k, a.out, log) if a.settle else run_entries(acc, k, a.out, log, now, only_ids=ids)
        if not a.settle and r == RC_DUP: dup = True; break   # v1.64: この回は別の起動が受け持っている。お試しの写しも向こうに任せる
        rc = max(rc, r or 0)
    if not a.settle and not dup and DEMO_EXTRA and cfg.get("shadow_demo") is not False:   # v1.42: お試し口座だけの脚(実口座の発注の後。失敗は無視)
        try: run_demo_extra(a.out, Log(os.path.join(a.out, f"live_demo_{now:%Y%m%d}.jsonl")), now)
        except Exception as e: print("demo_extra:", repr(e)[:200])
    if not a.settle and not dup and SHADOW_DEMO and cfg.get("shadow_demo") is not False and groups.get("real"):   # v1.23: 実口座の発注の後で、同じ商品をお試し口座でも買う(失敗は無視)
        try: run_shadow(a.out, Log(os.path.join(a.out, f"live_demo_{now:%Y%m%d}.jsonl")), now, groups["real"])
        except Exception as e: print("shadow:", repr(e)[:200])
    for th in diag_threads:   # v1.50: 診断の記録が書き終わるのを少しだけ待つ(発注はすべて済んだ後)
        if th is not None: th.join(timeout=NET_DIAG_TIMEOUT * 4)
    if DNS_EVENTS:   # v1.50: 名前が引けず回避が働いた記録
        try: Log(os.path.join(a.out, f"live_{account}_{now:%Y%m%d}.jsonl")).write("dns_fallback", {"events": DNS_EVENTS[:20], "n": len(DNS_EVENTS)})
        except Exception: pass
    if not demo_only: write_heartbeat(base_out, "settle" if a.settle else "entries")   # v1.51: 本番の生きている印(v1.57: 予備がお試しだけ動かした時は書かない)
    try: ensure_tasks_v151()   # v1.50・v1.51: 30 分ごとの測定と発注の前の点検のタスクを(無ければ)登録
    except Exception as e: print("tasks:", repr(e)[:200])
    return rc

if __name__ == "__main__": sys.exit(main())
