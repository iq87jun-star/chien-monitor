"""Q065: 勝率の低い脚を外し、残りの倍率を上げて最大DD を 100 万円にした場合(v1.29 の形)。ユーザー「勝率下位を外し、他の手法に倍率を配分し落ち込みを100万版にした場合はどうでしょう」。
10 年の勝率: EURGBP 23:00 54.6 / AUDJPY 02:00 56.2 / 月末 AUDUSD 56.8 / USDJPY 00:00 58.2 / 月末 EURUSD 58.5 /(以下 60% 以上)。
どの形も最大DD = 100 万円になる倍率を掛けて月平均を比べる(〜2026-08。USDJPY は Dukascopy の中値)。
使い方: python3 -I q065_drop_low_legs.py <bid の時間足> <ask の時間足>
"""
import sys,os,collections
HERE=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(HERE,"q063_usdjpy_hours.py"),encoding="utf-8").read()
exec(src[src.index("import sys,os,csv"):src.index("def st(v)")].replace("HERE=os.path.dirname(os.path.abspath(__file__)); ",""))
sys.path.insert(0,HERE); rows,me=pf.load()
def uj(ks):
    ex=collections.defaultdict(float)
    for k in ks:
        for dd,w in res[(k,"下げ→HIGH")]:
            x=dt.datetime.fromisoformat(dd+" 21:00:00")-dt.timedelta(hours=k)+dt.timedelta(hours=9); ex[str(x.date())]+=5000*0.95 if w else -5000
    return ex
def form(drop):
    rr=[x for x in rows if x[0] not in drop]; mm=[x for x in me if x[0]+"_ME" not in drop]
    ks=[k for k,n in ((6,"USDJPY_00"),(4,"USDJPY_02"),(1,"USDJPY_05")) if n not in drop]
    return pf.series(rr,mm,sizing=True,extra=uj(ks))
def show(name,drop):
    d=form(drop); a=pf.stats(d,1,"2016-12","2026-09"); sc=1000000/a["最大DD"]; b=pf.stats(d,sc,"2016-12","2026-09"); h1=pf.stats(d,sc,"2016-12","2021-12"); h2=pf.stats(d,sc,"2021-12","2026-09")
    print(name.ljust(40),"倍率 ×%.2f 月平均 %7d 最悪月 %8d マイナス月 %2d | 前半 月 %7d / 後半 月 %7d"%(sc,b["月平均"],b["最悪月"],b["マイナス月"],h1["月平均"],h2["月平均"]))
print("最大DD を 100 万円に揃えた成績(v1.29 の形、2016-12〜2026-08)")
show("今のまま(全部の脚)",set())
show("EURGBP 23:00 を外す",{"EURGBP_N6L"})
show("AUDJPY 02:00 を外す",{"AUDJPY_02"})
show("下位 2 つ(EURGBP・AUDJPY 02:00)を外す",{"EURGBP_N6L","AUDJPY_02"})
show("下位 3 つ(+ 月末 AUDUSD)を外す",{"EURGBP_N6L","AUDJPY_02","AUDUSD_ME"})
show("下位 5 つ(+ USDJPY 00:00・月末 EURUSD)",{"EURGBP_N6L","AUDJPY_02","AUDUSD_ME","USDJPY_00","EURUSD_ME"})
