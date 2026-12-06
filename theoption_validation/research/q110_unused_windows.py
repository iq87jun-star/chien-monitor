"""Q110: Q109(未採用の候補 6 つを v1.41 に足す)を直近 5 年・3 年・1 年に限って見る。q109_unused_legs.py の前半を再利用。使い方: q109 と同じ"""
import sys,os,io,contextlib
import numpy as np
here=os.path.dirname(os.path.abspath(__file__)); s9=open(os.path.join(here,"q109_unused_legs.py"),encoding="utf-8").read(); s9=s9[:s9.index("e0=effs(base)")]
__file__=os.path.join(here,"q109_unused_legs.py")
with contextlib.redirect_stdout(io.StringIO()): exec(s9)
import itertools
def ef(P): return P.sum(axis=-1)/dd(P)
grid=(0,0.5,1.0,1.5); W=np.array(list(itertools.product(grid,repeat=len(names)))); full=base+W@Xc
for lab,lo in (("10 年","2016-12"),("5 年","2021-09"),("3 年","2023-09"),("1 年","2025-09")):
    i0=next(n for n,d_ in enumerate(days) if d_>=lo); nmon=len(set(d_[:7] for d_ in days[i0:])); b=base[i0:]; e0=ef(b)
    print("== 直近 %s(基準: 月 %.1f 万、落ち込み %.1f 万)"%(lab,b.sum()/nmon/1e4,dd(b)/1e4))
    for k,nm in enumerate(names):
        x=Xc[k][i0:]; print("   %s: 単独 月 %+.1f 万 | 足した効率 ×0.5 %+.0f%% / ×1.0 %+.0f%% / ×1.5 %+.0f%%"%(nm,x.sum()/nmon/1e4,*[100*(ef(b+w*x)/e0-1) for w in (0.5,1.0,1.5)]))
    E=ef(full[:,i0:])/e0; j=int(np.argmax(E)); Eb=ef(full[:,:i0])/ef(base[:i0]) if i0>0 else None
    print("   この期間で最良: "+(" ".join("%s×%.1f"%(n,x) for n,x in zip(names,W[j]) if x) or "(何も足さない)")+" | 期間内 %+.0f%%"%(100*(E[j]-1))+(" | それより前の期間 %+.0f%%"%(100*(Eb[j]-1)) if Eb is not None else ""))
