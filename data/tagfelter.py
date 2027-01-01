# Finder flade tage, der er delt i felter med hver sin farve, fx når halvdelen har fået nyt tagpap. Kør: python tagfelter.py <by> <område> [husnumre] --noegle <fil>
# Resultatet lægges i data/tagfelter/<område>.json: {"hus":{"del":[[x0,x1,y0,y1,farve],...]}}. x går langs tagets side 0 og y ind over taget, i meter. Farven er fotoets.
# Sådan virker det: taget deles med lige snit fra kant til kant dér, hvor farven skifter brat langs næsten hele snittet. Skygge er meget mørkere end et andet tagpap og tæller ikke.
import sys,subprocess,time,warnings; warnings.simplefilter('ignore')
import ark as A
from ark import *
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import uniform_filter
MINDST=60; ST=.1   # m2 og meter pr. punkt
def snit(I,ok,akse):   # det bedste snit på tværs af aksen: (gevinst, sted)
    J,o=(I,ok) if akse==1 else (I.transpose(1,0,2),ok.T); n=J.shape[1]; kant=int(2.5/ST); bedst=(0,0,0)
    if n<2*kant+2: return bedst
    M=np.where(o[...,None],J,np.nan); søj=np.nanmedian(M,0); søj=np.where(np.isnan(søj),np.nanmedian(M,(0,1)),søj)
    for i in range(kant,n-kant,2):
        b=int(1.2/ST); h,v=M[:,i+3:i+3+b],M[:,i-3-b:i-3]; d=np.nanmean(h,1)-np.nanmean(v,1); tot=np.median(søj[i:],0)-np.median(søj[:i],0); l=tot.mean(); dl=d.mean(-1); dl=dl[~np.isnan(dl)]
        if len(dl)<.5*len(d) or abs(l)<9: continue
        brat=float((dl*np.sign(l)>.5*abs(l)).mean()); sv=float(np.median(dl)*np.sign(l))
        if brat>.8 and sv*brat>bedst[0]: bedst=(sv*brat,i,l)
    return bedst
def del_op(I,ok,x0,x1,y0,y1,ud,dyb=0):
    i0,i1,j0,j1=(int(round(q/ST)) for q in(x0,x1,y0,y1)); Q,o=I[j0:j1,i0:i1],ok[j0:j1,i0:i1]; g=[snit(Q,o,a) for a in(0,1)] if dyb<4 and o.any() else [(0,0,0)]*2; a=int(g[1][0]>=g[0][0])
    if g[a][0]>0:
        c=(x0 if a else y0)+g[a][1]*ST
        for q in(((x0,c,y0,y1),(c,x1,y0,y1)) if a else ((x0,x1,y0,c),(x0,x1,c,y1))): del_op(I,ok,*q,ud,dyb+1)
    else: ud.append([x0,x1,y0,y1,np.median(Q[o],0) if o.any() else None])
def felter(d):
    p=np.array(d['p']).reshape(-1,2)/10; L,W=np.hypot(*(p[1]-p[0])),np.hypot(*(p[3]-p[0])); a,x0,y0=A.tagfoto(d,st=ST,kant=0); I=a[::-1].astype(float); I=I[:int(W/ST),:int(L/ST)]; g=I.mean(-1); m=uniform_filter(g,25); ok=np.abs(g-m)<22; ok&=~((I[...,1]>I[...,0]*1.06)&(I[...,1]>I[...,2]*1.08)); ok[:4]=ok[-4:]=False; ok[:,:4]=ok[:,-4:]=False
    ud=[]; del_op(I,ok,0,I.shape[1]*ST,0,I.shape[0]*ST,ud); ud=[q for q in ud if q[4] is not None]
    if len(ud)<2: return None
    l=[q[4].mean() for q in ud]
    if min(ok[int(q[2]/ST):int(q[3]/ST),int(q[0]/ST):int(q[1]/ST)].mean() for q in ud)<.6: return None   # et træ dækker taget
    if min(l)<.6*max(l): return None   # skygge
    for q in ud: q[:4]=[round(float(v),1) for v in q[:4]]; q[1]=round(float(L),1) if q[1]>I.shape[1]*ST-.15 else q[1]; q[3]=round(float(W),1) if q[3]>I.shape[0]*ST-.15 else q[3]; q[4]=[int(round(float(v))) for v in q[4]]
    return ud
kan=lambda d:d['t']=='flad' and 'z' in d and len(d['p'])==8 and Polygon(np.array(d['p']).reshape(-1,2)/10).area>=MINDST
if __name__=='__main__':
    if ARG and ARG[0]=='_maal':
        for k in ARG[1:]:
            try: print(json.dumps([k,{str(j):x for j,d in enumerate(H[k]['dele']) if kan(d) for x in[felter(d)] if x}]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    else:
        T=time.time(); L=[k for k in(ARG or H) if any(kan(d) for d in H[k]['dele'])]; noegle(); n=max(1,min(7,(os.cpu_count() or 4)-3))
        with ThreadPoolExecutor(n) as ex: R=[json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,'_maal',*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,[L[i::n] for i in range(n) if L[i::n]]) for l in r.splitlines()]
        os.makedirs(f'{HER}/tagfelter',exist_ok=True); f=f'{HER}/tagfelter/{OMR}.json'; F=json.load(open(f)) if os.path.exists(f) else {}
        for r in R:
            if r[1] is None: print('  kunne ikke læses:',*r[::2]); continue
            F.pop(r[0],None)
            if r[1]: F[r[0]]=r[1]
        open(f,'w').write('{\n'+',\n'.join(f'"{k}":'+json.dumps(x,separators=(',',':')) for k,x in sorted(F.items()))+'\n}\n'); print(len(L),'huse med fladt tag,',sum(len(x) for x in F.values()),'tage med felter på',len(F),'huse',round(time.time()-T),'s')
