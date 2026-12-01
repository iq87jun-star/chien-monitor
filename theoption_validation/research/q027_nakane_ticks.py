"""Q027: 仲値(ゴトー日 09:55 LOW → 10:05)を Dukascopy のティックで再計算する。
建てを 09:55:00 ちょうどではなく数秒後(実際に約定する時刻)にしたときの勝率を見る。
使い方: python3 -I q027_nakane_ticks.py <ティックの置き場({PAIR}_{YYYY-MM-DD}_{0|1}.bi5)>
事前登録: 建て +5 秒の勝率が全体・前半・後半とも 57.05% 超 → 現状維持。届かなければ賭け金を下げる案、54.05% 未満なら停止案。
"""
import sys,os,glob,lzma,struct,bisect,collections,statistics,datetime as dt
D=sys.argv[1]; PAIRS=("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"); OFF=(0,1,2,5,10,15,20,30); BE=100/1.85
def load(f):
    b=open(f,"rb").read()
    if not b: return [],[]
    try: b=lzma.decompress(b)
    except Exception: return None,None
    ts=[];mid=[]
    for i in range(0,len(b),20):
        ms,a,bd,_,_=struct.unpack(">IIIff",b[i:i+20]); ts.append(ms); mid.append((a+bd)/2000)
    return ts,mid
def at(ts,mid,ms,maxage=60000):
    i=bisect.bisect_right(ts,ms)-1
    if i<0 or ms-ts[i]>maxage: return None
    return mid[i]
rows=[]  # (day,pair,up,{off:win},{off:pips entry-entry0})
days=sorted({os.path.basename(f).split("_")[1] for f in glob.glob(D+"/*_0.bi5")})
for d in days:
    for p in PAIRS:
        f0,f1=f"{D}/{p}_{d}_0.bi5",f"{D}/{p}_{d}_1.bi5"
        if not(os.path.exists(f0) and os.path.exists(f1)): continue
        t0,m0=load(f0); t1,m1=load(f1)
        if not t0 or not t1: continue
        j=at(t1,m1,5*60000)
        if j is None: j=at(t0,m0,3600000-1) if t1[0]>5*60000 and 3600000-t0[-1]<60000-0 else None
        e0=at(t0,m0,55*60000); r0=at(t0,m0,30*60000); pre=at(t0,m0,54*60000+50000)
        if None in (j,e0): continue
        w={};s={}
        for o in OFF:
            e=at(t0,m0,55*60000+o*1000); w[o]=j<e-1e-9; s[o]=(e0-e)*100
        up=None if None in(r0,pre) else pre>r0
        rows.append((d,p,up,w,s,(e0-j)*100))
def rate(rs,o): return 100*sum(r[3][o] for r in rs)/len(rs) if rs else float("nan")
print("日数",len({r[0] for r in rows}),"本数",len(rows),"期間",rows[0][0],"〜",rows[-1][0])
mid_day=sorted({r[0] for r in rows}); half=mid_day[len(mid_day)//2]
sets=[("全体",rows),("前半(〜%s)"%half,[r for r in rows if r[0]<half]),("後半",[r for r in rows if r[0]>=half])]
print("\n建ての遅れ別の勝率(%%)  損益分岐 %.2f / 合格線 57.05"%BE)
print("区分".ljust(20),"n".rjust(5),*[("+%ds"%o).rjust(7) for o in OFF])
for n,rs in sets: print(n.ljust(20),str(len(rs)).rjust(5),*[("%.1f"%rate(rs,o)).rjust(7) for o in OFF])
for p in PAIRS:
    rs=[r for r in rows if r[1]==p]; print(p.ljust(20),str(len(rs)).rjust(5),*[("%.1f"%rate(rs,o)).rjust(7) for o in OFF])
print("\n年別(+0s / +5s / +10s)")
for y in sorted({r[0][:4] for r in rows}):
    rs=[r for r in rows if r[0][:4]==y]; print(y,len(rs),"%.1f %.1f %.1f"%(rate(rs,0),rate(rs,5),rate(rs,10)))
print("\n建ての遅れで不利になった幅(pip、平均 / 中央値)")
for o in OFF[1:]:
    x=[r[4][o] for r in rows]; print("+%ds"%o,"%.2f / %.2f"%(statistics.mean(x),statistics.median(x)))
print("09:55:00→10:05:00 の下げ幅 平均 %.2f pip 中央値 %.2f"%(statistics.mean([r[5] for r in rows]),statistics.median([r[5] for r in rows])))
print("\n直前上げ(09:30→09:54:50)での配分  +0s / +5s / +10s")
for n,rs in sets:
    u=[r for r in rs if r[2] is True]; v=[r for r in rs if r[2] is False]
    line=[n,"上げ n=%d"%len(u)]+["%.1f"%rate(u,o) for o in (0,5,10)]+["他 n=%d"%len(v)]+["%.1f"%rate(v,o) for o in (0,5,10)]
    for o in (0,5,10):
        st=sum(1.4 if r[2] else 0.4 if r[2] is False else 1.0 for r in rs); pl=sum((1.4 if r[2] else 0.4 if r[2] is False else 1.0)*(0.85 if r[3][o] else -1) for r in rs)
        fl=sum((0.85 if r[3][o] else -1) for r in rs)
        line.append("+%ds 配分後 EV %.1f%% (均等 %.1f%%)"%(o,100*pl/st,100*fl/len(rs)))
    print(" ".join(line))
# 日単位の標準誤差(同じ日の 5 本は相関が高い)
for o in (0,5,10):
    by=collections.defaultdict(list)
    for r in rows: by[r[0]].append(r[3][o])
    x=[100*sum(v)/len(v) for v in by.values()]; print("+%ds 日平均 %.1f se %.1f (日数 %d)"%(o,statistics.mean(x),statistics.stdev(x)/len(x)**.5,len(x)))
