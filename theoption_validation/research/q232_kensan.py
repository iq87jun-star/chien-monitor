#!/usr/bin/env python3
"""Q232 の検算。主のプログラム(q232_tick_transfer.py)を見ずに、登録文だけから別の担当が書いたもの。ネットワークは使わない。金額は読まない。
--rows に主の rows.csv を渡すと、1 行ずつ(同じ名前の列ぜんぶ)比べる。--trades(デモの記録。非公開)が無い時は校正を飛ばす。
使い方: python3 -I -B q232_kensan.py --ticks DIR --out DIR [--rows rows.csv] [--trades deriv_trades.csv]
"""
import argparse,csv,json,math,glob,os,datetime as dt
from collections import defaultdict,OrderedDict
_ap=argparse.ArgumentParser(); _ap.add_argument('--ticks',required=True); _ap.add_argument('--out',required=True); _ap.add_argument('--trades'); _ap.add_argument('--rows')
ARG=_ap.parse_args(); os.makedirs(ARG.out,exist_ok=True)
BASE=os.path.join(os.path.dirname(os.path.abspath(__file__)),''); TW=os.path.join(ARG.ticks,''); OUT=os.path.join(ARG.out,'')
UTC=dt.timezone.utc
LEN={'EJ02':240,'UJ02':240,'AJ02':240,'EJ04':120,'UJ04':120,'GJ04':120,'UJ05':60,'UJ0430':60,'UJ0445':60,
     'UJ0515':60,'UJ0545':60,'UJ0415':60,'ACM10':180}
ORDER={'A':['EJ02','EJ04','UJ05','UJ0430','UJ0445','UJ0515','UJ0545'],
       'B':['UJ02','AJ02','UJ04','GJ04','UJ0415','ACM10'],
       'C':['ROLL4H','ROLL4H_GJ','ROLL4H_AJ','ROLL4H_EJ','ROLL4H_EU','ROLL4H_UC','ROLL4H_GC'],
       'D':['USDJPY','EURJPY','GBPJPY','AUDJPY']}
MAINLEGS={'A':ORDER['A'],'B':ORDER['B'][:5],'C':['ROLL4H','ROLL4H_GJ','ROLL4H_AJ','ROLL4H_UC','ROLL4H_GC'],'D':ORDER['D']}
L={'A':3.0,'B':3.0,'C':5.0,'D':5.0}
DELAYS=[0,1,2,3,5,10,15,20,30]
def length(f,leg): return {'C':240,'D':16}.get(f) or LEN[leg]
def up(f,leg): return f in 'AB' or leg=='ROLL4H_EU'
def dec(sym): return 3 if sym.endswith('JPY') else 5
def scale(sym,x): return int(round(float(x)*10**dec(sym)))
def fmt(sym,i): return '' if i is None else f'{i/10**dec(sym):.{dec(sym)}f}'
def hms(e): return '' if e is None else dt.datetime.fromtimestamp(e,UTC).strftime('%Y-%m-%d %H:%M:%S')
# ---------- ticks
WIN={}; tickprob=[]
for fn in sorted(glob.glob(TW+'tw/*.jsonl')):
    for ln in open(fn):
        o=json.loads(ln); a,b=o['a'],o['b']
        assert b-a==45 and (a+5)%60==0 and len(o['times'])==len(o['prices'])
        k=(o['s'],a+5); assert k not in WIN
        T=o['times']
        if any(x<a or x>b for x in T) or any(T[i]>=T[i+1] for i in range(len(T)-1)): tickprob.append(k)
        WIN[k]=[(x,scale(o['s'],p)) for x,p in zip(T,o['prices'])]
K7={}
for fn in sorted(glob.glob(TW+'data/*.json')):
    sym,a,b=os.path.basename(fn)[:-5].split('_'); o=json.load(open(fn))['history']
    K7[(sym,int(a)+15)]=[(int(x),scale(sym,p)) for x,p in zip(o['times'],o['prices'])]
def first_after(w,s,hi):
    for x in w or []:
        if x[0]>s and x[0]<=hi: return x
def last_upto(w,lo,s):
    r=None
    for x in w or []:
        if lo<=x[0]<=s: r=x
    return r
# ---------- S&P
g=json.load(open(BASE+'calendars/gspc_daily.json'))['chart']['result'][0]
sp=[(dt.datetime.fromtimestamp(t,UTC).strftime('%Y-%m-%d'),c) for t,c in zip(g['timestamp'],g['indicators']['quote'][0]['close']) if c is not None]
def sig2(d):
    p=[c for x,c in sp if x<d][-2:]; return int(p[1]>p[0])
# ---------- rows
rows=[]; chk=defaultdict(int)
for f in 'ABCD':
    for r in csv.DictReader(open(BASE+f'data/q225_{f}_rows.csv')):
        sym=r['symbol']; leg=r['leg']; ln=length(f,leg)*60
        t=int(dt.datetime.strptime(r['t_utc'],'%Y-%m-%d %H:%M').replace(tzinfo=UTC).timestamp())
        we=WIN.get((sym,t)); wx=WIN.get((sym,t+ln))
        ref=scale(sym,r['dv_ref']) if r['dv_ref']!='' else None
        needc=(f in 'AD') or (f=='B' and leg!='ACM10')
        ct=last_upto(we,t-5,t+1) if needc else None
        s1=None
        if not needc: cond=1
        elif f=='D':
            s2=sig2(r['t_utc'][:10])
            s1=int(ct[1]>ref) if ct and ref is not None else None
            cond=None if s1 is None else int(s1 or s2)
        else: cond=None if (ct is None or ref is None) else int(ct[1]<ref)
        d=dict(form=f,leg=leg,night=r['night'],symbol=sym,season=r['season'],t_utc=r['t_utc'],t=t,ln=ln,elig=int(r['eligible']),
               reason=r['exclude_reason'],fxc=int(r['fx_cond']) if r['fx_cond'] else None,fxw=int(r['fx_win']) if r['fx_win'] else None,
               fx=(r['fx_ref'],r['fx_entry'],r['fx_exit']),dvc=int(r['dv_cond']) if r['dv_cond'] else None,dvw=int(r['dv_win']) if r['dv_win'] else None,
               dv=(r['dv_ref'],r['dv_entry'],r['dv_exit']),needc=needc,ref=ref,ct=ct,cond=cond,s1=s1,s2=s2 if f=='D' else None,D={},gate=r['gate_over'],hasw=(we is not None,wx is not None))
        for q in DELAYS:
            en=first_after(we,t+q,t+40); ex=last_upto(wx,t+ln-5,t+q+ln)
            miss=[n for n,bad in (('cond',needc and ct is None),('entry',en is None),('exit',ex is None)) if bad]
            win=None if en is None or ex is None else int(ex[1]>en[1] if up(f,leg) else ex[1]<en[1])
            d['D'][q]=dict(en=en,ex=ex,miss=miss,win=win)
        # consistency of the table's own 1-minute columns (sanity)
        if r['dv_entry'] and r['dv_exit']:
            a,b=scale(sym,r['dv_entry']),scale(sym,r['dv_exit'])
            chk['dv_win_bad']+= int(b>a if up(f,leg) else b<a)!=d['dvw']
            if needc and ref is not None:
                w=int(a<ref) if f!='D' else int(a>ref or d['s2']); chk['dv_cond_bad']+= w!=d['dvc']
        rows.append(d)
key=lambda d:(d['t'],ORDER[d['form']].index(d['leg']))
# ---------- statistics
def tgt(rs,q): return [d for d in rs if d['elig']==1 and not d['D'][q]['miss']]
def stats(rs,q,flip=None):
    """rs = target leg-nights; flip = (id,newval)"""
    N=defaultdict(lambda:[0]*6) # m,d,nD,wD,nF,wF
    c=dict.fromkeys(['both','bw','fxo','dvo','bl','cfx','cdv','none'],0)
    for d in rs:
        w=d['D'][q]['win']
        if flip and flip[0]==id(d): w=flip[1]
        n=N[d['night']]; F,D=d['fxc'],d['cond']
        if F and D:
            c['both']+=1; n[0]+=1; n[1]+=w-d['fxw']; c[{(1,1):'bw',(1,0):'fxo',(0,1):'dvo',(0,0):'bl'}[(d['fxw'],w)]]+=1
        elif F: c['cfx']+=1
        elif D: c['cdv']+=1
        else: c['none']+=1
        if D: n[2]+=1; n[3]+=w
        if F: n[4]+=1; n[5]+=d['fxw']
    o=dict(target=len(rs),N=len(N),both_nights=sum(1 for v in N.values() if v[0]),**c)
    M=c['both']; o['fx_wins_both']=c['bw']+c['fxo']; o['tk_wins_both']=c['bw']+c['dvo']
    ND,WD,NF,WF=(sum(v[i] for v in N.values()) for i in (2,3,4,5)); o.update(ND=ND,WD=WD,NF=NF,WF=WF)
    k=len(N); fac=k/(k-1) if k>1 else None
    if M:
        R=sum(v[1] for v in N.values())/M; o['R']=100*R
        if fac:
            se=math.sqrt(fac*sum((v[1]-R*v[0])**2 for v in N.values()))/M
            o.update(R_se=100*se,R_lo=100*(R-1.645*se),R_hi=100*(R+1.645*se))
    if ND and NF:
        pD,pF=WD/ND,WF/NF; o['T']=100*(pD-pF); o['tk_rate']=100*pD; o['fx_rate']=100*pF
        if fac:
            se=math.sqrt(fac*sum(((v[3]-pD*v[2])/ND-(v[5]-pF*v[4])/NF)**2 for v in N.values()))
            o.update(T_se=100*se,T_lo=o['T']-164.5*se,T_hi=o['T']+164.5*se)
    return o
def judge(o,f):
    l=L[f]; q=['R'] if f=='C' else ['R','T']
    if o['both']<100 or o['both_nights']<30: return '一'
    if any(o[k]<=-l and o[k+'_hi']<0 for k in q): return '二'
    if any(o[k]>=l and o[k+'_lo']>0 for k in q): return '三'
    if all(-l/2<=o[k]<l and o[k+'_lo']>-l for k in q): return '四'
    return '五'
NAME={'一':'わからない(本数不足)','二':'写っていない(下に)','三':'写っていない(上に)','四':'写っている','五':'わからない'}
def verdict(f,q):
    rs=sorted(tgt([d for d in rows if d['form']==f and d['leg'] in MAINLEGS[f]],q),key=key)
    o=stats(rs,q); j=judge(o,f); name=NAME[j]; m=None
    pick={'四':(1,1,0),'二':(1,0,1),'三':(0,1,0)}.get(j)
    if pick:
        d=next(d for d in rs if d['fxc'] and d['cond'] and (d['fxw'],d['D'][q]['win'])==pick[:2])
        o2=stats(rs,q,(id(d),pick[2])); j2=judge(o2,f)
        m=dict(leg=d['leg'],night=d['night'],t_utc=d['t_utc'],after={k:o2.get(k) for k in ('R','R_lo','R_hi','T','T_lo','T_hi')},after_rule=j2)
        if j2!=j: name={'四':'わからない(ぎりぎり)','二':'写っていない(下に・ぎりぎり)','三':'写っていない(上に・ぎりぎり)'}[j]
    return dict(rule=j,verdict=name,margin=m,stats=o)
res={}
# ---------- calibration
F1=['UJ02','UJ04','UJ0415','UJ0430','UJ0445','UJ05','UJ0515','UJ0545','ACM10']
t1=[];t2=[]
TRADE=[]
if ARG.trades:
    with open(ARG.trades,encoding='utf-8-sig') as fh:
        rd=csv.reader(fh); h=next(rd); ix=[h.index(k) for k in ('date','leg','symbol','duration_min','spot','status')]
        for r in rd: TRADE.append([r[i] for i in ix])
START={'UJ02':(17,0),'UJ04':(19,0),'UJ0415':(19,15),'UJ0430':(19,30),'UJ0445':(19,45),'UJ05':(20,0),'UJ0515':(20,15),'UJ0545':(20,45),'ACM10':(1,0)}
for date,leg,sym,dur,spot,st in TRADE:
    if leg not in F1 or date>'2026-12-28': continue
    D0=dt.datetime.strptime(date,'%Y-%m-%d').replace(tzinfo=UTC)
    if leg!='ACM10': D0-=dt.timedelta(days=1)
    t=int(D0.timestamp())+START[leg][0]*3600+START[leg][1]*60; ln=LEN[leg]*60; assert int(dur)*60==ln
    e=dict(date=date,leg=leg,status=st,t_utc=hms(t),spot=spot)
    for nm,W,lo in (('tw',WIN,5),('k7',K7,15)):
        x=last_upto(W.get((sym,t)),t-lo,t+1); e['tick_'+nm]=fmt(sym,x and x[1]); e['tick_t_'+nm]=hms(x and x[0])
        e['same_'+nm]=None if x is None else x[1]==scale(sym,spot)
    e['same']=e['same_tw'] if e['same_tw'] is not None else e['same_k7']; t1.append(e)
    if st in('won','lost'):
        g2=dict(date=date,leg=leg,actual=st)
        for nm,W,hi,lo in (('tw',WIN,40,5),('k7',K7,75,15)):
            for q in (1,2):
                en=first_after(W.get((sym,t)),t+q,t+hi); ex=last_upto(W.get((sym,t+ln)),t+ln-lo,t+ln+q)
                if en and ex:
                    diff=ex[1]-en[1]; g2[f'{nm}_{q}']=dict(entry=fmt(sym,en[1]),exit=fmt(sym,ex[1]),pip=diff/10,win=int(diff>0),match=(diff>0)==(st=='won'),clear=(diff>0)!=(st=='won') and abs(diff)>=20)
                else: g2[f'{nm}_{q}']=None
        g2['use']=g2['tw_2'] or g2['k7_2']; t2.append(g2)
both_k=[k for k in K7 if k in WIN]
k7same=sum([x for x in K7[k] if k[1]-5<=x[0]<=k[1]+40]==WIN[k] for k in both_k)
t1bad=sum(e['same'] is False for e in t1); t2bad=sum(bool(e['use'] and e['use']['clear']) for e in t2)
calib=dict(t1=t1,t2=t2,t1_rows=len(t1),t1_checked=sum(e['same'] is not None for e in t1),t1_checked_tw=sum(e['same_tw'] is not None for e in t1),t1_mismatch=t1bad,
  t2_rows=len(t2),t2_checked=sum(bool(e['use']) for e in t2),t2_checked_tw=sum(bool(e['tw_2']) for e in t2),t2_mismatch=sum(bool(e['use'] and not e['use']['match']) for e in t2),t2_clear=t2bad,
  t2_mismatch_s1=sum(bool((e['tw_1'] or e['k7_1']) and not (e['tw_1'] or e['k7_1'])['match']) for e in t2),k7_windows_in_tw=len(both_k),k7_windows_identical=k7same)
calib['bad']=t1bad>=2 or t2bad>=2
res['calibration']=calib
# ---------- answers
res['answers']={}
for f in 'ABCD':
    v2,v1=verdict(f,2),verdict(f,1); fin=v2['verdict']
    if v2['verdict']!=v1['verdict']: fin=f"わからない(秒しだい): +2秒={v2['verdict']} / +1秒={v1['verdict']}"
    if '写っている' in fin and calib['bad']: fin='わからない(校正が悪い)'
    if fin=='写っている' and f in 'CD': fin='写っている(実物の契約での照合なし)'
    res['answers'][f]=dict(final=fin,s2=v2,s1=v1)
# (1) delays
GROUPS=OrderedDict((f,(f,MAINLEGS[f])) for f in 'ABCD'); GROUPS['ACM10']=('B',['ACM10']); GROUPS['ROLL4H_EJ']=('C',['ROLL4H_EJ']); GROUPS['ROLL4H_EU']=('C',['ROLL4H_EU'])
def sel(f,legs,season=None): return [d for d in rows if d['form']==f and d['leg'] in legs and (season is None or d['season']==season)]
res['delay']={g:{q:stats(tgt(sel(*GROUPS[g]),q),q) for q in DELAYS} for g in GROUPS}
res['fast_needed']={f:[q for q in DELAYS if q<=10 and res['delay'][f][q]['R']<-L[f]/2] for f in 'ABCD'}
# (2) vs 1 minute
def lst(d,q=2):
    x=d['D'][q]; s=d['symbol']
    return dict(form=d['form'],leg=d['leg'],night=d['night'],t_utc=d['t_utc'],elig=d['elig'],fx=d['fx'],dv1m=d['dv'],cond_tick=fmt(s,d['ct'] and d['ct'][1]),entry=fmt(s,x['en'] and x['en'][1]),exit=fmt(s,x['ex'] and x['ex'][1]),
      fx_cond=d['fxc'],tk_cond=d['cond'],dv_cond=d['dvc'],fx_win=d['fxw'],tk_win=x['win'],dv_win=d['dvw'])
res['vs1m']={}
for g in list(GROUPS)+['ALL']:
    rs=[d for d in rows] if g=='ALL' else sel(*GROUPS[g]); o={}
    for nm,ss in (('target',tgt(rs,2)),('all',[d for d in rs if not d['D'][2]['miss'] and d['dvw'] is not None and d['cond'] is not None and d['dvc'] is not None])):
        cd=[d for d in ss if d['cond']!=d['dvc']]; wd=[d for d in ss if d['D'][2]['win']!=d['dvw']]
        o[nm]=dict(n=len(ss),cond_diff=len(cd),win_diff=len(wd),win_diff_built=sum(d['cond']==1 and d['dvc']==1 for d in wd),win_diff_up=sum(d['D'][2]['win']==1 for d in wd),
                   built_both=sum(d['cond']==1 and d['dvc']==1 for d in ss),cond_list=[lst(d) for d in sorted(cd,key=key)],win_list=[lst(d) for d in sorted(wd,key=key)])
    res['vs1m'][g]=o
# (3) gaps
def gst(v):
    v=sorted(v); n=len(v)
    if not n: return dict(n=0)
    med=v[n//2] if n%2 else (v[n//2-1]+v[n//2])/2
    return dict(n=n,median=med,p95=v[-(-95*n//100)-1],max=v[-1],over2=sum(x>2 for x in v),over5=sum(x>5 for x in v))
def gaps(ss):
    return dict(entry=gst([d['D'][2]['en'][0]-d['t']-2 for d in ss if d['D'][2]['en']]),exit=gst([d['t']+2+d['ln']-d['D'][2]['ex'][0] for d in ss if d['D'][2]['ex']]))
res['gaps']={}
gg=[(g,)+GROUPS[g] for g in GROUPS]+[('A/'+l,'A',[l]) for l in ORDER['A']]+[('B/'+l,'B',[l]) for l in MAINLEGS['B']]
for nm,f,legs in gg:
    for se in (None,'winter','summer'):
        rs=sel(f,legs,se)
        res['gaps'][nm+'|'+(se or 'all')]=dict(target=gaps(tgt(rs,2)),every=gaps(rs))
# (4) uncounted
res['uncounted']=[]
for f in 'ABCD':
    for leg in ORDER[f]:
        for se in ('winter','summer'):
            for rsn in ('幅の門','FXCM の足なし','計'):
                ss=[d for d in sel(f,[leg],se) if d['elig']==0 and (d['reason']==rsn or (rsn=='計' and d['reason'] in('幅の門','FXCM の足なし')))]
                fire=[d for d in ss if d['cond']==1 and not d['D'][2]['miss']]
                res['uncounted'].append(dict(form=f,leg=leg,season=se,reason=rsn,rows=len(ss),no_value=sum(bool(d['D'][2]['miss']) or d['cond'] is None for d in ss),fired=len(fire),wins=sum(d['D'][2]['win'] for d in fire),
                     cond_ok_but_missing=sum(d['needc'] and d['cond']==1 and bool(d['D'][2]['miss']) for d in ss)))
# (5) by leg/season
res['bylege']=[]
for f in 'ABCD':
    for legs,nm in [(MAINLEGS[f],'まとめ')]+[([l],l) for l in ORDER[f]]+([(['USDJPY','EURJPY','GBPJPY'],'3通貨')] if f=='D' else []):
        for se in (None,'winter','summer'): res['bylege'].append(dict(form=f,leg=nm,season=se or 'all',s=2,**stats(tgt(sel(f,legs,se),2),2)))
for sym in sorted({d['symbol'] for d in rows}):
    for f in 'ABCD':
        ls=[l for l in MAINLEGS[f] if any(d['leg']==l and d['symbol']==sym for d in sel(f,[l]))]
        if ls: res.setdefault('bysym',[]).extend(dict(form=f,sym=sym,season=se or 'all',**stats(tgt(sel(f,ls,se),2),2)) for se in (None,'winter','summer'))
# (6) lists, missing
E2=sorted(tgt(rows,2),key=lambda d:(d['form'],)+key(d))
res['flipped']=[lst(d) for d in E2 if d['fxc'] and d['cond'] and d['fxw']!=d['D'][2]['win']]
res['cond_mismatch']=[lst(d) for d in E2 if d['fxc']!=d['cond']]
res['missing']={q:[dict(form=d['form'],leg=d['leg'],night=d['night'],t_utc=d['t_utc'],what='+'.join(d['D'][q]['miss'])) for d in rows if d['elig']==1 and d['D'][q]['miss']] for q in DELAYS}
res['missing_noneligible']=[dict(form=d['form'],leg=d['leg'],night=d['night'],t_utc=d['t_utc'],reason=d['reason'],what='+'.join(d['D'][2]['miss']),window_saved=d['hasw']) for d in rows if d['elig']==0 and d['D'][2]['miss']]
ties=[lst(d) for d in E2 if d['fxc'] and d['cond'] and d['D'][2]['en'][1]==d['D'][2]['ex'][1]]
res['ties_both']=ties
res['checks']=dict(chk,windows=len(WIN),empty=sum(not v for v in WIN.values()),window_problems=len(tickprob),no_window=sum(not all(d['hasw']) for d in rows),
  d_sig1_differs=[lst(d) for d in E2 if d['form']=='D' and d['s1']!=int(scale(d['symbol'],d['dv'][1])>d['ref'])],
  s1_s2_win_diff={f:sum(d['D'][1]['win']!=d['D'][2]['win'] for d in tgt(tgt(sel(f,MAINLEGS[f]),2),1)) for f in 'ABCD'})
# ---------- rows.csv
with open(OUT+'rows.csv','w',newline='') as fh:
    w=csv.writer(fh); w.writerow('form,leg,night,symbol,season,t_utc,eligible,exclude_reason,target,fx_cond,fx_win,dv_ref,cond_tick,entry_time,entry,exit_time,exit,tk_cond,tk_win,missing,tk_win_s1,missing_s1'.split(','))
    nz=lambda x:'' if x is None else x
    for d in rows:
        s=d['symbol']; x=d['D'][2]; y=d['D'][1]
        w.writerow([d['form'],d['leg'],d['night'],s,d['season'],d['t_utc'],d['elig'],d['reason'],int(d['elig']==1 and not x['miss']),nz(d['fxc']),nz(d['fxw']),fmt(s,d['ref']),fmt(s,d['ct'] and d['ct'][1]),
          hms(x['en'] and x['en'][0]),fmt(s,x['en'] and x['en'][1]),hms(x['ex'] and x['ex'][0]),fmt(s,x['ex'] and x['ex'][1]),nz(d['cond']),nz(x['win']),'+'.join(x['miss']),nz(y['win']),'+'.join(y['miss'])])
json.dump(res,open(OUT+'result.json','w'),ensure_ascii=False,indent=1)
print({f:a['final'] for f,a in res['answers'].items()}, '校正', {k:calib[k] for k in ('t1_checked','t1_mismatch','t2_checked','t2_mismatch','t2_clear')} if ARG.trades else 'なし')
if ARG.rows:
    def nv(x):
        try: return round(float(x),6)
        except ValueError: return x.strip()
    a,b=({(r['form'],r['leg'],r['night']):r for r in csv.DictReader(open(p,encoding='utf-8-sig'))} for p in (ARG.rows,OUT+'rows.csv'))
    cols=[c for c in next(iter(b.values())) if c in next(iter(a.values()))]
    bad=[(k,c) for k in a if k in b for c in cols if nv(a[k][c])!=nv(b[k][c])]
    print('行',len(a),len(b),'片方だけ',len(set(a)^set(b)),'同じ名前の列',len(cols),'食い違い',len(bad),bad[:5])
