"""採用中の脚ごとの本数と勝率(10 年、本番の条件で実際に買う分だけ)。q105_full_with_new.py の前半を再利用。
使い方: q105_full_with_new.py と同じ(環境変数 EA_ARGS・UJ_CACHE も同じ)
"""
import sys,os,collections
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q105_full_with_new.py"),encoding="utf-8").read(); exec(src[:src.index("def line(")])
H="2021-12"; R=collections.defaultdict(list)   # 脚 -> [(日, 勝ち)]
def ok(d_): return "2016-12"<=d_<"2026-09"
spx_up=q["spx_up"]
for i_,dd,w,st,po,c in q["rows"]:
    if not ok(dd): continue
    if i_.endswith("_NK"):
        if c is None: R["仲値 "+i_[:6]].append((dd,w)); continue
        s=spx_up(dd); n_=int(bool(c))+(int(bool(s)) if s is not None else 1)
        if s is not None and n_==0: continue
        R["仲値 "+i_[:6]].append((dd,w)); R["  うち条件 %d つ"%n_ if s is not None else "  うち株価不明"].append((dd,w)); continue
    name="月曜 "+i_[:6] if i_.endswith("_N6") else "EURGBP 夜" if i_.startswith("EURGBP") else "AUDJPY 02:00"
    R[name].append((dd,w))
for p,dd,w,m in q["me"]:
    if ok(dd): R["月末の直前 3 本"].append((dd,w))
for dd,w in q["CHF"].items():
    if ok(dd): R["月末の直前 USDCHF"].append((dd,w))
M,driver=q["M"],q["driver"]; d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k,nm in ((6,"USDJPY 00:00"),(4,"USDJPY 02:00"),(1,"USDJPY 05:00")):
                e_=x-dt.timedelta(hours=k); p=M.get(e_); q4=M.get(e_-dt.timedelta(hours=4))
                if p and q4 and p<q4 and j!=p: R[nm].append((str((e_+dt.timedelta(hours=9)).date()),j>p))
    d+=dt.timedelta(days=1)
for dd,w,a,_ in e["rows"]:
    if a is True and dd<="2026-08-28" and ok(dd): R["EURAUD 08:00"].append((dd,bool(w)))
for d_,x in ME:
    if x>0.025 and str(d_)<="2026-08-31" and ok(str(d_)):
        fx=fixt(d_)
        for p in USD:
            b_,c_=at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
            if b_ and c_: R["月末の直後 4 本"].append((str(d_),bool(won(p,b_,c_))))
        b_=atu(fx); c_=next((atu(fx+dt.timedelta(hours=1,minutes=i)) for i in range(4) if atu(fx+dt.timedelta(hours=1,minutes=i))),None)
        if b_ and c_: R["月末の直後 USDJPY"].append((str(d_),round(c_,3)>round(b_,3)))
def wr(v): return (100*sum(w for _,w in v)/len(v)) if v else float("nan")
print("脚 | 本数 | 年あたり | 勝率 | 前半 | 後半 | 勝ち越した年")
for k,v in R.items():
    a=[t for t in v if t[0]<H]; b=[t for t in v if t[0]>=H]; yrs=collections.defaultdict(list)
    for t in v: yrs[t[0][:4]].append(t[1])
    print("%s | %d | %.0f | %.1f | %.1f | %.1f | %d/%d"%(k,len(v),len(v)/9.75,wr(v),wr(a),wr(b),sum(sum(y)/len(y)>0.5 for y in yrs.values()),len(yrs)))
