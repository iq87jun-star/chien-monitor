"""Q168: 暦(月の何営業日目・月・ゴトー日)の総当たりを、見つける期間(2012〜2019)と答え合わせの期間(2020〜)に分ける。中値、同値は負け、幅の広い回は除く。
使い方: python3 -I q168_calendar_grid_holdout.py <q163 のキャッシュ> <to_live.py のある場所>
"""
import sys,json,math,datetime as dt,collections,statistics,calendar
X=json.load(open(sys.argv[1])); P=list(X); sys.path.insert(0,sys.argv[2]); import to_live as L
def at(p,t,back=False):
    for i in ((0,-1,-2) if back else (0,1,2)):
        v=X[p].get((t+dt.timedelta(minutes=i)).strftime("%Y%m%d%H%M"))
        if v: return v
def z(w): n=len(w); return (sum(w)/n-0.5)/math.sqrt(0.25/n) if n else 0
def pc(w): return 100*sum(w)/len(w) if w else float("nan")
def bday(d):
    """JST の日付 d が月初から何営業日目か、月末から何営業日目か(土日だけ除く)。"""
    k=sum(1 for i in range(1,d.day+1) if dt.date(d.year,d.month,i).weekday()<5); last=calendar.monthrange(d.year,d.month)[1]
    r=sum(1 for i in range(d.day,last+1) if dt.date(d.year,d.month,i).weekday()<5)
    return k,r
D0,D1,D2=dt.date(2012,1,2),dt.date(2020,1,1),dt.date(2026,12,5)
MED={p:statistics.median([v[1]-v[0] for k,v in X[p].items() if k[-2:]=="00"]) for p in P}
res={}; base={}
for p in P:
    dg=3 if "JPY" in p else 5; lim=3*MED[p]; d=D0; mid=lambda v:(v[0]+v[1])/2
    while d<D2:
        for h in range(24):
            t=dt.datetime(d.year,d.month,d.day,h)
            if t.weekday()==5 or (t.weekday()==6 and h<22) or (t.weekday()==4 and h>=21) or h==21: continue
            a=at(p,t)
            if not a or a[1]-a[0]>lim: continue
            j=t+dt.timedelta(hours=9); jd=j.date(); jh=j.hour
            # 23H の商品の日付 = 建てる時刻の JST の日付(00:00〜05:00 は前日の夜の続きだが、暦は建てる日で見る)
            ex=dt.datetime(d.year,d.month,d.day,21) if h<21 else dt.datetime(d.year,d.month,d.day,21)+dt.timedelta(days=1); b=at(p,ex,True)
            outs={}
            if b: outs["23H"]=mid(b)
            b1=at(p,t+dt.timedelta(hours=1))
            if b1 and b1[1]-b1[0]<=lim and not (t.weekday()==4 and h>=20): outs["1H"]=mid(b1)
            for f,mb in outs.items():
                up=round(mb,dg)>round(mid(a),dg); dn=round(mb,dg)<round(mid(a),dg)
                if f=="23H" and jh in (9,16,0) and jd.weekday()<5:
                    k,r=bday(jd)
                    if k<=20: res.setdefault(("営業日",p,jh,"月初から %d 番目"%k,f,"HIGH"),[]).append((d,up)); res.setdefault(("営業日",p,jh,"月初から %d 番目"%k,f,"LOW"),[]).append((d,dn))
                    if r<=5: res.setdefault(("営業日",p,jh,"月末から %d 番目"%r,f,"HIGH"),[]).append((d,up)); res.setdefault(("営業日",p,jh,"月末から %d 番目"%r,f,"LOW"),[]).append((d,dn))
                    res.setdefault(("月",p,jh,"%d 月"%jd.month,f,"HIGH"),[]).append((d,up)); res.setdefault(("月",p,jh,"%d 月"%jd.month,f,"LOW"),[]).append((d,dn))
                if "JPY" in p and jd.weekday()<5:
                    g=L.is_gotobi(jd)
                    for dr,w in (("HIGH",up),("LOW",dn)):
                        (res if g else base).setdefault(("ゴトー日",p,jh,"ゴトー日",f,dr),[]).append((d,w))
        d+=dt.timedelta(days=1)
cand=[]; nc=collections.Counter(); nf=collections.Counter()
for k,g in res.items():
    w1=[x for d,x in g if d<D1]; w2=[x for d,x in g if d>=D1]; fam=k[0]
    if fam=="ゴトー日":
        if len(w1)<200 or len(w2)<200: continue
        nc[fam]+=1; th=(58,56) if k[4]=="1H" else (57,55)
        if pc(w1)>=th[0] and z(w1)>=3.0:
            nf[fam]+=1; o=base.get(k,[]); diff=pc([x for _,x in g])-pc([x for _,x in o])
            cand.append((pc(w2)>=th[1] and z(w2)>=2.0 and diff>=4,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),"ゴトー日以外との差 %+.1f"%diff))
    else:
        if len(w1)<60 or len(w2)<50: continue
        nc[fam]+=1
        if pc(w1)>=62 and z(w1)>=2.3: nf[fam]+=1; cand.append((pc(w2)>=58 and z(w2)>=2.0,k,pc(w1),len(w1),z(w1),pc(w2),len(w2),z(w2),""))
print("セルの数(両方向)",dict(nc),"見つける期間を通った数",dict(nf))
for ok,k,p1,n1,z1,p2,n2,z2,note in sorted(cand,key=lambda c:(not c[0],c[1][0],-c[5])):
    print("候補" if ok else "落ち",k[0],k[1],"%02d:00"%k[2],k[3],k[4],k[5],"| 見つける %.1f%%(n%d,z%.1f) | 答え合わせ %.1f%%(n%d,z%.1f) %s"%(p1,n1,z1,p2,n2,z2,note))
