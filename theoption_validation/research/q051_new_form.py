"""Q051: 新しい形(現行 + USDJPY 02:00[下げた日だけ・基準額 5,000] + 月末の USDCHF[基準額 15,000])の 10 年の成績。50 万円版(×1.67)と 100 万円版(×3.51)。
使い方: python3 -I q051_new_form.py <FXCM の置き場> <q039 キャッシュ> <q049 キャッシュ>
"""
import sys,os,json,datetime as dt,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
F,C1,C2=sys.argv[1:4]
# 月末の USDCHF(q047 と同じ計算。+1 分建て)
src=open(os.path.join(HERE,"q047_usdchf_monthend.py"),encoding="utf-8").read(); sys.argv=[sys.argv[0],F]
exec(src[src.index("import sys,os,csv"):src.index("def show")])
chf={r[0]:(15000*0.9 if r[2][1] else -15000) for r in res}
# USDJPY 02:00(13→17 UTC に下げた日だけ)
RAW=json.load(open(C1)); H=json.load(open(C2)); R={}
for ts,v in RAW["USDJPY"].items():
    mm=ts[11:16]
    if mm[:2]=="20" and mm>="20:55":
        d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]
        if d not in R or mm>R[d][0]: R[d]=(mm,v)
uj={}; d=dt.date(2016,12,1)
while d<=dt.date(2026,11,27):
    if d.weekday()<4:
        k=d.strftime("%m/%d/%Y"); a=H["USDJPY"].get(k+" 13:00"); b=H["USDJPY"].get(k+" 17:00"); c=R.get(str(d))
        if a and b and c and b<a: uj[str(d+dt.timedelta(days=1))]=5000*0.95 if c[1]>b else -5000
    d+=dt.timedelta(days=1)
rows,me=pf.load()
def form(u,c):
    ex=collections.defaultdict(float)
    if u:
        for k,v in uj.items(): ex[k]+=v
    if c:
        for k,v in chf.items(): ex[k]+=v
    return pf.series(rows,me,sizing=True,extra=ex)
forms=[("今の脚",form(0,0)),("+ USDJPY 02:00",form(1,0)),("+ USDJPY 02:00 + 月末 USDCHF",form(1,1))]
for sc,lab in ((1.67,"50 万円版(×1.67)"),(3.51,"100 万円版(×3.51)")):
    print("\n==",lab)
    for n,dser in forms:
        s=pf.stats(dser,sc); print(n.ljust(28),"月平均 %8d 最悪月 %9d 最大DD %8d マイナス月 %d/%d"%(s["月平均"],s["最悪月"],s["最大DD"],s["マイナス月"],s["月数"]))
    yr=collections.defaultdict(float)
    for k,v in forms[2][1].items():
        if "2016-12"<=k<"2026-12": yr[k[:4]]+=v*sc
    print("年別(新しい形):"," ".join("%s %+d万"%(y,round(v/10000)) for y,v in sorted(yr.items())))
    tot=sum(yr.values()); print("10 年合計 %+d 万円"%round(tot/10000))
