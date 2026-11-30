# 使い方: python3 q021_common_factor.py - <research の場所> <USDJPY の 1 時間足 csv.gz(プロップ枝 research/data_dukascopy/USDJPY_hour.csv.gz を git show で取り出したもの)>
import sys,json,gzip,csv,collections,math,datetime as dt
S,R=None,sys.argv[2]; sys.path.insert(0,R); import portfolio as P
px={}
for r in csv.DictReader(gzip.open(sys.argv[3],"rt")):
    if float(r["volume"])>0: px[dt.datetime.strptime(r["timestamp"],"%Y-%m-%d %H:%M:%S")]=(float(r["open"]),float(r["close"]))
rows,me=P.load(); aj=json.load(open(f"{R}/data/audjpy02_nydown_10y.json"))
def D(s): return dt.date.fromisoformat(s)
def usd_fri(d):   # 月曜 d の前の金曜: 木 20:00 足の終値 → 金 20:00 足の終値
    f=D(d)-dt.timedelta(days=3); a=px.get(dt.datetime(f.year,f.month,f.day,20)-dt.timedelta(days=1)); b=px.get(dt.datetime(f.year,f.month,f.day,20))
    return (b[1]<a[1]) if a and b and a[1]!=b[1] else None
def usd_ny(d):    # 02:00 JST の日 d: 前日 13:00 足の始値 → 16:00 足の終値
    p=D(d)-dt.timedelta(days=1); a=px.get(dt.datetime(p.year,p.month,p.day,13)); b=px.get(dt.datetime(p.year,p.month,p.day,16))
    return (b[1]<a[0]) if a and b and a[0]!=b[1] else None
usd_nk={d:c for i,d,w,st,po,c in rows if i=="USDJPY_NK"}
def sig(i,d,c,mode):
    """own と usd の信号(None = 不明)"""
    if i.endswith("_N6"): return c, usd_fri(d)
    if i.endswith("_NK"): return c, usd_nk.get(d)
    if i=="AUDJPY_02": return aj.get(d), usd_ny(d)
    return None,None
MUL={"N6":(1.25,.75),"NK":(1.4,.4),"02":(1.25,.75)}
def grp(i): return "N6" if i.endswith("_N6") else "NK" if i.endswith("_NK") else "02" if i=="AUDJPY_02" else None
def ser(use):   # use = usd にそろえる群の集合
    day=collections.defaultdict(float)
    for i,d,w,st,po,c in rows:
        g=grp(i); k=1.0
        if g:
            o,u=sig(i,d,c,None); s_=u if g in use else o
            if s_ is not None: k=MUL[g][0] if s_ else MUL[g][1]
        s=st*k; day[d]+= s*(po-1) if w else -s
    for p_,d,w,m in me: day[d]+= 9000 if w else -10000
    return day
b=P.compare("現行(各通貨自身の信号)",ser(set()))
for nm,u in (("Q021 月曜を USDJPY の金曜に",{"N6"}),("Q022 仲値を USDJPY の run-up に",{"NK"}),("Q023 AUDJPY02 を USDJPY の NY 時間に",{"02"})):
    P.compare(nm,ser(u),b["最大DD"])
# 2x2 と日単位
def tab(g,name):
    c=collections.defaultdict(lambda:[0,0]); miss=0
    for i,d,w,st,po,cc in rows:
        if grp(i)!=g: continue
        o,u=sig(i,d,cc,None)
        if o is None or u is None: miss+=1; continue
        for key in ((o,u),("own",o),("usd",u)):
            c[key][0]+=w; c[key][1]+=1
            hk=(key,"H1" if d<"2021-12" else "H2"); c[hk][0]+=w; c[hk][1]+=1
    f=lambda k: f"{100*c[k][0]/c[k][1]:.1f}%({c[k][1]})" if c[k][1] else "-"
    print(f"== {name} 不明 {miss}")
    print(" 2x2 自身×USD: TT",f((True,True)),"TF",f((True,False)),"FT",f((False,True)),"FF",f((False,False)))
    for s in ("own","usd"):
        d_=lambda h=None:(c[((s,True),h)] if h else c[(s,True)], c[((s,False),h)] if h else c[(s,False)])
        def df(h=None):
            a,b_=d_(h); return 100*(a[0]/a[1]-b_[0]/b_[1])
        print(f"  {s}: あり {f((s,True))} なし {f((s,False))} 差 {df():+.1f} 前半 {df('H1'):+.1f} 後半 {df('H2'):+.1f}")
tab("N6","月曜 3 本(信号 = 金曜下落)"); tab("NK","仲値(信号 = 上げ)"); tab("02","AUDJPY 02:00(信号 = NY 時間に下げ)")
print("== Q024")
def ser24(m3=(1.5,1.0,.5)):
    day=collections.defaultdict(float)
    for i,d,w,st,po,c in rows:
        g=grp(i); k=1.0
        if g:
            o,u=sig(i,d,c,None)
            if g=="02" and o is not None and u is not None: k=m3[0] if (o and u) else m3[2] if (not o and not u) else m3[1]
            elif o is not None: k=MUL[g][0] if o else MUL[g][1]
        s=st*k; day[d]+= s*(po-1) if w else -s
    for p_,d,w,m in me: day[d]+= 9000 if w else -10000
    return day
P.compare("Q024 2 信号 3 段(1.5/1.0/0.5)",ser24(),b["最大DD"])
# 層別
T=[(d,w,aj.get(d),usd_ny(d)) for i,d,w,st,po,c in rows if i=="AUDJPY_02"]; T=[t for t in T if t[2] is not None and t[3] is not None]
def strat(T):
    num=den=0; out=[]
    for o in (True,False):
        a=[t[1] for t in T if t[2]==o and t[3]]; b_=[t[1] for t in T if t[2]==o and not t[3]]
        if not a or not b_: out.append(None); continue
        pa,pb=sum(a)/len(a),sum(b_)/len(b_); p=(sum(a)+sum(b_))/(len(a)+len(b_)); wgt=len(a)*len(b_)/(len(a)+len(b_))
        num+=wgt*(pa-pb); den+=wgt*wgt*p*(1-p)*(1/len(a)+1/len(b_)); out.append(round(100*(pa-pb),1))
    return out, round(num/math.sqrt(den),2)
print("全期間 層別の差(自身あり/なし), z:",strat(T)); print("前半:",strat([t for t in T if t[0]<"2021-12"])); print("後半:",strat([t for t in T if t[0]>="2021-12"]))
FY=lambda d:int(d[:4])+(d[5:7]=="12")
ys=[strat([t for t in T if FY(t[0])==y]) for y in range(2017,2027)]; print("年度別 z:",[y[1] for y in ys], "プラス",sum(1 for y in ys if y[1]>0))
L=[t for t in T if t[0]>="2025-12"]; 
for nm,sel in (("両方",lambda t:t[2] and t[3]),("片方",lambda t:t[2]!=t[3]),("無し",lambda t:not t[2] and not t[3])):
    x=[t[1] for t in T if sel(t)]; y=[t[1] for t in L if sel(t)]; print(nm,f"{100*sum(x)/len(x):.1f}% ({len(x)})  直近12か月 {100*sum(y)/max(1,len(y)):.1f}% ({len(y)})")
