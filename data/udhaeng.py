# Finder steder, hvor væggen mangler, og man kan gå ind under taget: åbne hjørner, overdækkede indgange og indbyggede carporte. Kør: python udhaeng.py <by> <område> [husnumre] --noegle <fil>
# Forslagene lægges i data/raa/<by>/udhaeng_<område>.json med ark i data/raa/<by>/udhaeng/. De rigtige skrives i data/udhaeng/<område>.json, se data/OPSKRIFT.md.
# Sådan virker det: mangler væggen, kan man se gulvet under taget. Scriptet lægger fotoene ned på gulvet inde bag væggen og sammenligner dem. Er fotoene enige om gulvet, men uenige om væggen, er der åbent.
import sys,subprocess,time,warnings; warnings.simplefilter('ignore')
import ark as A
from ark import *
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import uniform_filter1d,gaussian_filter
ST=.06; IND=3.; MINDST=100   # meter pr. punkt, så langt ind ses der efter gulvet, og mindste bygning i m2
def plan(f,P):   # fotoets farver i punkterne P (...,3)
    q=hg.til(P[...,:2].reshape(-1,2)); s=foto(f); U,V_=s.ret(q[:,0].reshape(P.shape[:-1]),q[:,1].reshape(P.shape[:-1]),P[...,2]); u0,v0=math.floor(U.min())-2,math.floor(V_.min())-2; b=s.klip(u0,v0,math.ceil(U.max())+3,math.ceil(V_.max())+3).astype(np.float32); return np.stack([map_coordinates(b[...,c],[V_-v0,U-u0],order=1,mode='nearest') for c in range(3)],-1)
def enig(I,w):   # hvor enige fotoene er i et vindue, der er w bredt langs væggen
    I=np.stack([gaussian_filter(i.mean(-1),1) for i in I]); m=uniform_filter1d(I.mean(1),w,axis=1)[:,None]; D=I-m; sd=np.sqrt(uniform_filter1d((D**2).mean(1),w,axis=1)+20); k=len(I); c=0
    for a in range(k):
        for b in range(a): c=c+uniform_filter1d((D[a]*D[b]).mean(0),w)/(sd[a]*sd[b])
    return c/(k*(k-1)/2)
def vaeg(v):
    kd=[f for _,f in A.kandidater(v,9) if A.aabent(v,f)>=.7][:5]
    if len(kd)<3: return None
    L=v['L']; u=(v['b']-v['a'])/L; s=np.arange(ST/2,L,ST); ydre=[v['a']+u*q+v['n']*.6 for q in np.arange(.3,L,1.)]; z0=float(np.median([hoejde(*q) for q in ydre])); H_=v['top']-z0
    if H_<2.2: return None
    d=np.arange(.15,IND,ST); S_,D_=np.meshgrid(s,d); G=np.dstack([v['a'][0]+u[0]*S_-v['n'][0]*D_,v['a'][1]+u[1]*S_-v['n'][1]*D_,np.full(S_.shape,z0+.03)]); z=np.arange(.1,min(H_-.2,2.6),ST); S2,Z2=np.meshgrid(s,z); W=np.dstack([v['a'][0]+u[0]*S2,v['a'][1]+u[1]*S2,z0+Z2])
    FG=[plan(f,G) for f in kd]; FW=[plan(f,W) for f in kd]; w=int(1.8/ST); g,h=enig(FG,w),enig(FW,w); gr=np.mean([(a[...,1]>a[...,0]*1.05)&(a[...,1]>a[...,2]*1.07) for a in FG]); ok=(g>.45)&(g-h>.2)|(g>.8)&(1-g<.6*(1-h)); ud=[]; i=0
    while i<len(s):
        if not ok[i]: i+=1; continue
        e=i
        while e+1<len(s) and ok[e+1]: e+=1
        if (e-i+1)*ST>=1.: ud.append([round(max(0,i*ST-.5),1),round(min(L,(e+1)*ST+.5),1),round(float(g[i:e+1].mean()),2),round(float(h[i:e+1].mean()),2)])
        i=e+1
    return ud,FG,round(float(gr),2)
def hjoerner(k,F):   # to vægge, der mødes og begge er åbne ved hjørnet: [del, hjørne, meter langs den første væg, meter langs den næste]
    A_={}; ud=[]
    for n,a,L in F: _,j,i,s0=n.split('_'); A_.setdefault((int(j),int(i)),[]).append((a,int(s0)+L))
    for (j,i),l in A_.items():
        p=np.array(H[k]['dele'][j]['p']).reshape(-1,2)/10; n=len(p); L=float(np.hypot(*(p[(i+1)%n]-p[i])))
        for a,_ in l:
            for b,_ in A_.get((j,(i+1)%n),[]):
                x=[q for q in a if q[1]>L-.7]; y=[q for q in b if q[0]<.7]
                if x and y: ud.append([j,(i+1)%n,round(L-x[0][0],1),round(y[0][1],1)])
    return ud
def hus(k,mappe):
    ud=[]
    for v in A.vaegge(k,3.):
        r=vaeg(v)
        if not r or not r[0] or r[2]>.25: continue
        n=f"{k}_{v['del_']}_{v['kant']}_{round(v['s0'])}"; ud.append([n,[[round(v['s0']+a,1),round(v['s0']+b,1),g,h] for a,b,g,h in r[0]],round(v['L'],1)]); f=A.bedste(v,1)[0][1] if A.bedste(v,1) else None
        if f is None: continue
        im=[Image.fromarray(lys(ret_op(v,f,st=.04,ned=.2,op=.3,kant=0))),Image.fromarray(lys(r[1][0][::-1])).resize((int(v['L']/.04),int(IND/.04))),Image.fromarray(lys(r[1][-1][::-1])).resize((int(v['L']/.04),int(IND/.04)))]; W=Image.new('RGB',(max(320,im[0].width),sum(i.height+4 for i in im)+18),'#222'); q=ImageDraw.Draw(W); q.text((2,1),n,fill='yellow',font=FT); y=18
        for i in im: W.paste(i,(0,y)); y+=i.height+4
        for a,b,*_ in r[0]: q.line([(a/.04,19),(b/.04,19)],fill='#00ffff',width=4)
        W.save(f'{mappe}/{n}.jpg',quality=88)
    return ud
if __name__=='__main__':
    ud=f'{RAA}udhaeng'; os.makedirs(ud,exist_ok=True)
    if ARG and ARG[0]=='_maal':
        for k in ARG[1:]:
            try: print(json.dumps([k,hus(k,ud)]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    else:
        T=time.time(); stor=lambda h:all('z' in d for d in h['dele']) and sum(Polygon(np.array(d['p']).reshape(-1,2)/10).area for d in h['dele'])>=MINDST; L=ARG or [k for k,h in H.items() if stor(h)]; noegle(); n=max(1,min(7,(os.cpu_count() or 4)-3))
        with ThreadPoolExecutor(n) as ex: R=[json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,'_maal',*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,[L[i::n] for i in range(n) if L[i::n]]) for l in r.splitlines()]
        [print('  kunne ikke læses:',*r[::2]) for r in R if r[1] is None][:5]; F=[x for r in R if r[1] for x in r[1]]; HJ={r[0]:h for r in R if r[1] for h in [hjoerner(r[0],r[1])] if h}; json.dump(HJ,open(f'{RAA}udhaeng_{OMR}_hjoerner.json','w')); [print('åbent hjørne',k,*h) for k,l in HJ.items() for h in l]; json.dump(F,open(f'{RAA}udhaeng_{OMR}.json','w')); print(len(L),'huse,',sum(len(x[1]) for x in F),'mulige åbninger på',len({x[0].split('_')[0] for x in F}),'huse',round(time.time()-T),'s')
