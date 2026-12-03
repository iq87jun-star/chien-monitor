"""Q084: スプレッド型(2.0 倍、権利行使価格が不利な側に h pip ずれる)に替えた場合の損益。
(1) 仲値(15M、HIGH/LOW は 1.85 倍): data/nakane_margin_10y.json の「建て − 判定(pip)」から、LOW の勝ち = 建て − 判定 > h。条件(直前の上げ・前日の株高)別も。
(2) USDJPY 05:00(HIGH/LOW は 1.95 倍): FXCM の中値(q081 キャッシュ)で、勝ち = 判定 − 建て > h。
同値(h = 0 で差が 0.05 pip 未満)は負け。使い方: python3 -I q084_spread_product.py <q081 キャッシュ> <gspc.json>
"""
import sys,os,json,datetime as dt
HERE=os.path.dirname(os.path.abspath(__file__)); M=json.load(open(f"{HERE}/data/nakane_margin_10y.json"))
y=json.load(open(sys.argv[2]))["chart"]["result"][0]; cl=[(str(dt.datetime.fromtimestamp(t,dt.timezone.utc).date()),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]
def spx_up(day):
    i=max((i for i,(dd,c) in enumerate(cl) if dd<day),default=None); return None if i is None or i<1 else cl[i][1]>cl[i-1][1]
HS=(0,0.2,0.3,0.4,0.5,0.6,0.8,1.0)
def table(name,margins,base_po):
    n=len(margins); b=sum(m>0.05 for m in margins)/n; print("%s(%d 本)HIGH/LOW %.2f 倍: 勝率 %.1f%% 期待値 %+.1f%%"%(name,n,base_po,100*b,100*(b*base_po-1)))
    out=[]
    for h in HS[1:]:
        w=sum(m>h for m in margins)/n; out.append("ずれ %.1f pip: %.1f%% → %+.1f%%"%(h,100*w,100*(w*2-1)))
    print("   スプレッド型 2.0 倍 |"," | ".join(out))
    be=next((h/100 for h in range(0,300) if sum(m>h/100 for m in margins)/n*2-1 < b*base_po-1),None); print("   損益が逆転するずれ: 約 %.2f pip"%be)
mar=[r[6] for r in M if r[6] is not None]
table("仲値・全部",mar,1.85)
both=[r[6] for r in M if r[6] is not None and r[5] and spx_up(r[1])]; one=[r[6] for r in M if r[6] is not None and r[5] is not None and (bool(r[5])+bool(spx_up(r[1])))==1]
table("仲値・条件 2 つ(×1.5 の日)",both,1.85); table("仲値・条件 1 つ(×1.0 の日)",one,1.85)
for p in ("USDJPY","EURJPY","GBPJPY","CHFJPY","CADJPY"): table("仲値 "+p,[r[6] for r in M if r[6] is not None and r[0].startswith(p)],1.85)
X=json.load(open(sys.argv[1])); u=[]; d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<4:
        ds=d.strftime("%m/%d/%Y"); a=X["USDJPY"].get(ds+" 20:00"); b=X["USDJPY"].get(ds+" 16:00"); j=next((X["USDJPY"][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in X["USDJPY"]),None)
        if a and b and j and a<b: u.append((j-a)*100)
    d+=dt.timedelta(days=1)
table("USDJPY 05:00(下げた日の HIGH)",u,1.95)
