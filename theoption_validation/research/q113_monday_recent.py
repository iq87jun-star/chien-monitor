"""Q113: 月曜 3 本の直近の成績と、負け越しの週が続く頻度。data/trades_night_10y.json を使う。使い方: python3 q113_monday_recent.py"""
import json,os,collections,datetime as dt
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data"); rows=[r for r in json.load(open(f"{D}/trades_night_10y.json")) if r[0].endswith("_N6")]
last=max(r[1] for r in rows); L=dt.date.fromisoformat(last); print("月曜の取引 %d 本、%s 〜 %s"%(len(rows),min(r[1] for r in rows),last))
def wr(v): return "%.1f%%(%d 本)"%(100*sum(x[2] for x in v)/len(v),len(v)) if v else "-"
for m in (3,6,12,24,60,120):
    c=str(L-dt.timedelta(days=30.4*m)); v=[r for r in rows if r[1]>=c]; print("直近 %3d か月: %s | 金曜が下げた週 %s / 上げた週 %s"%(m,wr(v),wr([r for r in v if r[5] is True]),wr([r for r in v if r[5] is False])))
Y=collections.defaultdict(list)
for r in rows: Y[r[1][:4]].append(r)
print("年別:"," ".join("%s %s"%(y,wr(v)) for y,v in sorted(Y.items())))
W=collections.OrderedDict()
for r in sorted(rows,key=lambda x:x[1]): W.setdefault(r[1],[]).append(r[2])
wk=[(d,sum(v),len(v)) for d,v in W.items()]; res=[(d,1 if 2*s>n else (-1 if 2*s<n else 0)) for d,s,n in wk]
print("週の数 %d: 勝ち越し %d / 引き分け %d / 負け越し %d"%(len(res),sum(x==1 for _,x in res),sum(x==0 for _,x in res),sum(x==-1 for _,x in res)))
ev=[]; i=3
while i<len(res):
    if sum(x==-1 for _,x in res[i-3:i+1])>=3:
        nxt=[k for d,s,n in wk[i+1:i+9] for k in [s]]; tot=sum(n for d,s,n in wk[i+1:i+9]); ev.append((res[i][0],sum(nxt),tot)); i+=4
    else: i+=1
print("「4 週のうち負け越し 3 週以上」が起きた回数: %d 回(約 %.1f 年に %d 回)"%(len(ev),len(res)/52,len(ev)))
for d,s,n in ev: print("   %s の週まで → その後 8 週: %d 本中 %d 勝(%.0f%%)"%(d,n,s,100*s/n if n else 0))
if ev: print("   その後 8 週の合計: %d 本中 %d 勝(%.1f%%)"%(sum(n for _,s,n in ev),sum(s for _,s,n in ev),100*sum(s for _,s,n in ev)/max(1,sum(n for _,s,n in ev))))
# 8 本で 1 勝以下になる窓(連続する 8 本)
seq=[r[2] for r in sorted(rows,key=lambda x:x[1])]; bad=sum(1 for i in range(len(seq)-7) if sum(seq[i:i+8])<=1); print("連続する 8 本で 1 勝以下: %d / %d 窓(%.1f%%)"%(bad,len(seq)-7,100*bad/(len(seq)-7)))
