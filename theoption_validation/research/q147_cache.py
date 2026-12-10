"""Q147 用: FXCM 1 分足から 00:00〜01:45 UTC(09:00〜10:45 JST)の中値(始値)を毎分取り出してキャッシュする。
使い方: python3 -I q147_cache.py <FXCM(2016〜)> <FXCM(2012〜2016)> <出力 json>
"""
import sys,csv,gzip,glob,json,collections
F1,F0,OUT=sys.argv[1:4]; P=("USDJPY","EURJPY","GBPJPY","USDCHF","USDCAD","AUDUSD")
want={"%02d:%02d"%(h,m) for h in (0,1) for m in range(60) if h*60+m<=105}|{"20:%02d"%m for m in range(55,60)}
X={p:{} for p in P}
for p in P:
    for fn in glob.glob(f"{F1}/{p}_*.csv.gz")+glob.glob(f"{F0}/{p}_*.csv.gz"):
        try:
            for r in csv.reader(gzip.open(fn,"rt")):
                if r[0][11:16] in want: X[p][r[0][:16]]=round((float(r[1])+float(r[5]))/2,6)
        except Exception: pass
    print(p,len(X[p]))
json.dump(X,open(OUT,"w"))
