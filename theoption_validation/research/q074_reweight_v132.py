"""Q074: v1.32 の形での配分の見直し。最大DD の分解、7 グループの賭け金の格子(0.5〜2 倍)、仲値 2 段との比較。使い方は full_form_v132.py と同じ引数。"""
import sys,os,csv,gzip,json,math,datetime as dt,collections,glob
HERE=sys.argv[4]; sys.path.insert(0,HERE); import portfolio as pf
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
B=rd(sys.argv[1]); A=rd(sys.argv[2]); M={k:(B[k]+A[k])/2 for k in B if k in A}; Fq=json.load(open(sys.argv[3])); FX=sys.argv[5]
def fx(b,t): return Fq[b].get(t.strftime("%m/%d/%Y %H:%M"))
def driver(t0,t1):
    v=[[fx(b,t) for b in ("USDJPY","EURJPY","GBPJPY","AUDUSD")] for t in (t0,t1)]
    if None in v[0] or None in v[1]: return None
    u,e,g,a=[math.log(y/x) for x,y in zip(v[0],v[1])]
    return -(e+g+a+u)/3 > ((e-u)+(g-u)+a)/3
UJ=collections.defaultdict(float); d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k in (1,4,6):
                e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                if p and q and p<q and j!=p:
                    dr=driver(e-dt.timedelta(hours=4),e); m=1.0 if dr is None else (1.25 if dr else 0.75)
                    UJ[str((e+dt.timedelta(hours=9)).date())]+=10000*m*(0.95 if j>p else -1)
    d+=dt.timedelta(days=1)
# USDCHF 月末(q047 の計算を再利用)
s47=open(os.path.join(HERE,"q047_usdchf_monthend.py"),encoding="utf-8").read(); _argv=sys.argv; sys.argv=[sys.argv[0],FX]
g={"__file__":os.path.join(HERE,"q047_usdchf_monthend.py")}; exec(s47[:s47.index("def show")],g); sys.argv=_argv; CHF={r[0]:r[2][1] for r in g["res"]}
# S&P 前日の騰落
y=json.load(open(sys.argv[6]))["chart"]["result"][0]; cl=[(str(dt.datetime.fromtimestamp(t,dt.timezone.utc).date()),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]
def spx_up(day):
    prev=[i for i,(dd,c) in enumerate(cl) if dd<day]
    if len(prev)<2: return None
    i=prev[-1]; return cl[i][1]>cl[i-1][1]
rows,me=pf.load()
import itertools
G=["月曜","EURGBP","AUDJPY02","仲値","USDJPY","月末3","USDCHF"]
EB=float(os.environ.get("EB","0.025"))
def comp(tier3=True):
    """グループごとの日次損益(1 倍)"""
    c={g:collections.defaultdict(float) for g in G}
    for i,dd,w,st,po,cnd in rows:
        k=1.0; g="月曜" if i.endswith("_N6") else "EURGBP" if i.startswith("EURGBP") else "AUDJPY02" if i=="AUDJPY_02" else "仲値" if i.endswith("_NK") else None
        if g is None: raise SystemExit(i)
        if cnd is not None:
            if g=="月曜": k=1.25 if cnd else 0.75
            if g=="仲値":
                k=1.4 if cnd else 0.4
                if tier3:
                    s=spx_up(dd)
                    if s is not None: k={2:1.5,1:1.0,0:0.0}[int(bool(cnd))+int(bool(s))]
        s_=st*k; c[g][dd]+=s_*(po-1) if w else -s_
        if g=="仲値": c[g][dd]+=s_*po*EB
    for p,dd,w,m in me: c["月末3"][dd]+=10000*0.9 if w else -10000
    for dd,v in UJ.items(): c["USDJPY"][dd]+=v
    for dd,w in CHF.items(): c["USDCHF"][dd]+=15000*0.9 if w else -15000
    return c
C=comp(); days=sorted(set(d for g in G for d in C[g] if "2016-12"<=d<"2026-09"))
import array
V={g:[C[g].get(d,0.0) for d in days] for g in G}
def stat(wt,lo="0",hi="9"):
    cum=pk=dd=0.0; months=set()
    for n,d in enumerate(days):
        if not lo<=d<hi: continue
        x=sum(wt[i]*V[g][n] for i,g in enumerate(G)); cum+=x; pk=max(pk,cum); dd=max(dd,pk-cum); months.add(d[:7])
    return cum/len(months),dd
b=stat([1]*7); print("v1.32(1 倍の基準額): 月 %d DD %d → ×1.67 月 %d DD %d"%(b[0],b[1],b[0]*1.67,b[1]*1.67))
h="2021-12"; e0=(b[0]/b[1],stat([1]*7,"0",h),stat([1]*7,h,"9")); e1=e0[1][0]/e0[1][1]; e2=e0[2][0]/e0[2][1]
# (1) 最大DD の分解
cum=pk=0;pkn=0;best=(0,0,0)
for n,d in enumerate(days):
    cum+=sum(V[g][n] for g in G)
    if cum>pk: pk=cum;pkn=n
    if pk-cum>best[0]: best=(pk-cum,pkn,n)
print("最大DD の期間:",days[best[1]],"→",days[best[2]],"(×1.67 で %d)"%(best[0]*1.67))
for g in G: print("  ",g,"期間中の損益(×1.67) %d / 10 年の月平均(×1.67) %d"%(1.67*sum(V[g][best[1]+1:best[2]+1]),1.67*sum(V[g])/117))

def full(wt,name):
    m,dd=stat(wt); a=stat(wt,"0",h); c=stat(wt,h,"9"); sc=b[1]/dd
    # 上位 3 つの落ち込み・最悪月
    cum=pk=0; pkd=None; out=[]; mon=collections.defaultdict(float)
    for n,d in enumerate(days):
        x=sc*1.67*sum(wt[i]*V[g][n] for i,g in enumerate(G)); cum+=x; mon[d[:7]]+=x
        if cum>pk: pk=cum; pkd=d
        out.append((pk-cum,pkd,d))
    top=[]
    for x in sorted(out,reverse=True):
        if all(x[1]!=t[1] for t in top): top.append(x)
        if len(top)==3: break
    v=list(mon.values()); l3=[mon[k] for k in sorted(mon) if k>="2023-09"]
    print("%s | 全体の倍率 ×%.2f | 月 %d(%+.1f%%)| 前半効率 %.3f 後半 %.3f | 落ち込み上位 %s | 最悪月 %d マイナス月 %d | 直近 3 年 月 %d"%(name,sc*1.67,m*sc*1.67,100*(m/dd/(b[0]/b[1])-1),a[0]/a[1],c[0]/c[1]," / ".join("%d(%s)"%(t[0],t[1][:7]) for t in top),min(v),sum(x<0 for x in v),sum(l3)/len(l3)))
print("EB =",EB,"(4 秒早い開始の上乗せ)。最大DD を v1.32 と同じに揃えた成績")
for wt,name in (([1]*7,"v1.32"),([0.75,1,1,1,1,1,1],"月曜 ×0.75"),([1,1,1,1.5,1,1,1],"仲値 ×1.5"),([0.75,1,1,1.5,1,1,1],"月曜 ×0.75・仲値 ×1.5"),([0.75,1,1,1.5,1,1,1.5],"月曜 ×0.75・仲値 ×1.5・USDCHF ×1.5"),([0.75,1,1,1.25,1,1,1],"月曜 ×0.75・仲値 ×1.25"),([0.5,1,0.5,2,2,2,2],"格子の最上位")):
    full(wt,name)
C2=comp(False); V["仲値"]=[C2["仲値"].get(d,0.0) for d in days]
for wt,name in (([1]*7,"仲値 2 段に戻す"),([0.75,1,1,1.5,1,1,1],"仲値 2 段・月曜 ×0.75・仲値 ×1.5")): full(wt,name)
