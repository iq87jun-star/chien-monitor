"""買えなかった脚(拒否・通信の失敗)を別枠で数える(ユーザー依頼 2026-12-08「エントリー出来なかった足も別枠で勝率に含めてください」)。
使い方: python3 -I missed_legs.py <live_entries_real.csv> <FXCM 1 分足の場所> [live_trades_real.csv]
- 3 つ目の引数があれば、同じ通貨・同じ判定時刻の実取引の判定レート(業者の値)を優先して使う。
- 対象: 賭け金 0 の行のうち note が「buy 拒否」または「契約なし」(条件による見送り・月間騰落による見送りは対象外 = 設計どおりの見送り)。
- 勝敗は外部の値で判定(FXCM 1 分足の中値。未公開の週は Yahoo の 1 時間足)。建て = 定刻の値(実際に買える時刻は不明なので定刻で代用)。
- USDJPY の 3 本は「直前 4 時間に下げた日だけ」の条件を外部の値で当てる(下げていなければ「条件外」= 買えていても見送りだった)。
- 米国の祝日などで商品が無かった日(契約なしで、同じ時間帯の脚が全部無い)は「商品なし」と表示する。
"""
import sys,csv,gzip,glob,json,urllib.request,datetime as dt,collections
E,M=sys.argv[1:3]; TR=sys.argv[3] if len(sys.argv)>3 else None; JST=dt.timezone(dt.timedelta(hours=9)); UTC=dt.timezone.utc
LEG={"_N6":("07:00","06:00",1,"23H"),"_NK":("09:55","10:05",0,"15M"),"AUDJPY_02":("02:00","06:00",0,"23H"),"USDJPY_00":("00:00","06:00",0,"23H"),"USDJPY_02":("02:00","06:00",0,"23H"),"USDJPY_05":("05:00","06:00",0,"23H"),"EURGBP_N6L":("23:00","06:00",1,"23H"),"EURAUD_08":("08:00","06:00",1,"23H")}
def spec(i):
    for k,v in LEG.items():
        if i==k or (k.startswith("_") and i.endswith(k)): return v
fx=collections.defaultdict(dict)
def load(p):
    if p in fx: return
    fx[p]={}
    for f in glob.glob(f"{M}/{p}_202[67]_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(f,"rt")):
                if r[0][:1].isdigit(): fx[p][dt.datetime.strptime(r[0][:16],"%m/%d/%Y %H:%M")]=(float(r[1])+float(r[5]))/2
        except Exception: pass
YH={}
def yahoo(p):
    if p not in YH:
        try:
            j=json.load(urllib.request.urlopen(urllib.request.Request(f"https://query1.finance.yahoo.com/v8/finance/chart/{p}=X?range=1mo&interval=1h",headers={"User-Agent":"Mozilla/5.0"}),timeout=30))["chart"]["result"][0]
            YH[p]={dt.datetime.utcfromtimestamp(t):o for t,o in zip(j["timestamp"],j["indicators"]["quote"][0]["open"]) if o}
        except Exception: YH[p]={}
    return YH[p]
def px1(p,t):
    """UTC の時刻 t の値。FXCM の分足 → 無ければ Yahoo の 1 時間足(その時間の始値。t が毎時 0 分の時だけ)"""
    load(p)
    for k in range(0,4):
        v=fx[p].get(t+dt.timedelta(minutes=k))
        if v: return v,"FXCM"
    for k in range(1,6):
        v=fx[p].get(t-dt.timedelta(minutes=k))
        if v: return v,"FXCM"
    if t.minute==0:
        y=yahoo(p)
        if t in y: return y[t],"Yahoo"
        if t-dt.timedelta(hours=1) in y and t.hour in (21,22): return None,None
    return None,None
def px(p,t):
    if p in ("CHFJPY","CADJPY"):
        a,s1=px1("USDJPY",t); b,s2=px1("USD"+p[:3],t); return (a/b,s1) if a and b else (None,None)
    if p=="NZDJPY":
        v,s=px1("NZDJPY",t)
        if v: return v,s
        a,s1=px1("NZDUSD",t); b,s2=px1("USDJPY",t); return (a*b,s1) if a and b else (None,None)
    return px1(p,t)
BJ={}
if TR:
    for t in csv.DictReader(open(TR,encoding="utf-8-sig")):
        try: BJ[(t["asset"],t["expiration_time"][:16])]=float(t["expiration_strike"])
        except Exception: pass
rows=list(csv.DictReader(open(E,encoding="utf-8-sig"))); slot=collections.defaultdict(list)
for r in rows: slot[(r["date"],(spec(r["strategy_id"]) or ("?",))[0])].append(r)
out=[]
for r in rows:
    try: st=float(r["stake"] or 0)
    except ValueError: st=0
    note=r["note"] or ""
    if st>0 or not (note.startswith("buy 拒否") or note.startswith("契約なし") or note.startswith("定刻")): continue
    sp=spec(r["strategy_id"])
    if not sp: continue
    d=dt.date.fromisoformat(r["date"]); e=dt.datetime.combine(d,dt.time(*map(int,sp[0].split(":"))),JST).astimezone(UTC).replace(tzinfo=None)
    j=(dt.datetime.combine(d,dt.time(*map(int,sp[1].split(":"))),JST)+dt.timedelta(days=sp[2])).astimezone(UTC).replace(tzinfo=None)
    why="拒否" if "拒否" in note or note.startswith("定刻") else "契約なし(通信の失敗など)"
    if why.startswith("契約なし") and all(float(x["stake"] or 0)==0 and (x["note"] or "").startswith("契約なし") for x in slot[(r["date"],sp[0])]) and d.strftime("%m-%d") in ("11-27","12-25","01-01","01-02"): why="商品なし(米国の祝日)"
    a,s1=px(r["pair"],e); jj=j if not (j.hour==21 and j.minute==0) else j-dt.timedelta(minutes=1); b,s2=px(r["pair"],jj)
    if b is None and j.minute==0:   # Yahoo: 判定時刻の足が無ければ直前の 1 時間足の値は使えないので不明
        b,s2=px1(r["pair"],j) if r["pair"] not in ("CHFJPY","CADJPY") else (None,None)
    bj=BJ.get((r["pair"],j.strftime("%Y-%m-%dT%H:%M")))
    if bj: b,s2=bj,"業者の判定"
    cond=""
    if r["strategy_id"].startswith("USDJPY_0"):
        q,_=px("USDJPY",e-dt.timedelta(hours=4)); cond="条件外(下げていない)" if (a and q and not a<q) else ("" if a and q else "条件不明")
    res="不明(外部の値が未公開)" if not a or not b else ("勝ち" if ((b>a) if r["direction"]=="HIGH" else (b<a)) else "負け")
    pip=0.01 if r["pair"].endswith("JPY") else 0.0001
    if a and b and abs(b-a)<1.0*pip: res+="(1 pip 未満の僅差。建ての時刻しだいで変わる)"
    out.append((r["date"],r["strategy_id"],r["direction"],why,cond,res,a,b,(s1 or "-")+" / "+(s2 or "-")))
print("日付 | 脚 | 向き | 買えなかった理由 | 条件 | 買えていたら | 建て(定刻)→ 判定 | 外部の値")
W=collections.Counter()
for o in out:
    print(" | ".join(str(x) for x in o[:6]),"|","%s → %s"%(("%.5g"%o[6]) if o[6] else "-",("%.5g"%o[7]) if o[7] else "-"),"|",o[8] or "-")
    k5=o[5][:2]
    if o[3]!="商品なし(米国の祝日)" and not o[4] and k5 in ("勝ち","負け"): W[k5]+=1; o=o[:5]+(k5,)+o[6:]; W[("仲値" if o[1].endswith("_NK") else "月曜" if o[1].endswith("_N6") else "深夜"),o[5]]+=1
n=W["勝ち"]+W["負け"]; print("買えなかった脚(祝日・条件外を除く): %d 本、買えていたら %d 勝 %d 敗%s"%(n,W["勝ち"],W["負け"],"(%.0f%%)"%(100*W["勝ち"]/n) if n else ""))
for g in ("仲値","月曜","深夜"): print("  %s: %d 勝 %d 敗"%(g,W[(g,"勝ち")],W[(g,"負け")]))
