"""Q106: 賭け金を残高に合わせて見直す(リバランス)と落ち込みが減るか。v1.40 の形の 10 年の日次損益で、残高 50 万円・超えた分は月初に出金、の運用を再現する。
使い方: q105_full_with_new.py と同じ(EA_ARGS・UJ_CACHE と引数)
"""
import sys,os,io,contextlib,datetime as dt
here=os.path.dirname(os.path.abspath(__file__)); src=open(os.path.join(here,"q105_full_with_new.py"),encoding="utf-8").read(); src=src[:src.index('print("-- 既存グループ')]
__file__=os.path.join(here,"q105_full_with_new.py")
with contextlib.redirect_stdout(io.StringIO()): exec(src)
wt=dict(BASE); wt[K]=2.0; wt["直後UJ"]=2.0; wt["月曜"]=0.75*0.75
for k in ("UJ00","UJ02","UJ05"): wt[k]=1.25
D=[(d_,2.14*sum(w*V[k][n] for k,w in wt.items() if w)) for n,d_ in enumerate(days)]
def sim(lab,rule,start=500000,ver=500000):
    bal=start; out=0.0; sc=min(1.0,bal/ver) if rule!="fixed" else 1.0; pk=start; dd=0; mn=bal; pm=None; pw=None; mon={}; halved=False
    for d_,x in D:
        day=dt.date.fromisoformat(d_); m=d_[:7]; w=day.isocalendar()[:2]
        if m!=pm:
            if pm is not None and bal>ver: out+=bal-ver; bal=ver          # 月初に超えた分を出金
            if rule=="monthly": sc=min(1.0,bal/ver)
            pm=m
        if w!=pw:
            if rule=="weekly": sc=min(1.0,bal/ver)
            if rule=="step":
                if bal<0.7*ver: halved=True
                elif bal>=ver*0.9: halved=False
                sc=0.5 if halved else 1.0
            if rule=="step2": sc=1.0 if bal>=0.8*ver else (0.75 if bal>=0.6*ver else 0.5)
            pw=w
        pl=x*sc; bal+=pl; mon[m]=mon.get(m,0)+pl; tot=bal+out; pk=max(pk,tot); dd=max(dd,pk-tot); mn=min(mn,bal)
    v=list(mon.values())
    print("%s | 月平均 %.1f | 最大の落ち込み %.1f | 残高の最低 %.1f | 最悪月 %.1f | マイナスの月 %d"%(lab,sum(v)/len(v)/1e4,dd/1e4,mn/1e4,min(v)/1e4,sum(z<0 for z in v)))
for start in (500000,407000):
    print("== 開始の残高 %d 万円(50 万円版、超えた分は月初に出金)"%(start/1e4))
    sim("固定(今のやり方)","fixed",start); sim("月初に残高に合わせる(残高 ÷ 50 万、上限 1 倍)","monthly",start); sim("毎週、残高に合わせる","weekly",start)
    sim("段階: 35 万円を割ったら半分、45 万円に戻ったら元へ","step",start); sim("段階: 40 万円未満 ×0.75、30 万円未満 ×0.5","step2",start)
# 落ち込みの山だけを見る(2024-07〜08)
