"""Q050: 通貨の指数の強弱(Q049)を他へ転用する。ユーザー「強弱を他に転用できませんか」。
(A) 02:00 JST HIGH を円クロス 6 通貨で: 13→17 UTC に円の指数が上げた日だけ / 相手通貨の指数の向きで分ける。火〜金(現行の AUDJPY 02:00 と同じ日)。判定 20:59 UTC。
(B) 仲値 5 本(LOW): 09:30 → 09:54 の「ペア自身の上げ」(現行)と「円の指数の下げ(円売り)」「相手通貨の指数の上げ」を比べる。10 年の取引記録に付ける。
事前登録: (A) 円高の日の HIGH が AUDJPY より高く前半・後半とも合格線 54.28% 超の通貨があれば、通貨の入れ替え・追加の候補(同じ日の重ね掛けになる点は別に確認)。
          (B) 指数の信号の差が現行より大きく、前半・後半とも同じ向きなら置き換えの候補。
使い方: python3 -I q050_index_transfer.py <FXCM の置き場> <q039 キャッシュ> <q049 キャッシュ> <仲値用キャッシュ>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,C1,C2,C3=sys.argv[1:5]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
BASE=("USDJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD")
RAW=json.load(open(C1)); H=json.load(open(C2))
if os.path.exists(C3): N=json.load(open(C3))
else:
    N={}
    for b in BASE:
        m={}
        for f in glob.glob(f"{F}/{b}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][11:16] in ("00:30","00:54"): m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        N[b]=m
    json.dump(N,open(C3,"w"))
def close2059(b):
    R={}
    for ts,v in RAW[b].items():
        mm=ts[11:16]
        if mm[:2]=="20" and mm>="20:55":
            d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]
            if d not in R or mm>R[d][0]: R[d]=(mm,v)
    return {d:v for d,(m,v) in R.items()}
CL={b:close2059(b) for b in BASE}
def vals(get):
    p={b:get(b) for b in BASE}
    if None in p.values(): return None
    return {"USD":0.0,"JPY":-math.log(p["USDJPY"]),"EUR":math.log(p["EURUSD"]),"GBP":math.log(p["GBPUSD"]),"AUD":math.log(p["AUDUSD"]),"CHF":-math.log(p["USDCHF"]),"CAD":-math.log(p["USDCAD"])}
def idx(v0,v1,c):
    ch={k:v1[k]-v0[k] for k in v0}; return ch[c]-sum(x for k,x in ch.items() if k!=c)/6
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
h="2021-12"
print("== (A) 02:00 JST HIGH(火〜金)× 13→17 UTC の指数。損益分岐 51.28 / 合格線 54.28")
A=collections.defaultdict(list)
d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:   # UTC 月〜木 = JST 火〜金 の 02:00
        k=d.strftime("%m/%d/%Y"); v0=vals(lambda b:H[b].get(k+" 13:00")); v1=vals(lambda b:H[b].get(k+" 17:00")); v2=vals(lambda b:CL[b].get(str(d)))
        if v0 and v1 and v2:
            j=idx(v0,v1,"JPY")
            for c in ("USD","EUR","GBP","AUD","CHF","CAD"):
                e=v1[c]-v1["JPY"]; x=v2[c]-v2["JPY"]; own=(v1[c]-v1["JPY"])-(v0[c]-v0["JPY"])
                A[c].append((str(d),x>e,j>0,idx(v0,v1,c)<0,own<0))
    d+=dt.timedelta(days=1)
print("通貨".ljust(8),"条件なし".ljust(12),"円高の日(前半/後半)".ljust(30),"円高でない日".ljust(12),"自身が下げた日".ljust(14),"円高 かつ 相手は安くない".ljust(14))
for c,s in A.items():
    y=[r for r in s if r[2]]
    print((c+"JPY").ljust(8),wr([r[1] for r in s]).ljust(12),(wr([r[1] for r in y])+" ("+wr([r[1] for r in y if r[0]<h])+" / "+wr([r[1] for r in y if r[0]>=h])+")").ljust(44),wr([r[1] for r in s if not r[2]]).ljust(12),wr([r[1] for r in s if r[4]]).ljust(14),wr([r[1] for r in s if r[2] and not r[3]]))
days=collections.defaultdict(dict)
for c,s in A.items():
    for r in s:
        if r[2]: days[r[0]][c]=r[1]
cs=list(A); print("円高の日の同日相関(AUDJPY との勝ち負けの一致率):",{c+"JPY":"%.0f%%"%(100*sum(v[c]==v["AUD"] for v in days.values() if c in v and "AUD" in v)/max(1,sum(1 for v in days.values() if c in v and "AUD" in v))) for c in cs if c!="AUD"})
print("\n== (B) 仲値 5 本(LOW)× 09:30 → 09:54 の指数")
rows=json.load(open(f"{D}/trades_nakane_10y.json")); B=[]
for i,dd,w,st,po,c in rows:
    day=dt.date.fromisoformat(dd); k=day.strftime("%m/%d/%Y"); v0=vals(lambda b:N[b].get(k+" 00:30")); v1=vals(lambda b:N[b].get(k+" 00:54"))
    if v0 is None or v1 is None or c is None: continue
    base=i[:3]; B.append((dd,w,c,idx(v0,v1,"JPY")<0,idx(v0,v1,base)>0))
B.sort(key=lambda r:r[0]); hb=B[len(B)//2][0]
def diff(s,fn):
    a=[r[1] for r in s if fn(r)]; b=[r[1] for r in s if not fn(r)]
    return 100*sum(a)/len(a)-100*sum(b)/len(b)
print("n",len(B),"全体",wr([r[1] for r in B]),"前半/後半の境",hb)
for lab,fn in (("現行: ペア自身が上げ",lambda r:r[2]),("円の指数が下げ(円売り)",lambda r:r[3]),("相手通貨の指数が上げ",lambda r:r[4]),("円売り かつ 自身が上げ",lambda r:r[2] and r[3])):
    print(lab.ljust(24),"あり",wr([r[1] for r in B if fn(r)]),"なし",wr([r[1] for r in B if not fn(r)]),"差 %+.1f | 前半 %+.1f 後半 %+.1f"%(diff(B,fn),diff([r for r in B if r[0]<hb],fn),diff([r for r in B if r[0]>=hb],fn)))
print("自身が上げた日の内訳: 円売りが主因(円の指数↓・相手↑でない)",wr([r[1] for r in B if r[2] and r[3] and not r[4]]),"/ 相手高が主因",wr([r[1] for r in B if r[2] and not r[3] and r[4]]),"/ 両方",wr([r[1] for r in B if r[2] and r[3] and r[4]]))
print("\n== (A) の続き: 円高の日だけ 02:00 HIGH を足した場合(基準額 5,000、現行の形に追加。10 年)")
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import portfolio as pf
prow,me=pf.load(); cur=pf.series(prow,me,sizing=True); a0=pf.compare("現行",cur); B0=a0["最大DD"]
for c in ("USD","EUR","GBP","CHF","CAD"):
    ex={}
    for r in A[c]:
        if r[2]:
            jd=str(dt.date.fromisoformat(r[0])+dt.timedelta(days=1)); ex[jd]=5000*0.95 if r[1] else -5000
    pf.compare("現行 + %sJPY 02:00(円高の日)"%c,pf.series(prow,me,sizing=True,extra=ex),B0)
ex={}
for c in ("USD","EUR"):
    for r in A[c]:
        if r[2]:
            jd=str(dt.date.fromisoformat(r[0])+dt.timedelta(days=1)); ex[jd]=ex.get(jd,0)+(2500*0.95 if r[1] else -2500)
pf.compare("現行 + USDJPY・EURJPY 各 2,500",pf.series(prow,me,sizing=True,extra=ex),B0)
u=[r for r in A["USD"] if r[2]]; by=collections.defaultdict(list)
for r in u: by[r[0][:4]].append(r[1])
print("USDJPY 円高の日 年別:",{y:"%.0f%%(%d)"%(100*sum(v)/len(v),len(v)) for y,v in sorted(by.items())})
q=1/1.95; w=[r[1] for r in u]; print("USDJPY 円高の日 z(対 損益分岐) %.2f"%((sum(w)/len(w)-q)/math.sqrt(q*(1-q)/len(w))))
print("\n== USDJPY 02:00 HIGH: 条件の比較(円の指数 / USDJPY 自身の下げ)")
s=A["USD"]
for lab,fn in (("円の指数が上げ",lambda r:r[2]),("USDJPY 自身が下げ",lambda r:r[4]),("両方",lambda r:r[2] and r[4]),("どちらか",lambda r:r[2] or r[4])):
    y=[r for r in s if fn(r)]; n=[r for r in s if not fn(r)]
    ex={str(dt.date.fromisoformat(r[0])+dt.timedelta(days=1)):(5000*0.95 if r[1] else -5000) for r in y}
    st=pf.stats(pf.series(prow,me,sizing=True,extra=ex))
    print(lab.ljust(16),"あり",wr([r[1] for r in y]),"(前半",wr([r[1] for r in y if r[0]<h]),"後半",wr([r[1] for r in y if r[0]>=h]),") なし",wr([r[1] for r in n]),"| 足すと 月 %d DD %d 最悪月 %d → DD を揃えた月平均 %d"%(st["月平均"],st["最大DD"],st["最悪月"],st["月平均"]*B0/st["最大DD"]))
for stake in (5000,7500,10000):
    ex={str(dt.date.fromisoformat(r[0])+dt.timedelta(days=1)):(stake*0.95 if r[1] else -stake) for r in s if r[4]}
    st=pf.stats(pf.series(prow,me,sizing=True,extra=ex)); print("USDJPY 自身が下げ・基準額 %d: 月 %d DD %d 最悪月 %d → DD を揃えた月平均 %d"%(stake,st["月平均"],st["最大DD"],st["最悪月"],st["月平均"]*B0/st["最大DD"]))
