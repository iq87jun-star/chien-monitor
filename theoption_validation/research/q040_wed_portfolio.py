"""Q040: 水曜 07:00 × 朝の下げ(円クロス 6 通貨、HIGH、建ては 07:05 の値)を現行の形に足したときの月平均・最大DD・最悪月(基準額ベース)。
使い方: python3 -I q040_wed_portfolio.py <q039 のキャッシュ.json>
"""
import sys,os,json,datetime as dt,collections,statistics
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
src=open(os.path.join(HERE,"q039b_separate_entry.py"),encoding="utf-8").read()
exec(src[src.index("RAW=json.load"):src.index("for lab,same in")])
def wed(stake,pairs=JPY,cap=None):
    day=collections.defaultdict(float); n=w=0
    for p in pairs:
        R,E,E5=P[p]
        for d,e0 in E.items():
            nx=dt.date.fromisoformat(d)+dt.timedelta(days=1)
            if nx.weekday()!=2: continue
            j=R.get(str(nx)); r=R.get(d); e=E5.get(d)
            if None in (j,r,e) or not e0<r: continue
            win=j>e; n+=1; w+=win; day[str(nx)]+=stake*0.95 if win else -stake
    return day,n,w
rows,me=pf.load(); cur=pf.series(rows,me,sizing=True)
a=pf.compare("現行の形 1 倍",cur); base=a["最大DD"]
def mon(day):
    m=collections.defaultdict(float)
    for d,x in day.items():
        if "2016-12"<=d<"2026-12": m[d[:7]]+=x
    return m
for lab,stake,pairs in (("+ 水曜 6 通貨 × 5,000",5000,JPY),("+ 水曜 6 通貨 × 10,000",10000,JPY),("+ 水曜 3 通貨(EURJPY・GBPJPY・CHFJPY)× 10,000",10000,("EURJPY","GBPJPY","CHFJPY"))):
    wd,n,w=wed(stake,pairs); tot=dict(cur)
    for d,x in wd.items(): tot[d]=tot.get(d,0)+x
    pf.compare(lab,tot,base)
    mc,mw=mon(cur),mon(wd); ks=sorted(set(mc)|set(mw)); x=[mc.get(k,0) for k in ks]; y=[mw.get(k,0) for k in ks]
    print("   水曜の脚だけ:",pf.stats(wd),"本数",n,"勝率 %.1f"%(100*w/n),"| 現行との月次相関 %.2f"%statistics.correlation(x,y),"| 現行がマイナスの月の水曜脚の平均 %.0f(その月数 %d、うち水曜脚プラス %d)"%(statistics.mean([b for a_,b in zip(x,y) if a_<0]),sum(a_<0 for a_ in x),sum(a_<0 and b>0 for a_,b in zip(x,y))))
