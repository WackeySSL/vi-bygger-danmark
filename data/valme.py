# Finder gavle, der er skåret af: helvalm (taget skråner hele vejen ned) og halvvalm (kun øverst). Kør: python valme.py <by> <område> [felter eller husnumre] --noegle <fil>
# Resultatet lægges i data/valme/<område>.json: {"hus":{"del":[venstre,højre]}}. Hver ende er 0 (lodret gavl) eller [længde langs tagryggen, hvor langt taget falder ned i enden] i meter.
# Sådan virker det: et tags to sider har hver sin farve i solen. Er gavlen lodret, går de to farver helt ud til enden. Er enden skrå, er der en trekant med sin egen ensartede farve.
# Scriptet prøver trekanter i mange størrelser og beholder dem kun, når tre farver passer klart bedre end to.
import sys,warnings; warnings.simplefilter("ignore")
import ark as A
from kviste import *
from scipy.ndimage import gaussian_filter
GODT=lambda b:b[6]>=2.4 and b[4]<2.5 and (b[3]>3 and b[5]>4 and b[4]<.6*b[5] or b[3]>8 and b[4]<1 and b[6]>4)   # gevinst pr. punkt, forskel til de to tagsider, og trekanten skal være ens på begge sider af tagryggen
def ender(k,j):
    d=H[k]['dele'][j]; p=np.array(d['p']).reshape(-1,2)/10; a=p[0]; L,W=np.hypot(*(p[1]-a)),np.hypot(*(p[3]-a)); r=d['r']/10; u,v=(p[1]-a)/L,(p[3]-a)/W; ud=[0,0]; q=[0,0]
    if W<4.5 or L<5 or r<.8: return None
    andre=[e for i,e in enumerate(H[k]['dele']) if i!=j and 'z' in e]
    BL=[(lambda z:(gaussian_filter(z[0].astype(np.float32),(1,1,0)),z[1],z[2]))(A.tagfoto(d,st=.1,kant=.3))]
    for en in(0,1):
        mid=a+v*W/2+(u*(L+.7) if en else -u*.7)
        if any(hoejde(e,mid[None])[0]>d['z']/10+r*.35 for e in andre) or any(PP[m][0]!=k and PP[m][2].contains(Point(*mid)) for m in PT.query(Point(*mid))): continue   # enden støder op til et andet tag
        bedst=(0,)
        for f_,fx,fy in BL:
            R=min(L-.3,W*.5+2.5); s_,t=np.arange(.15,R,.1),np.arange(.25,W-.2,.1); S_,T_=np.meshgrid(s_,t); I=np.stack([map_coordinates(f_[...,c],[f_.shape[0]-(T_-fy)/.1,((L-S_ if en else S_)-fx)/.1],order=1,mode='nearest') for c in range(3)],-1); O=a+(L-S_ if en else S_)[...,None]*u+T_[...,None]*v; Z=d['z']/10+r*(1-np.abs(2*T_/W-1)); ok=np.max([hoejde(e,O) for e in andre]+[np.full(S_.shape,-99.)],0)<Z-.25; op=T_>W/2
            if ok.sum()<200: continue
            rest=lambda M:sum(np.minimum(np.abs(I[m]-np.median(I[m],0)).mean(-1),30).sum() for m in M if m.sum()>20)
            r0=rest((ok&op,ok&~op)); strib=min(rest((ok&(S_<c),ok&op&(S_>=c),ok&~op&(S_>=c))) for c in np.arange(.5,R-.5,.3))   # en lige stribe på tværs er en tilbygning eller et andet tag, ikke en skrå gavl
            for F in(1.,.75,.6,.48,.38,.3):
                for l in np.arange(.8,R-.5,.2):
                    if not max(.3,.75*2*r/W)<F*r/l<1.9 or (F==1 and not .6<l/(W/2)<1.5): continue
                    D=(1-np.abs(2*T_/W-1))-(1-F*(1-S_/l)); m=(D>0)&ok; ar=m.sum()*.01
                    if ar<1.2 or (m&op).sum()<40 or (m&~op).sum()<40: continue
                    me,o1,o2=np.median(I[m],0),np.median(I[ok&op&~m],0),np.median(I[ok&~op&~m],0); g=(r0-rest((m,ok&op&~m,ok&~op&~m)))/m.sum(); ens=np.abs(np.median(I[m&op],0)-np.median(I[m&~op],0)).mean()
                    v_=g*ar**.5
                    if v_>bedst[0]: bedst=(v_,l,F*r,g,ens,min(np.abs(me-o1).mean(),np.abs(me-o2).mean()),ar)
        q[en]=[round(float(x),2) for x in bedst]
        if len(bedst)>1 and GODT(bedst) and r0-bedst[3]*bedst[6]*100<.93*strib: ud[en]=[round(float(bedst[1]),2),round(float(bedst[2]),2)]
    return ud,q
if __name__=='__main__':
    if ARG and ARG[0]=='_maal':
        for k in ARG[1:]:
            try: print(json.dumps([k,{str(j):x for j,d in enumerate(H[k]['dele']) if d['t']=='saddel' and 'z' in d for x in[ender(k,j)] if x}]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    else:
        T=time.time(); L=[k for a in ARG for k in([a] if a[0]=='g' else A.i_felt(a))] or [k for k,h in H.items() if any(d['t']=='saddel' and 'z' in d for d in h['dele'])]; noegle(); n=max(1,min(7,(os.cpu_count() or 4)-3))
        with ThreadPoolExecutor(n) as ex: R=[json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,'_maal',*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,[L[i::n] for i in range(n) if L[i::n]]) for l in r.splitlines()]
        os.makedirs(f'{HER}/valme',exist_ok=True); f=f'{HER}/valme/{OMR}.json'; F=json.load(open(f)) if os.path.exists(f) else {}; Q={}
        for r in R:
            if r[1] is None: print('  kunne ikke læses:',*r[::2]); continue
            F.pop(r[0],None)
            if r[1]: Q[r[0]]=r[1]; g={j:x[0] for j,x in r[1].items() if any(x[0])}; F.update({r[0]:g} if g else {})
        open(f,'w').write('{\n'+',\n'.join(f'"{k}":'+json.dumps(x,separators=(',',':')) for k,x in sorted(F.items()))+'\n}\n'); json.dump(Q,open(f'{RAA}valme_{OMR}.json','w')); print(len(L),'huse,',sum(bool(e) for x in F.values() for y in x.values() for e in y),'skrå gavle på',len(F),'huse',round(time.time()-T),'s')
