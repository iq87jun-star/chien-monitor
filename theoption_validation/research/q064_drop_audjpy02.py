"""Q064: AUDJPY 02:00 を外して(または減らして)、他の脚の賭け金で調整した場合。ユーザー「AUDJPY 02:00 こちらを抜いて、他手法の掛金を調整すると期待値は上がりますか」。
基準 = 本番 v1.29 の形(現行 + USDJPY 00:00・02:00・05:00、各 基準額 5,000。USDJPY は Dukascopy の中値、〜2026-08)。
AUDJPY 02:00 を ×0 / ×0.5 / ×1(現行)/ ×1.5 にし、最大DD を基準に揃えた月平均(= 浮いた落ち込みの分だけ全体の賭け金を上げた場合)を比べる。外した分を USDJPY に回す形も。
事前登録: ×0 か ×0.5 の DD を揃えた月平均が基準より 2% 以上高く、前半・後半とも効率が上がるなら提案。
使い方: python3 -I q064_drop_audjpy02.py <bid の時間足> <ask の時間足>
"""
import sys,os,collections
HERE=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(HERE,"q063_usdjpy_hours.py"),encoding="utf-8").read()
exec(src[src.index("import sys,os,csv"):src.index("def st(v)")].replace("HERE=os.path.dirname(os.path.abspath(__file__)); ",""))
sys.path.insert(0,HERE); rows,me=pf.load()
def uj(ks,stake):
    ex=collections.defaultdict(float)
    for k in ks:
        for dd,w in res[(k,"下げ→HIGH")]:
            x=dt.datetime.fromisoformat(dd+" 21:00:00")-dt.timedelta(hours=k)+dt.timedelta(hours=9); ex[str(x.date())]+=stake*0.95 if w else -stake
    return ex
def series(aj,ujstake=5000):
    rr=[(i,d,w,st*(aj if i=="AUDJPY_02" else 1),po,c) for i,d,w,st,po,c in rows if not (i=="AUDJPY_02" and aj==0)]
    return pf.series(rr,me,sizing=True,extra=uj([1,4,6],ujstake))
def S(d,lo="2016-12",hi="2026-09"): return pf.stats(d,1,lo,hi)
b=S(series(1)); print("基準(v1.29 の形、〜2026-08、基準額 1 倍): 月 %d DD %d 最悪月 %d マイナス月 %d"%(b["月平均"],b["最大DD"],b["最悪月"],b["マイナス月"]))
for name,d in (("AUDJPY 02:00 を外す",series(0)),("AUDJPY 02:00 を半分",series(0.5)),("AUDJPY 02:00 を 1.5 倍",series(1.5)),("外して USDJPY 3 本を 1.3 倍",series(0,6500)),("外して USDJPY 3 本を 1.6 倍",series(0,8000))):
    t=S(d); h1=S(d,"2016-12","2021-12"); h2=S(d,"2021-12","2026-09"); g1=S(series(1),"2016-12","2021-12"); g2=S(series(1),"2021-12","2026-09")
    print(name.ljust(26),"月 %d DD %d 最悪月 %d マイナス月 %d → DD を揃えた月平均 %+.1f%% | 効率 前半 %.3f(基準 %.3f)後半 %.3f(基準 %.3f)"%(t["月平均"],t["最大DD"],t["最悪月"],t["マイナス月"],100*(t["月平均"]*b["最大DD"]/t["最大DD"]/b["月平均"]-1),h1["月平均"]/h1["最大DD"],g1["月平均"]/g1["最大DD"],h2["月平均"]/h2["最大DD"],g2["月平均"]/g2["最大DD"]))
aj=[(d,w) for i,d,w,st,po,c in rows if i=="AUDJPY_02"]; u2={}
for dd,w in res[(4,"下げ→HIGH")]: u2[str(dt.date.fromisoformat(dd)+dt.timedelta(days=1))]=w
both=[(w,u2[d]) for d,w in aj if d in u2]; print("AUDJPY 02:00 と USDJPY 02:00 が同じ日に出た %d 日: 勝ち負けの一致 %.0f%%。AUDJPY 02:00 の勝率 %.1f%%(USDJPY も出た日)/ %.1f%%(USDJPY は見送りの日)"%(len(both),100*sum(a==c for a,c in both)/len(both),100*sum(a for a,c in both)/len(both),100*sum(w for d,w in aj if d not in u2 and d<"2026-09")/max(1,sum(1 for d,w in aj if d not in u2 and d<"2026-09"))))
