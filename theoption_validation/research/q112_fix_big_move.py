"""Q112: 月末以外の日、ロンドン 16:00 の値決めの直前 1 時間に大きく動いた日(その通貨のそれまでの上位 20%)は、直後 1 時間に戻るか。q094_fix_pairs.py の前半を再利用。
使い方: python3 -I q112_fix_big_move.py <q094 と同じ 5 つの引数>
"""
import sys,os,math,bisect
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),"q094_fix_pairs.py"),encoding="utf-8").read(); g={}; exec(src[:src.index('print("== Q094')],g)
ME,USD,at,fixt,rep,dt=[g[k] for k in ("ME","USD","at","fixt","rep","dt")]; mes={d for d,_ in ME}
BIG=[];SMALL=[];BYP={p:[] for p in USD}; hist={p:[] for p in USD}; d=dt.date(2016,12,1)
while d<=dt.date(2026,11,20):
    if d.weekday()<5 and d not in mes:
        fx=fixt(d)
        for p in USD:
            a,b,c=at(p,fx-dt.timedelta(hours=1)),at(p,fx,0),at(p,fx+dt.timedelta(hours=1))
            if a and b and c and a!=b:
                mv=abs(math.log(b/a)); h_=hist[p]
                if len(h_)>=250:
                    big=bisect.bisect_left(h_,mv)>=0.8*len(h_); w=(round(c,5)<round(b,5)) if b>a else (round(c,5)>round(b,5))
                    (BIG if big else SMALL).append((str(d),w))
                    if big: BYP[p].append((str(d),w))
                bisect.insort(h_,mv)
    d+=dt.timedelta(days=1)
print("== 月末以外・値決めの直前に大きく動いた日(上位 20%)→ 直後 1H を逆向き(損益分岐 52.63、基準 55.63)")
rep("上位 20% の日",BIG,1/1.9); rep("それ以外の日",SMALL,1/1.9)
for p in USD: rep("  "+p,BYP[p],1/1.9)
