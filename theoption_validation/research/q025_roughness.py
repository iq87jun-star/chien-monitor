# 使い方: python3 q025_roughness.py - <research の場所> <円クロスの 1 時間足(bid+ask)の場所> <USDJPY の 1 時間足 csv.gz>
import sys,json,gzip,csv,collections,math,statistics,datetime as dt
S,R=sys.argv[1],sys.argv[2]; sys.path.insert(0,R); import portfolio as P
def daily(bidf,askf=None):
    """21:00 UTC(06:00 JST)区切りの終値。mid が取れれば mid、無ければ bid。"""
    b={r["timestamp"]:float(r["close"]) for r in csv.DictReader(gzip.open(bidf,"rt")) if float(r.get("volume",1) or 1)>0}
    a={}
    if askf:
        try: a={r["timestamp"]:float(r["close"]) for r in csv.DictReader(gzip.open(askf,"rt"))}
        except Exception: a={}
    out={}
    for ts,v in b.items():
        if ts[11:13]=="20":
            out[dt.date.fromisoformat(ts[:10])]=(v+a[ts])/2 if ts in a else v
    return out
def rough(dl):
    """日付 d の朝(d の建て前)に分かる値: d より前の 5 営業日の |騰落| の合計と、その前 250 個の中央値との比較 → True/False/None"""
    ds=sorted(dl); ret={ds[i]:abs(dl[ds[i]]/dl[ds[i-1]]-1) for i in range(1,len(ds))}
    rs=sorted(ret); s5={}
    for i in range(4,len(rs)): s5[rs[i]]=sum(ret[rs[j]] for j in range(i-4,i+1))
    k=sorted(s5); st={}
    import bisect
    def state(d):
        i=bisect.bisect_left(k,d)-1   # d より前の最後の日
        if i<250: return None
        cur=s5[k[i]]; med=statistics.median(s5[k[j]] for j in range(i-250,i))
        return cur>med
    return state
H=sys.argv[3]
st={p:rough(daily(f"{H}/{p}.csv.gz",f"{H}/{p}_ask.csv.gz")) for p in ["EURJPY","AUDJPY","NZDJPY"]}
stU=rough(daily(sys.argv[4]))
rows,me=P.load(); aj=json.load(open(f"{R}/data/audjpy02_nydown_10y.json"))
FY=lambda d:int(d[:4])+(d[5:7]=="12")
def rep(name,sel,sig):
    T=[(d,w,sig(i,d)) for i,d,w,stk,po,c in rows if sel(i)]; T=[t for t in T if t[2] is not None]
    def dd(T):
        day=collections.defaultdict(list)
        for d,w,s in T: day[(d,s)].append(w)
        a=[sum(v)/len(v) for (d,s),v in day.items() if s]; b=[sum(v)/len(v) for (d,s),v in day.items() if not s]
        if len(a)<2 or len(b)<2: return None
        diff=statistics.mean(a)-statistics.mean(b); se=math.sqrt(statistics.variance(a)/len(a)+statistics.variance(b)/len(b))
        return 100*diff, diff/se, len(a), len(b)
    wr=lambda x: f"{100*sum(t[1] for t in x)/len(x):.1f}%({len(x)})"
    A=[t for t in T if t[2]]; B=[t for t in T if not t[2]]; r=dd(T); h1=dd([t for t in T if t[0]<"2021-12"]); h2=dd([t for t in T if t[0]>="2021-12"])
    ys=[dd([t for t in T if FY(t[0])==y]) for y in range(2018,2027)]
    print(f"{name}: 荒い {wr(A)} / 静か {wr(B)} 差 {r[0]:+.1f}pt 日単位z {r[1]:.2f}(日 {r[2]}/{r[3]}) 前半 {h1[0]:+.1f} 後半 {h2[0]:+.1f} 年度別プラス {sum(1 for y in ys if y and y[0]>0)}/{sum(1 for y in ys if y)}", [round(y[0],1) if y else None for y in ys])
rep("Q025 月曜 3 本 × 自身の荒さ",lambda i:i.endswith("_N6"),lambda i,d:st[i[:6]](dt.date.fromisoformat(d)))
for p in ["EURJPY","AUDJPY","NZDJPY"]: rep("   "+p,lambda i,p=p:i==p+"_N6",lambda i,d:st[i[:6]](dt.date.fromisoformat(d)))
rep("Q026 仲値 5 本 × USDJPY の荒さ",lambda i:i.endswith("_NK"),lambda i,d:stU(dt.date.fromisoformat(d)))
rep("(参考)AUDJPY 02:00 × 自身の荒さ",lambda i:i=="AUDJPY_02",lambda i,d:st["AUDJPY"](dt.date.fromisoformat(d)))
