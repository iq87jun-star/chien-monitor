"""Q060: 勝率 60% 以上の脚に絞り、高い脚に賭け金の比重を寄せた場合の 10 年の成績。ユーザー「60%以上に絞り、高いものに倍率の比重をふって調整した場合期待値はどうなりますか」。
基準 = 新しい形(現行 + USDJPY 02:00 + 月末 USDCHF)。絞る = AUDJPY 02:00(56.2%)・EURGBP 23:00(54.6%)・月末 EURUSD(58.5%)・月末 AUDUSD(56.8%)を外す。
比重 = 各脚の賭け金 ×(その脚の期待値 ÷ 残した脚の期待値の平均)。強い比重 = その 2 乗。全て最大DD を 100 万円に揃えて比べる。
注意: 勝率の順位と比重を同じ 10 年のデータで決めるので、成績は実力より良く出る(後付け)。前半で決めて後半で試す版も出す。
使い方: python3 -I q060_top_legs.py <FXCM> <q039 キャッシュ> <q049 キャッシュ>
"""
import sys,os,collections
HERE=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(HERE,"q051_new_form.py"),encoding="utf-8").read()
exec(src[src.index("import sys,os,json"):src.index("rows,me=pf.load()")]); rows,me=pf.load()
EV={"GBPUSD_ME":41.3,"USDCHF_ME":34.5,"CHFJPY_NK":21.6,"EURJPY_NK":17.5,"USDJPY_NK":17.3,"CADJPY_NK":17.3,"GBPJPY_NK":16.9,"EURJPY_N6":23.0,"AUDJPY_N6":20.8,"USDJPY_02":17.6,"NZDJPY_N6":17.3,"EURUSD_ME":11.2,"AUDUSD_ME":7.9,"AUDJPY_02":9.7,"EURGBP_N6L":6.5}
DROP={"AUDJPY_02","EURGBP_N6L","EURUSD_ME","AUDUSD_ME"}
def build(w):   # w: 脚 -> 倍率(0 で外す)
    day=collections.defaultdict(float)
    for i,d,win,st,po,c in rows:
        k=w.get(i,1.0)
        if not k: continue
        z=1.0
        if c is not None:
            if i.endswith("_N6"): z=1.25 if c else 0.75
            if i.endswith("_NK"): z=1.4 if c else 0.4
            if i=="AUDJPY_02": z=1.0
        s=st*k*z; day[d]+=s*(po-1) if win else -s
    for p,d,win,m in me:
        k=w.get(p+"_ME",1.0); day[d]+=k*(10000*0.9 if win else -10000)
    for d,v in uj.items(): day[d]+=v*w.get("USDJPY_02",1.0)
    for d,v in chf.items(): day[d]+=v*w.get("USDCHF_ME",1.0)
    return day
def show(name,w):
    d=build(w); a=pf.stats(d); sc=1000000/a["最大DD"]; b=pf.stats(d,sc); h1=pf.stats(d,sc,"2016-12","2021-12"); h2=pf.stats(d,sc,"2021-12","2026-12")
    print(name.ljust(34),"月平均 %7d 最悪月 %8d マイナス月 %2d | 前半 月 %7d DD %7d / 後半 月 %7d DD %7d | 倍率 ×%.2f"%(b["月平均"],b["最悪月"],b["マイナス月"],h1["月平均"],h1["最大DD"],h2["月平均"],h2["最大DD"],sc))
keep=[k for k in EV if k not in DROP]; mean=sum(EV[k] for k in keep)/len(keep)
print("最大DD を 100 万円に揃えた 10 年の成績")
show("新しい形(今の方針)",{})
show("60% 未満の 4 脚を外すだけ",{k:0 for k in DROP})
show("外す + 期待値に比例した比重",{**{k:0 for k in DROP},**{k:EV[k]/mean for k in keep}})
show("外す + 強い比重(期待値の 2 乗)",{**{k:0 for k in DROP},**{k:(EV[k]/mean)**2 for k in keep}})
show("外さず、全脚に期待値の比重",{k:EV[k]/(sum(EV.values())/len(EV)) for k in EV})
print("比重(期待値に比例):",{k:round(EV[k]/mean,2) for k in keep})
