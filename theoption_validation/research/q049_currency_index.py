"""Q049: 通貨インデックス(1 通貨の強弱)を強弱の信号に使えるか。ユーザー「通貨インデックスは使用できませんか」。
7 通貨(USD・JPY・EUR・GBP・AUD・CHF・CAD)の対ドルの対数値から、通貨 c の指数 = c の値 − 他 6 通貨の平均(等加重)。FXCM 1 分足の中値。
月曜 3 本: 金曜の騰落(木曜 20:59 → 金曜 20:59 UTC)。AUDJPY 02:00: 当日 13:00 → 17:00 UTC の騰落。
比べる信号: (現行)そのペア自身が下げ / 円の指数が上げ(円高)/ 相手通貨の指数が下げ / 円高かつ相手安。
事前登録: 指数の信号の「あり − なし」の勝率差が、現行の信号より大きく、前半・後半とも同じ向きなら置き換え・追加の候補。
使い方: python3 -I q049_currency_index.py <FXCM の置き場> <q039 のキャッシュ.json> <13時・17時のキャッシュ.json>
"""
import sys,os,csv,gzip,glob,json,math,datetime as dt,collections
F,C1,C2=sys.argv[1:4]; D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
BASE=("USDJPY","AUDUSD","EURUSD","GBPUSD","USDCHF","USDCAD")
RAW=json.load(open(C1))
if os.path.exists(C2): H=json.load(open(C2))
else:
    H={}
    for b in BASE:
        m={}
        for f in glob.glob(f"{F}/{b}_*.csv.gz"):
            try:
                for r in csv.reader(gzip.open(f,"rt")):
                    if r[0][11:16] in ("13:00","17:00"): m[r[0][:16]]=(float(r[1])+float(r[5]))/2
            except Exception: pass
        H[b]=m
    json.dump(H,open(C2,"w"))
def close2059(b):
    R={}
    for ts,v in RAW[b].items():
        mm=ts[11:16]
        if mm[:2]=="20" and mm>="20:55":
            d=ts[6:10]+"-"+ts[:2]+"-"+ts[3:5]
            if d not in R or mm>R[d][0]: R[d]=(mm,v)
    return {d:v for d,(m,v) in R.items()}
CL={b:close2059(b) for b in BASE}
def vals(get):   # get(b) -> price or None ; 戻り値 = 各通貨の対ドル対数値
    p={b:get(b) for b in BASE}
    if None in p.values(): return None
    return {"USD":0.0,"JPY":-math.log(p["USDJPY"]),"EUR":math.log(p["EURUSD"]),"GBP":math.log(p["GBPUSD"]),"AUD":math.log(p["AUDUSD"]),"CHF":-math.log(p["USDCHF"]),"CAD":-math.log(p["USDCAD"])}
def idx_change(v0,v1,c):
    ch={k:v1[k]-v0[k] for k in v0}; return ch[c]-sum(x for k,x in ch.items() if k!=c)/6
rows=json.load(open(f"{D}/trades_night_10y.json"))
out=collections.defaultdict(list)   # group -> (date, win, own_cond, jpy_up, base_down)
for i,d,w,st,po,c in rows:
    day=dt.date.fromisoformat(d)
    if i.endswith("_N6"):
        fri=day-dt.timedelta(days=3); thu=fri-dt.timedelta(days=1)
        v0=vals(lambda b:CL[b].get(str(thu))); v1=vals(lambda b:CL[b].get(str(fri))); base=i[:3]; g="月曜 3 本"
    elif i=="AUDJPY_02":
        u=day-dt.timedelta(days=1); k=u.strftime("%m/%d/%Y")
        v0=vals(lambda b:H[b].get(k+" 13:00")); v1=vals(lambda b:H[b].get(k+" 17:00")); base="AUD"; g="AUDJPY 02:00"
    else: continue
    if v0 is None or v1 is None or c is None: continue
    j=idx_change(v0,v1,"JPY"); bd=idx_change(v0,v1,base) if base in v0 else None
    out[g].append((d,w,c,j>0,(bd<0) if bd is not None else None,i))
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
def diff(s,fn):
    a=[r[1] for r in s if fn(r) is True]; b=[r[1] for r in s if fn(r) is False]
    return (100*sum(a)/len(a)-100*sum(b)/len(b)) if a and b else float("nan")
for g,s in out.items():
    s.sort(key=lambda r:r[0]); h=s[len(s)//2][0]; A=[r for r in s if r[0]<h]; B=[r for r in s if r[0]>=h]
    print("\n==",g,"n",len(s),"全体",wr([r[1] for r in s]))
    for lab,fn in (("現行: ペア自身が下げ",lambda r:r[2]),("円の指数が上げ(円高)",lambda r:r[3]),("相手通貨の指数が下げ",lambda r:r[4]),("円高 かつ 相手安",lambda r:None if r[4] is None else (r[3] and r[4])),("ペアは下げたが主因は円高(円高・相手は安くない)",lambda r:None if (r[4] is None or not r[2]) else (r[3] and not r[4]))):
        a=[r[1] for r in s if fn(r) is True]; b=[r[1] for r in s if fn(r) is False]
        print(lab.ljust(26),"あり",wr(a),"なし",wr(b),"差 %+.1f | 前半の差 %+.1f 後半の差 %+.1f"%(diff(s,fn),diff(A,fn),diff(B,fn)))
    print("ペア自身が下げた日の内訳: 円高だけ",wr([r[1] for r in s if r[2] and r[3] and r[4] is False]),"/ 相手安だけ",wr([r[1] for r in s if r[2] and not r[3] and r[4]]),"/ 両方",wr([r[1] for r in s if r[2] and r[3] and r[4]]))
    print("信号の一致率(ペア自身の下げ と 円の指数の上げ): %.0f%%"%(100*sum(r[2]==r[3] for r in s)/len(s)))
# 日単位・年別・配分の比較(AUDJPY 02:00)
s=sorted(out["AUDJPY 02:00"],key=lambda r:r[0])
def zz(a,b):
    p=(sum(a)+sum(b))/(len(a)+len(b)); return (sum(a)/len(a)-sum(b)/len(b))/math.sqrt(p*(1-p)*(1/len(a)+1/len(b)))
print("\nAUDJPY 02:00 z(あり − なし): 現行 %.2f / 円の指数 %.2f"%(zz([r[1] for r in s if r[2]],[r[1] for r in s if not r[2]]),zz([r[1] for r in s if r[3]],[r[1] for r in s if not r[3]])))
yr=collections.defaultdict(lambda:[[],[],[],[]])
for r in s:
    y=yr[r[0][:4]]; (y[0] if r[2] else y[1]).append(r[1]); (y[2] if r[3] else y[3]).append(r[1])
print("年別の差(現行 / 円の指数):"," ".join("%s %+.0f/%+.0f"%(y,100*(sum(v[0])/max(1,len(v[0]))-sum(v[1])/max(1,len(v[1]))),100*(sum(v[2])/max(1,len(v[2]))-sum(v[3])/max(1,len(v[3])))) for y,v in sorted(yr.items())))
def ev(fn,lo,hi,sub):
    st=pl=0
    for r in sub:
        k=lo if not fn(r) else hi; st+=k; pl+=k*(0.95 if r[1] else -1)
    return 100*pl/st
h=s[len(s)//2][0]
for lab,sub in (("全体",s),("前半",[r for r in s if r[0]<h]),("後半",[r for r in s if r[0]>=h])):
    print(lab,"賭け金あたりの期待値: 均等 %.1f%% / 現行(自身の下げ ×1.25・他 ×0.75) %.1f%% / 円の指数(×1.25・×0.75) %.1f%% / 円の指数(×1.5・×0.5) %.1f%%"%(ev(lambda r:True,1,1,sub),ev(lambda r:r[2],0.75,1.25,sub),ev(lambda r:r[3],0.75,1.25,sub),ev(lambda r:r[3],0.5,1.5,sub)))
