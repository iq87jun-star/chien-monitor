"""Q083: 08:00 JST 建て・翌 06:00 判定の 23H。条件 = 04:00 → 08:00 JST(19:00 → 23:00 UTC)に AUDUSD が下げた。
(a) AUDUSD HIGH (b) GBPAUD LOW(GBPAUD も上げた日)(c) AUDJPY HIGH(AUDJPY も下げた日)(ref) EURAUD LOW(EURAUD も上げた日 = 現行)。(d) EURAUD の金曜の建て。
FXCM の中値(時間足 = q067 キャッシュ、判定 = 20:55〜20:59 の最後の値 = q039 キャッシュ)。同値(小数 5 桁 / 円は 3 桁に丸めて同じ)は負け。
使い方: python3 -I q083_aud_rebound.py <q067 キャッシュ> <q039 キャッシュ>
"""
import sys,json,math,datetime as dt,collections
H=json.load(open(sys.argv[1])); RAW=json.load(open(sys.argv[2])); BE=1/1.95; h="2021-12"
def hx(p,t): return H[p].get(t.strftime("%m/%d/%Y %H:%M"))
def last(p,d_):
    ds=d_.strftime("%m/%d/%Y"); return next((RAW[p][ds+" 20:%02d"%m] for m in (59,58,57,56,55) if ds+" 20:%02d"%m in RAW[p]),None)
def val(name,get):
    a,u,e,g=get("AUDUSD"),get("USDJPY"),get("EURJPY"),get("GBPJPY")
    if not (a and u and e and g): return None
    return {"AUDUSD":a,"AUDJPY":a*u,"EURAUD":e/(a*u),"GBPAUD":g/(a*u)}[name]
DEF={"AUDUSD HIGH":("AUDUSD",+1,5),"GBPAUD LOW":("GBPAUD",-1,5),"AUDJPY HIGH":("AUDJPY",+1,3),"EURAUD LOW(現行)":("EURAUD",-1,5)}
T=collections.defaultdict(list); d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<5:
        t1=dt.datetime(d.year,d.month,d.day,21)-dt.timedelta(hours=22); t0=t1-dt.timedelta(hours=4)
        a1,a0=hx("AUDUSD",t1),hx("AUDUSD",t0)
        if a1 and a0 and a1<a0:
            for lab,(nm,sg,dg) in DEF.items():
                p=val(nm,lambda x:hx(x,t1)); q=val(nm,lambda x:hx(x,t0)); j=val(nm,lambda x:last(x,d))
                if not (p and q and j): continue
                if (sg>0 and not p<q) or (sg<0 and not p>q): continue   # 自身も豪ドル安の向きに動いた日
                win=(round(j,dg)>round(p,dg)) if sg>0 else (round(j,dg)<round(p,dg))
                T[(lab,"金" if d.weekday()==4 else "火〜木" if d.weekday()<4 else "")].append((str(d),win))
    d+=dt.timedelta(days=1)
def st(v):
    w=[x[1] for x in v]; a=[x[1] for x in v if x[0]<h]; b=[x[1] for x in v if x[0]>=h]; n=len(w); r12=[x[1] for x in v if x[0]>="2025-12"]; yrs=collections.defaultdict(list)
    for dd,x in v: yrs[dd[:4]].append(x)
    return "%.1f%%(前半 %.1f / 後半 %.1f)z %.1f n %d 年 %d/10 直近 12 か月 %.1f"%(100*sum(w)/n,100*sum(a)/max(1,len(a)),100*sum(b)/max(1,len(b)),(sum(w)/n-BE)/math.sqrt(BE*(1-BE)/n),n,sum(sum(y)/len(y)>BE for k,y in yrs.items() if "2017"<=k<="2026"),100*sum(r12)/max(1,len(r12)))
for lab in DEF:
    for wd in ("火〜木","金"):
        print(lab.ljust(16),wd,st(T[(lab,wd)]))
ref=dict(T[("EURAUD LOW(現行)","火〜木")])
for lab in list(DEF)[:3]:
    m=dict(T[(lab,"火〜木")]); both=[x for x in m if x in ref]; print("  %s と EURAUD LOW: 同じ日に両方 %d 日(%.0f%%)、勝ち負けの一致 %.0f%%"%(lab,len(both),100*len(both)/len(m),100*sum(m[x]==ref[x] for x in both)/max(1,len(both))))
