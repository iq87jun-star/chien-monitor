"""Q061: 本数の多い脚(AUDJPY 02:00・EURGBP 23:00)の勝率を上げる手立て。ユーザー「N数上位順を教えてください。その上位勝率を上げる手立てはありませんか」。
(A) AUDJPY 02:00: 円の指数(Q049)を使う形の比較 — 現行(自身の下げ ×1.25 / ×0.75)/ 円の指数で ×1.25 / ×0.75 / 円の指数で ×1.5 / ×0.5 / 円高の日だけ(×1.5、他は見送り)。現行の形に入れて最大DD を揃えた月平均。
(B) EURGBP 23:00 LOW: 通貨の指数(07:00 → 14:00 UTC = ロンドン朝 → 建て)で分ける — ポンドの指数が下げ / ユーロの指数が上げ / EURGBP 自身が上げ。
事前登録: (A) DD を揃えた月平均が現行より 2% 以上増え、前半・後半とも効率が上がる形があれば提案(Q049 の追跡を前倒し)。(B) 「あり − なし」の勝率差 5pt 以上、前半・後半とも同じ向き、z 2.5 以上。
使い方: python3 -I q061_top_n_legs.py <FXCM> <q049 キャッシュ> <EURGBP 用キャッシュ>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
F,C2,C3=sys.argv[1:4]; D=os.path.join(HERE,"data"); BASE=("USDJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD")
H=json.load(open(C2))
if os.path.exists(C3): G=json.load(open(C3))
else:
    G={}
    for b in BASE:
        m={}
        for f in glob.glob(f"{F}/{b}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][11:16] in ("07:00","14:00","10:00"): m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        G[b]=m
    json.dump(G,open(C3,"w"))
def vals(src,k,t):
    p={b:src[b].get(k+" "+t) for b in BASE}
    if None in p.values(): return None
    return {"USD":0.0,"JPY":-math.log(p["USDJPY"]),"EUR":math.log(p["EURUSD"]),"GBP":math.log(p["GBPUSD"]),"AUD":math.log(p["AUDUSD"]),"CHF":-math.log(p["USDCHF"]),"CAD":-math.log(p["USDCAD"])}
def idx(v0,v1,c):
    ch={k:v1[k]-v0[k] for k in v0}; return ch[c]-sum(x for k,x in ch.items() if k!=c)/6
rows,me=pf.load()
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
# (A)
flag={}
for i,d,w,st,po,c in rows:
    if i!="AUDJPY_02": continue
    u=dt.date.fromisoformat(d)-dt.timedelta(days=1); k=u.strftime("%m/%d/%Y"); v0=vals(H,k,"13:00"); v1=vals(H,k,"17:00")
    flag[d]=None if (v0 is None or v1 is None) else idx(v0,v1,"JPY")>0
def variant(fn):
    rr=[]
    for i,d,w,st,po,c in rows:
        if i=="AUDJPY_02":
            k=fn(c,flag.get(d))
            if k>0: rr.append((i,d,w,st*k,po,None))
        else: rr.append((i,d,w,st,po,c))
    return pf.series(rr,me,sizing=True)
base=variant(lambda c,j:1.25 if c else 0.75 if c is False else 1.0); b0=pf.stats(base); B=b0["最大DD"]
print("(A) AUDJPY 02:00 の形(現行の形に入れた 10 年。基準額 1 倍)")
for name,fn in (("現行: 自身の下げ ×1.25 / ×0.75",lambda c,j:1.25 if c else 0.75 if c is False else 1.0),("円の指数で ×1.25 / ×0.75",lambda c,j:1.0 if j is None else 1.25 if j else 0.75),("円の指数で ×1.5 / ×0.5",lambda c,j:1.0 if j is None else 1.5 if j else 0.5),("円高の日だけ ×1.5(他は見送り)",lambda c,j:1.0 if j is None else 1.5 if j else 0.0),("円高の日だけ ×2.0(他は見送り)",lambda c,j:1.0 if j is None else 2.0 if j else 0.0),("自身も円の指数も: 2 つ ×1.5 / 1 つ ×1.0 / なし ×0.5",lambda c,j:1.0 if j is None or c is None else 0.5+0.5*bool(c)+0.5*bool(j))):
    d=variant(fn); a=pf.stats(d); h1=pf.stats(d,1,"2016-12","2021-12"); h2=pf.stats(d,1,"2021-12","2026-12")
    print(name.ljust(40),"月 %7d DD %7d 最悪月 %8d → DD を揃えた月平均 %+.1f%% | 効率 前半 %.3f 後半 %.3f"%(a["月平均"],a["最大DD"],a["最悪月"],100*(a["月平均"]*B/a["最大DD"]/b0["月平均"]-1),h1["月平均"]/h1["最大DD"],h2["月平均"]/h2["最大DD"]))
t=[(d,w) for i,d,w,st,po,c in rows if i=="AUDJPY_02" and flag.get(d) is True]; print("円高の日だけの勝率",wr([w for d,w in t]),"前半",wr([w for d,w in t if d<"2021-12"]),"後半",wr([w for d,w in t if d>="2021-12"]))
# (B)
print("\n(B) EURGBP 23:00 LOW × 通貨の指数(07:00 → 14:00 UTC)")
T=[]
for i,d,w,st,po,c in rows:
    if i!="EURGBP_N6L": continue
    k=dt.date.fromisoformat(d).strftime("%m/%d/%Y"); v0=vals(G,k,"07:00"); v1=vals(G,k,"14:00")
    if v0 is None or v1 is None: continue
    own=(v1["EUR"]-v1["GBP"])-(v0["EUR"]-v0["GBP"]); T.append((d,w,idx(v0,v1,"GBP")<0,idx(v0,v1,"EUR")>0,own>0,idx(v0,v1,"USD")>0))
T.sort(); h=T[len(T)//2][0]
def z(a,b):
    p=(sum(a)+sum(b))/(len(a)+len(b)); return (sum(a)/len(a)-sum(b)/len(b))/math.sqrt(p*(1-p)*(1/len(a)+1/len(b)))
print("n",len(T),"全体",wr([t[1] for t in T]))
for lab,k in (("ポンドの指数が下げ",2),("ユーロの指数が上げ",3),("EURGBP 自身が上げ",4),("ドルの指数が上げ",5)):
    a=[t[1] for t in T if t[k]]; b=[t[1] for t in T if not t[k]]
    d=lambda s:100*(sum(t[1] for t in s if t[k])/max(1,sum(1 for t in s if t[k]))-sum(t[1] for t in s if not t[k])/max(1,sum(1 for t in s if not t[k])))
    print(lab.ljust(16),"あり",wr(a),"なし",wr(b),"差 %+.1f | 前半 %+.1f 後半 %+.1f | z %.2f"%(d(T),d([t for t in T if t[0]<h]),d([t for t in T if t[0]>=h]),z(a,b)))
