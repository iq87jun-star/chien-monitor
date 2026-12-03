"""Q073: 05:00 JST 建て・06:00 判定の 23H HIGH を、USDJPY 以外の円クロス(EURJPY・GBPJPY・AUDJPY)で。条件 = 建ての前 4 時間に自身が下げた日だけ。火〜金。
FXCM の中値: 建て = 20:00 UTC、基準 = 16:00 UTC、判定 = 20:55〜20:59 UTC の最後の値。AUDJPY = AUDUSD × USDJPY。USDJPY も同じデータで出して照合(Q063: FXCM 62.9%)。
事前登録: 全体・前半・後半とも 54.28% 超、日単位 z ≥ 3.0、年度別 7/10。通れば 現行 + USDJPY 3 本(各 10,000)に 10,000 で足して、DD を揃えた月平均 +3% 以上・前半後半とも効率が上がること。
使い方: python3 -I q073_yen_cross_0500.py <q067 キャッシュ(時間足)> <q039 キャッシュ(20:50〜20:59 の分足)> <Dukascopy USDJPY bid> <同 ask>
"""
import sys,os,json,math,csv,gzip,datetime as dt,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
Hh=json.load(open(sys.argv[1])); RAW=json.load(open(sys.argv[2])); BE=1/1.95; h="2021-12"
def last2059(b):
    R={}
    for ts,v in RAW[b].items():
        mm=ts[11:16]
        if "20:55"<=mm<="20:59":
            d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]
            if d not in R or mm>R[d][0]: R[d]=(mm,v)
    return {d:v for d,(m,v) in R.items()}
CL={b:last2059(b) for b in ("USDJPY","EURJPY","GBPJPY","AUDUSD")}
def px(c,d,hh):
    k=d.strftime("%m/%d/%Y")+" %02d:00"%hh
    if c=="AUDJPY":
        a=Hh["AUDUSD"].get(k); u=Hh["USDJPY"].get(k); return a*u if a and u else None
    return Hh[c].get(k)
def cl(c,d):
    if c=="AUDJPY":
        a=CL["AUDUSD"].get(str(d)); u=CL["USDJPY"].get(str(d)); return a*u if a and u else None
    return CL[c].get(str(d))
T=collections.defaultdict(list)
d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        for c in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
            for e in (20,17,15):
                p=px(c,d,e); q=px(c,d,e-4); j=cl(c,d)
                if p and q and j and p<q and j!=p: T[(c,e)].append((str(d),j>p))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w)
    yrs=collections.defaultdict(list)
    for dd,x in v: yrs[dd[:4]].append(x)
    ok=sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026")
    return 100*sum(w)/n,100*sum(a)/len(a),100*sum(b)/len(b),(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n,ok
print("建て 05:00 / 02:00 / 00:00 JST(火〜金・直前 4 時間に下げた日だけ HIGH)。勝率(前半/後半) z n 年")
for c in ("USDJPY","EURJPY","GBPJPY","AUDJPY"):
    print(c," | ".join("%s %.1f(%.1f/%.1f) z%.1f n%d %d/10"%(({20:"05:00",17:"02:00",15:"00:00"}[e],)+st(T[(c,e)])) for e in (20,17,15)))
u=dict(T[("USDJPY",20)])
for c in ("EURJPY","GBPJPY","AUDJPY"):
    m=dict(T[(c,20)]); both=[x for x in m if x in u]
    print("%s 05:00 と USDJPY 05:00: 同じ日に両方 %d 日(%.0f%%)、勝ち負けの一致 %.0f%%"%(c,len(both),100*len(both)/len(m),100*sum(m[x]==u[x] for x in both)/len(both)))
# 配分: 基準 = 現行 + USDJPY 3 本(Dukascopy の中値、各 10,000、〜2026-08)
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if float(r["volume"])>0}
B=rd(sys.argv[3]); A=rd(sys.argv[4]); M={k:(B[k]+A[k])/2 for k in B if k in A}
base=collections.defaultdict(float); d=dt.date(2016,12,1)
while d<=dt.date(2026,8,28):
    if d.weekday()<4:
        x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
        if j:
            for k in (1,4,6):
                e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                if p and q and p<q and j!=p: base[str((e+dt.timedelta(hours=9)).date())]+=10000*(0.95 if j>p else -1)
    d+=dt.timedelta(days=1)
rows,me=pf.load()
def stats(ex,lo="2016-12",hi="2026-09"): return pf.stats(pf.series(rows,me,sizing=True,extra=ex),1,lo,hi)
def add(keys,stake=10000):
    ex=collections.defaultdict(float,base)
    for key in keys:
        for dd,w in T[key]:
            if dd<="2026-08-28": ex[str(dt.date.fromisoformat(dd)+dt.timedelta(days=1))]+=stake*(0.95 if w else -1)
    return ex
b0=stats(base); print("\n基準(現行 + USDJPY 3 本): 月 %d DD %d"%(b0["月平均"],b0["最大DD"]))
for keys,name in (([("EURJPY",20)],"+ EURJPY 05:00"),([("GBPJPY",20)],"+ GBPJPY 05:00"),([("AUDJPY",20)],"+ AUDJPY 05:00"),([("GBPJPY",20),("AUDJPY",20)],"+ GBPJPY と AUDJPY 05:00"),([("EURJPY",20),("GBPJPY",20),("AUDJPY",20)],"+ 3 通貨 05:00")):
    ex=add(keys); t=stats(ex); s=""
    for lo,hi,lab in (("2016-12","2021-12","前半"),("2021-12","2026-09","後半")):
        a=stats(ex,lo,hi); b=stats(base,lo,hi); s+=" %s 効率 %.3f(基準 %.3f)"%(lab,a["月平均"]/a["最大DD"],b["月平均"]/b["最大DD"])
    print(name.ljust(26),"月 %d DD %d 最悪月 %d → DD を揃えた月平均 %+.1f%% |%s"%(t["月平均"],t["最大DD"],t["最悪月"],100*(t["月平均"]*b0["最大DD"]/t["最大DD"]/b0["月平均"]-1),s))
