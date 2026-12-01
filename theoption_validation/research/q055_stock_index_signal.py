"""Q055: 株価指数(S&P500 の日足)を既存の脚の強弱の信号に使えるか。ユーザー「インデックスは使用できませんか」。
信号 = 建てる前に確定している直近の米国の取引日の騰落(上げ / 下げ)と、直近 5 日の騰落。月曜 3 本は金曜の S&P、仲値・EURGBP 23:00 は前日の S&P、02:00 の脚は前日の S&P(当日分は取引中で未確定)。
事前登録: 「あり − なし」の勝率差が 5pt 以上、前半・後半とも同じ向き、z 2.5 以上(同じ日の連動を見て月曜は 1.41、仲値は 1.92 で割る)。
使い方: python3 -I q055_stock_index_signal.py <S&P の Yahoo 日足 json>
"""
import sys,os,json,datetime as dt,bisect,math
D=os.path.join(os.path.dirname(os.path.abspath(__file__)),"data")
y=json.load(open(sys.argv[1]))["chart"]["result"][0]
sp=[(dt.datetime.utcfromtimestamp(t).date(),c) for t,c in zip(y["timestamp"],y["indicators"]["quote"][0]["close"]) if c]; spd=[d for d,_ in sp]
def sig(last_us_day):   # その日以前で最後の米国取引日の騰落
    i=bisect.bisect_right(spd,last_us_day)-1
    if i<6: return None
    return sp[i][1]/sp[i-1][1]-1, sp[i][1]/sp[i-5][1]-1
G={"月曜 3 本(HIGH)":(lambda i:i.endswith("_N6"),3,1.41),"AUDJPY 02:00(HIGH)":(lambda i:i=="AUDJPY_02",2,1.0),"EURGBP 23:00(LOW)":(lambda i:i=="EURGBP_N6L",1,1.0),"仲値 5 本(LOW)":(lambda i:i.endswith("_NK"),1,1.92)}
rows=json.load(open(f"{D}/trades_night_10y.json"))+json.load(open(f"{D}/trades_nakane_10y.json"))
def wr(x): return "%.1f(%d)"%(100*sum(x)/len(x),len(x)) if x else "-"
def z(a,b):
    p=(sum(a)+sum(b))/(len(a)+len(b)); return (sum(a)/len(a)-sum(b)/len(b))/math.sqrt(p*(1-p)*(1/len(a)+1/len(b)))
for name,(f,back,adj) in G.items():
    T=[]
    for i,d,w,st,po,c in rows:
        if not f(i): continue
        s=sig(dt.date.fromisoformat(d)-dt.timedelta(days=back))   # JST の建て日から back 日前までに確定した米国の取引日
        if s: T.append((d,w,s[0]>0,s[1]>0))
    T.sort(); h=T[len(T)//2][0]
    print("\n==",name,"n",len(T))
    for lab,k in (("直近の取引日が上げ",2),("直近 5 日が上げ",3)):
        a=[t[1] for t in T if t[k]]; b=[t[1] for t in T if not t[k]]
        d1=100*(sum(t[1] for t in T if t[k] and t[0]<h)/max(1,sum(1 for t in T if t[k] and t[0]<h))-sum(t[1] for t in T if not t[k] and t[0]<h)/max(1,sum(1 for t in T if not t[k] and t[0]<h)))
        d2=100*(sum(t[1] for t in T if t[k] and t[0]>=h)/max(1,sum(1 for t in T if t[k] and t[0]>=h))-sum(t[1] for t in T if not t[k] and t[0]>=h)/max(1,sum(1 for t in T if not t[k] and t[0]>=h)))
        print(lab.ljust(14),"上げ",wr(a),"下げ",wr(b),"差 %+.1f | 前半 %+.1f 後半 %+.1f | z %.2f"%(100*(sum(a)/len(a)-sum(b)/len(b)),d1,d2,z(a,b)/adj))
