"""Q066: 新しい脚の賭け金を増やした場合の成績を、今の形と比べる。ユーザー「新しい足を増やした成績と比較してください」。
今の形 = 本番 v1.29(USDJPY 00:00・02:00・05:00 各 基準額 5,000)。増やす対象 = USDJPY 3 本(→ 10,000)、月末の 3 本(→ 2 倍)、AUDJPY 02:00(→ 1.5 倍)、月末 USDCHF(予定 15,000)。
本番の倍率 ×3.51 のままの成績と、最大DD を 100 万円に揃えた成績の両方(2016-12〜2026-08。USDJPY は Dukascopy の中値、USDCHF は FXCM)。
使い方: python3 -I q066_bigger_new_legs.py <bid の時間足> <ask の時間足> <FXCM の置き場>
"""
import sys,os,collections,json,glob,gzip,csv,math
HERE=os.path.dirname(os.path.abspath(__file__)); FX=sys.argv[3]
src=open(os.path.join(HERE,"q063_usdjpy_hours.py"),encoding="utf-8").read()
exec(src[src.index("import sys,os,csv"):src.index("def st(v)")].replace("HERE=os.path.dirname(os.path.abspath(__file__)); ",""))
sys.path.insert(0,HERE); rows,me=pf.load(); RES=res
s47=open(os.path.join(HERE,"q047_usdchf_monthend.py"),encoding="utf-8").read(); sys.argv=[sys.argv[0],FX]
exec(s47[s47.index("F=sys.argv[1]"):s47.index("def show")]); CHF={r[0]:r[2][1] for r in res}
def form(uj=5000,mex=1.0,aj=1.0,chf=0):
    rr=[(i,d,w,st*(aj if i=="AUDJPY_02" else 1),po,c) for i,d,w,st,po,c in rows]
    ex=collections.defaultdict(float)
    for k in (6,4,1):
        for dd,w in RES[(k,"下げ→HIGH")]:
            x=dt.datetime.fromisoformat(dd+" 21:00:00")-dt.timedelta(hours=k)+dt.timedelta(hours=9); ex[str(x.date())]+=uj*0.95 if w else -uj
    for d,w in CHF.items(): ex[d]+=chf*0.9 if w else -chf
    return pf.series(rr,me,sizing=True,me_stake=10000*mex,extra=ex)
print("形".ljust(44),"本番の倍率 ×3.51: 月平均 / 最大DD / 最悪月".ljust(46),"| DD を 100 万円に揃えた月平均(前半 / 後半)")
for name,kw in (("今の形(v1.29)",{}),("+ 月末 USDCHF(予定)",{"chf":15000}),("+ USDCHF、USDJPY 3 本を 2 倍",{"chf":15000,"uj":10000}),("+ USDCHF、USDJPY 2 倍、月末 3 本 2 倍",{"chf":15000,"uj":10000,"mex":2.0}),("+ 上の全部 + AUDJPY 02:00 を 1.5 倍",{"chf":15000,"uj":10000,"mex":2.0,"aj":1.5}),("(参考)USDJPY 3 本を 3 倍 + 他は上と同じ",{"chf":15000,"uj":15000,"mex":2.0,"aj":1.5})):
    d=form(**kw); a=pf.stats(d,3.51,"2016-12","2026-09"); b=pf.stats(d,1,"2016-12","2026-09"); sc=1000000/b["最大DD"]; c=pf.stats(d,sc,"2016-12","2026-09"); h1=pf.stats(d,sc,"2016-12","2021-12"); h2=pf.stats(d,sc,"2021-12","2026-09")
    print(name.ljust(40),("%8d / %8d / %8d(マイナス月 %d)"%(a["月平均"],a["最大DD"],a["最悪月"],a["マイナス月"])).ljust(44),"| %7d(%d / %d)"%(c["月平均"],h1["月平均"],h2["月平均"]))
