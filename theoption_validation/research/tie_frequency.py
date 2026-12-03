"""建てと判定が同値(小数 3 桁に丸めて同じ)になる頻度。業者は同値を負けにする(12/4 の AUDJPY 02:00 で実例)。検証では同値の日を除いているので、その分だけ実際の勝率は下がる。
FXCM 1 分足の中値を小数 3 桁(円の通貨)に丸めて数える。使い方: python3 -I tie_frequency.py <q077 キャッシュ(仲値)> <q081 キャッシュ(20:00 など)> <q049 キャッシュ(13:00・17:00)> <q039 キャッシュ(20:5x)> <to_live_ops.py の場所>
"""
import sys,json,datetime as dt
N=json.load(open(sys.argv[1])); X=json.load(open(sys.argv[2])); H=json.load(open(sys.argv[3])); R=json.load(open(sys.argv[4])); sys.path.insert(0,sys.argv[5]); import to_live_ops as t
def tie(a,b): return round(a,3)==round(b,3)
def rep(name,pairs):
    n=len(pairs); k=sum(tie(a,b) for a,b in pairs); print("%s: %d 本中 同値 %d 本(%.2f%%)"%(name.ljust(28),n,k,100*k/max(1,n)))
def last(src,p,ds): return next((src[p][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in src[p]),None)
nk={p:[] for p in ("USDJPY","EURJPY","GBPJPY")}; u5=[];u2=[];a2=[]
d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    ds=d.strftime("%m/%d/%Y")
    if d.weekday()<5 and t.is_gotobi(d):
        for p in nk:
            e=N[p].get(ds+" 00:55"); j=N[p].get(ds+" 01:05")
            if e and j: nk[p].append((e,j))
    if d.weekday()<4:
        e=X["USDJPY"].get(ds+" 20:00"); j=last(X,"USDJPY",ds)
        if e and j: u5.append((e,j))
        e=H["USDJPY"].get(ds+" 17:00"); j=last(R,"USDJPY",ds)
        if e and j: u2.append((e,j))
        ea,eu=H["AUDUSD"].get(ds+" 17:00"),H["USDJPY"].get(ds+" 17:00"); ja,ju=last(R,"AUDUSD",ds),last(R,"USDJPY",ds)
        if ea and eu and ja and ju: a2.append((ea*eu,ja*ju))
    d+=dt.timedelta(days=1)
for p,v in nk.items(): rep("仲値 "+p+"(10 分)",v)
rep("USDJPY 05:00(1 時間)",u5); rep("USDJPY 02:00(4 時間)",u2); rep("AUDJPY 02:00(4 時間)",a2)
