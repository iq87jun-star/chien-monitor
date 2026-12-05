"""Q099〜Q102: 特定日の脚に、量の信号(S&P500 の月間騰落の大きさ)と直前・直後の対を当てる。q094_fix_pairs.py の前半を再利用。
使い方: python3 -I q099_specific_days.py <q094 と同じ 5 つの引数> <research/data の場所>
"""
import sys,os,json,collections,statistics
DATA=sys.argv[6]; sys.argv=sys.argv[:6]
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"q094_fix_pairs.py"),encoding="utf-8").read(); g={}; exec(src[:src.index('print("== Q094')],g)
ME,USD,at,fixt,won,rep,dt,RAW,close=[g[k] for k in ("ME","USD","at","fixt","won","rep","dt","RAW","close")]; sys.path.insert(0,sys.argv[5]); import to_live as L
# 大きい月の印(それまでの同じ向きの月の中央値より大きい。最初の 10 回は判定なし)
BIG={}; hu=[]; hd=[]
for d,x in ME:
    hh=hu if x>0 else hd; BIG[d]=None if len(hh)<10 else abs(x)>statistics.median(hh); hh.append(abs(x))
print("== Q099 株が大きく下げた月(1H)")
A={True:[],False:[]}; B={True:[],False:[]}
for d,x in ME:
    if x<0 and BIG[d] is not None:
        fx=fixt(d)
        for p in USD:
            a,b,c=at(p,fx-dt.timedelta(hours=1)),at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
            if b and c: A[BIG[d]].append((str(d),won(p,b,c,low=False)))
            if a and b: B[BIG[d]].append((str(d),won(p,a,b,low=True)))
rep("(a) 直後・ドル売り 大きい月",A[True],1/1.9); rep("(a) 直後・ドル売り 小さい月",A[False],1/1.9); rep("(b) 直前・ドル買い 大きい月",B[True],1/1.9); rep("(b) 直前・ドル買い 小さい月",B[False],1/1.9)
print("== Q100 四半期末 / それ以外(株高の月)")
Q={k:[] for k in ("post_q","post_o","pre_q","pre_o","postall_q","postall_o")}
for d,x in ME:
    if x>0:
        fx=fixt(d); q="q" if d.month in (3,6,9,12) else "o"
        for p in USD:
            a,b,c=at(p,fx-dt.timedelta(hours=1)),at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
            if a and b: Q["pre_"+q].append((str(d),won(p,a,b,low=False)))
            if b and c:
                Q["postall_"+q].append((str(d),won(p,b,c)))
                if BIG[d]: Q["post_"+q].append((str(d),won(p,b,c)))
rep("直後(大きい月)四半期末",Q["post_q"],1/1.9); rep("直後(大きい月)それ以外",Q["post_o"],1/1.9); rep("直後(株高の月すべて)四半期末",Q["postall_q"],1/1.9); rep("直後(株高の月すべて)それ以外",Q["postall_o"],1/1.9); rep("直前(本番)四半期末",Q["pre_q"],1/1.9); rep("直前(本番)それ以外",Q["pre_o"],1/1.9)
print("== Q101 株高が大きい月の翌営業日・07:00 JST の 23H(ドル買い戻しの向き)")
def g22(p,d_):
    ds=d_.strftime("%m/%d/%Y"); return next((RAW[p][ds+" 22:%02d"%m] for m in range(6) if ds+" 22:%02d"%m in RAW[p]),None)
N={True:[],False:[]}
for d,x in ME:
    if x>0 and BIG[d] is not None:
        n=d+dt.timedelta(days=1)
        while n.weekday()>=5: n+=dt.timedelta(days=1)
        for p in USD:
            e=g22(p,n-dt.timedelta(days=1)); j=close(p,n)
            if e and j: N[BIG[d]].append((str(n),won(p,e,j)))
rep("大きい月の翌営業日",N[True],1/1.95); rep("小さい月の翌営業日",N[False],1/1.95)
print("== Q102 仲値(既存の 10 年の取引)× 月間騰落")
def state(day):
    """その日のゴトー日が属する月の、前営業日までの S&P500 の月間騰落"""
    sd_,spx=g["sd_"],g["spx"]; prev=[x for x in sd_ if x<day and (x.year,x.month)==(day.year,day.month)]; pm=[x for x in sd_ if x<dt.date(day.year,day.month,1)]
    return spx[prev[-1]]/spx[pm[-1]]-1 if prev and pm else None
T=collections.defaultdict(list); hist=[]; seen={}
rows=json.load(open(os.path.join(DATA,"trades_nakane_10y.json")))
for d_ in sorted({r[1] for r in rows}):
    day=dt.date.fromisoformat(d_); x=state(day); kind=L.gotobi_kind(day)
    if x is None: continue
    if x>0:
        big=None if len(hist)<30 else x>statistics.median(hist); hist.append(x); seen[d_]=(kind,"大きい上げ" if big else ("小さい上げ" if big is False else None))
    else: seen[d_]=(kind,"下げ")
for i,d_,w,st,po,c in rows:
    if d_ in seen and seen[d_][1]: T[seen[d_]].append((d_,w))
for kind in ("eom","25","other"):
    for s_ in ("大きい上げ","小さい上げ","下げ"): rep("%s × %s"%({"eom":"月末","25":"25 日","other":"その他"}[kind],s_),T[(kind,s_)],1/1.85)
