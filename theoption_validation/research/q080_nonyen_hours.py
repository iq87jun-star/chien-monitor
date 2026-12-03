"""Q080: 円を含まない通貨の 23H(1.95 倍、判定 06:00 JST = 21:00 UTC)。建て = 判定の k 時間前(1〜23)、条件 = 建ての前 4 時間に下げた → HIGH / 上げた → LOW。火〜金の商品。
EURAUD・USDCHF = Dukascopy 時間足の中値。GBPAUD と EURAUD(照合)= FXCM の時間足から合成(GBPJPY・EURJPY ÷ (AUDUSD × USDJPY)、判定は 20:55〜20:59 の最後の値)。
NZDUSD は ask の時間足が 2024 年以降しか無く、FXCM にも無いので保留(データ不足)。
事前登録: 全体・前半・後半とも 54.28% 超、z ≥ 3.5、7 割以上の年で損益分岐超、隣の時刻も合格線超。
使い方: python3 -I q080_nonyen_hours.py <q080 の置き場> <q067 キャッシュ> <q039 キャッシュ>
"""
import sys,csv,gzip,json,math,datetime as dt,collections
D,C67,C39=sys.argv[1:4]; BE=1/1.95; h="2021-12"
def rd(f): return {dt.datetime.strptime(r["timestamp"][:19],"%Y-%m-%d %H:%M:%S"):float(r["open"]) for r in csv.DictReader(gzip.open(f,"rt")) if r["high"]!=r["low"]}
SRC={}
for p in ("EURAUD","USDCHF"):
    B=rd(f"{D}/{p}.csv.gz"); A=rd(f"{D}/{p}_ask.csv.gz"); SRC[p+"(Duka)"]={k:(B[k]+A[k])/2 for k in B if k in A}
H=json.load(open(C67)); RAW=json.load(open(C39))
def fx_series(num):
    m={}
    for k,v in H[num].items():
        a=H["AUDUSD"].get(k); u=H["USDJPY"].get(k)
        if a and u and k[14:16]=="00": m[dt.datetime.strptime(k,"%m/%d/%Y %H:%M")]=v/(a*u)
    last={}
    for ts,v in RAW[num].items():
        mm=ts[11:16]
        if "20:55"<=mm<="20:59":
            a=RAW["AUDUSD"].get(ts); u=RAW["USDJPY"].get(ts)
            if a and u:
                d_=dt.datetime.strptime(ts[:10],"%m/%d/%Y")
                if d_ not in last or mm>last[d_][0]: last[d_]=(mm,v/(a*u))
    for d_,(mm,v) in last.items(): m[d_+dt.timedelta(hours=21)]=v   # 判定の値を 21:00 の位置に置く
    return m
SRC["GBPAUD(FXCM)"]=fx_series("GBPJPY"); SRC["EURAUD(FXCM)"]=fx_series("EURJPY")
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); yrs=collections.defaultdict(list)
    for dd,x in v: yrs[dd[:4]].append(x)
    yy=[sum(y)/len(y)>BE for k,y in yrs.items() if len(y)>=30]
    return dict(wr=100*sum(w)/n,a=100*sum(a)/max(1,len(a)),b=100*sum(b)/max(1,len(b)),z=(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n=n,yr=sum(yy),ny=len(yy))
ALL={}
for name,M in SRC.items():
    res=collections.defaultdict(list); d=dt.date(2016,12,1)
    while d<=dt.date(2026,8,28):
        if d.weekday()<4:
            x=dt.datetime(d.year,d.month,d.day,21); j=M.get(x)
            if j:
                for k in range(1,24):
                    e=x-dt.timedelta(hours=k); p=M.get(e); q=M.get(e-dt.timedelta(hours=4))
                    if p and q and p!=q and j!=p: res[(k,"下げ→HIGH" if p<q else "上げ→LOW")].append((str(d),(j>p) if p<q else (j<p)))
        d+=dt.timedelta(days=1)
    R={k:st(v) for k,v in res.items() if len(v)>200}; ALL[name]=R
    print("==",name,"勝率(前半/後半)z")
    for dn in ("下げ→HIGH","上げ→LOW"):
        print(" ",dn," ".join("%02d時 %.1f(%.0f/%.0f)z%.1f"%((21-k+9)%24,R[(k,dn)]["wr"],R[(k,dn)]["a"],R[(k,dn)]["b"],R[(k,dn)]["z"]) for k in range(23,0,-1) if (k,dn) in R))
    ok=[(k,dn) for (k,dn),s in R.items() if min(s["wr"],s["a"],s["b"])>54.28 and s["z"]>=3.5 and s["yr"]>=0.7*s["ny"] and any((kk,dn) in R and R[(kk,dn)]["wr"]>54.28 for kk in (k-1,k+1))]
    near=[(k,dn) for (k,dn),s in R.items() if min(s["wr"],s["a"],s["b"])>54.28 and 2.5<=s["z"]<3.5]
    print("  合格:",[("%02d時"%((21-k+9)%24),dn,round(R[(k,dn)]["wr"],1),round(R[(k,dn)]["z"],1),R[(k,dn)]["n"],"%d/%d 年"%(R[(k,dn)]["yr"],R[(k,dn)]["ny"])) for k,dn in sorted(ok,reverse=True)])
    print("  惜しい:",[("%02d時"%((21-k+9)%24),dn,round(R[(k,dn)]["wr"],1),round(R[(k,dn)]["z"],1)) for k,dn in sorted(near,reverse=True)])
