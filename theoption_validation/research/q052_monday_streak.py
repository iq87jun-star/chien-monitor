"""Q052: 月曜 3 本の連敗を減らせるか。ユーザー「月曜の連敗を減らす改良案はありますか」。
(1) 負けは固まるか: 前の月曜の結果(全敗 / それ以外、2 週連続全敗)別の、次の月曜の勝率。固まるなら「負けた後は休む・減らす」が効く。
(2) 規則の試算: 全敗が N 週続いたら次の週は賭け金を k 倍(勝つまで)。月曜だけの月平均・最大DD・最長の連続マイナスと、全体(現行の形)の月平均・最大DD。
事前登録: (1) 全敗の次の週の勝率が、それ以外の次の週より 5pt 以上低く前半・後半とも同じ向きなら (2) の規則を候補にする。そうでなければ「負けた後に減らす」は期待値を下げるだけ。
使い方: python3 -I q052_monday_streak.py
"""
import sys,os,json,collections
HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); import portfolio as pf
rows,me=pf.load(); mon=[x for x in rows if x[0].endswith("_N6")]
by=collections.defaultdict(list)
for i,d,w,st,po,c in mon: by[d].append((i,w,st,c))
days=sorted(by); wins={d:sum(w for _,w,_,_ in by[d]) for d in days}; n={d:len(by[d]) for d in days}
def wr(ds): return "%.1f%%(%d 週)"%(100*sum(wins[d] for d in ds)/sum(n[d] for d in ds),len(ds)) if ds else "-"
print("(1) 次の月曜の勝率(1 本単位)")
for lab,lo,hi in (("全体","0","9"),("前半","0","2021-12"),("後半","2021-12","9")):
    a=[days[k] for k in range(1,len(days)) if wins[days[k-1]]==0 and lo<=days[k]<hi]; b=[days[k] for k in range(1,len(days)) if wins[days[k-1]]>0 and lo<=days[k]<hi]
    c=[days[k] for k in range(2,len(days)) if wins[days[k-1]]==0 and wins[days[k-2]]==0 and lo<=days[k]<hi]; e=[days[k] for k in range(1,len(days)) if wins[days[k-1]]==n[days[k-1]] and lo<=days[k]<hi]
    print(lab,"前週が全敗 →",wr(a),"/ 前週が全敗以外 →",wr(b),"/ 2 週連続全敗 →",wr(c),"/ 前週が全勝 →",wr(e))
def run(N,k):
    streak=0; adj=[]
    for d in days:
        m=k if streak>=N else 1.0
        for i,w,st,c in by[d]: adj.append((i,d,w,st*m,1.95,c))
        streak=streak+1 if wins[d]==0 else 0
    others=[x for x in rows if not x[0].endswith("_N6")]
    tot=pf.stats(pf.series(others+adj,me,sizing=True)); mo=pf.stats(pf.series(adj,[],sizing=True,me_stake=0))
    return tot,mo
print("\n(2) 規則の試算(基準額 1 倍)")
t0,m0=run(99,1); print("現行".ljust(30),"月曜だけ: 月 %d DD %d 最悪月 %d | 全体: 月 %d DD %d 最悪月 %d"%(m0["月平均"],m0["最大DD"],m0["最悪月"],t0["月平均"],t0["最大DD"],t0["最悪月"]))
for N in (1,2,3):
    for k in (0.5,0.0):
        t,m=run(N,k); print(("全敗 %d 週の後は ×%.1f(勝つまで)"%(N,k)).ljust(30),"月曜だけ: 月 %d DD %d 最悪月 %d | 全体: 月 %d DD %d 最悪月 %d → DD を揃えた月平均 %d"%(m["月平均"],m["最大DD"],m["最悪月"],t["月平均"],t["最大DD"],t["最悪月"],t["月平均"]*t0["最大DD"]/t["最大DD"]))
