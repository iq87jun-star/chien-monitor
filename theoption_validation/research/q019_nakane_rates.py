import csv,gzip,glob,datetime as dt,collections,statistics,sys
M=sys.argv[1]
T="""CADJPY,113.323,113.229,2026-11-05T00:55:34,01:10
CHFJPY,193.93,193.856,2026-11-05T00:55:33,01:10
GBPJPY,213.29,213.14,2026-11-05T00:55:31,01:10
EURJPY,177.869,177.774,2026-11-05T00:55:30,01:10
USDJPY,158.149,158.062,2026-11-05T00:55:28,01:10
CADJPY,111.919,111.918,2026-11-10T00:55:07,01:05
CHFJPY,192.833,192.837,2026-11-10T00:55:06,01:05
GBPJPY,212.386,212.433,2026-11-10T00:55:04,01:05
EURJPY,177.372,177.375,2026-11-10T00:55:02,01:05
USDJPY,158.083,158.079,2026-11-10T00:55:01,01:05
CADJPY,112.1,112.144,2026-11-13T00:55:07,01:05
CHFJPY,191.235,191.308,2026-11-13T00:55:06,01:05
GBPJPY,211.507,211.56,2026-11-13T00:55:04,01:05
EURJPY,176.684,176.75,2026-11-13T00:55:02,01:05
USDJPY,159.852,159.861,2026-11-13T00:55:01,01:05
CHFJPY,189.066,189.081,2026-11-20T00:55:19,01:05
GBPJPY,208.681,208.657,2026-11-20T00:55:14,01:05
EURJPY,174.925,174.882,2026-11-20T00:55:10,01:05
CADJPY,111.63,111.618,2026-11-25T00:55:14,01:05
EURJPY,174.529,174.514,2026-11-25T00:55:13,01:05
GBPJPY,208.781,208.776,2026-11-25T00:55:09,01:05
CHFJPY,190.514,190.517,2026-11-25T00:55:04,01:05"""
days={"11/05/2026","11/10/2026","11/13/2026","11/20/2026","11/25/2026"}
fx=collections.defaultdict(dict)
for p in ["USDJPY","EURJPY","GBPJPY","USDCHF","USDCAD"]:
    for f in glob.glob(f"{M}/fxcm/{p}_2026_4*.csv.gz"):
        for r in csv.reader(gzip.open(f,"rt")):
            if r[0][:10] in days and r[0][11:16] in ("00:55","00:56","01:05","01:10","01:04","01:09"):
                # open mid, close mid
                fx[p][r[0][:16]]=((float(r[1])+float(r[5]))/2,(float(r[4])+float(r[8]))/2,(float(r[3])+float(r[7]))/2,(float(r[2])+float(r[6]))/2)
def mid(p,k,i=0):
    if p in("CHFJPY","CADJPY"):
        q="USDCHF" if p=="CHFJPY" else "USDCAD"
        if k in fx["USDJPY"] and k in fx[q]: return fx["USDJPY"][k][i]/fx[q][k][i]
        return None
    return fx[p][k][i] if k in fx[p] else None
A=[];J=[];S=[]
for ln in T.split("\n"):
    p,st,ex,t,e=ln.split(","); st=float(st);ex=float(ex); d=dt.datetime.fromisoformat(t)
    ds=d.strftime("%m/%d/%Y")
    o55=mid(p,f"{ds} 00:55"); c55=mid(p,f"{ds} 00:55",1); oj=mid(p,f"{ds} {e}")
    if None in(o55,oj): print(ln,"no data"); continue
    sec=d.second; est=o55+(c55-o55)*sec/60  # 線形補間した建て時点の外部ミッド
    a=((ex-st)-(oj-o55))*100; j=(ex-oj)*100; s=(st-est)*100
    A.append(a);J.append(j);S.append(s)
    print(p,ds,sec,"reg %.2f judge %.2f strike(interp) %.2f  win_b %s win_ext %s"%(a,j,s,ex<st,oj<o55))
for n,x in (("登録した量",A),("判定−外部10:05",J),("建て−外部(補間)",S)):
    print(n,len(x),"mean %.2f se %.2f median %.2f"%(statistics.mean(x),statistics.stdev(x)/len(x)**.5,statistics.median(x)))
# 日ごと平均で(同じ日は 1 回)
