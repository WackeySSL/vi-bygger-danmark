# Lærer laes.py at kende en åbning. Det sker i tre trin, og alle skrives i data/laes_model.json. Del de læste huse i tre, så hvert trin får sine egne: ellers tror det næste trin for meget på det forrige.
#   1. punkt:  er dette punkt en del af en åbning?           laes.py <by> <område> _punkter <mappe>/punkter_1.npz <huse>    og så  laes_laer.py punkt <mappe>
#   2. punkt2: det samme, når man også kender naboerne       laes.py <by> <område> _punkter2 <mappe>/punkter2_1.npz <huse>  og så  laes_laer.py punkt2 <mappe>
#   3. dom:    er denne firkant en åbning?                   laes.py <by> <område> _data <mappe>/laer_1.pkl <huse>          og så  laes_laer.py dom <mappe>
# I trin 2 og 3 flyttes en væg, der er læst skævt, på plads efter fotoet, før der læres af den. Huse i filer, der begynder med "proeve", bruges kun til at måle med, og dem flyttes der ikke på.
import sys,os,json,glob,pickle,time,numpy as np
from concurrent.futures import ThreadPoolExecutor
UD=os.path.join(os.path.dirname(os.path.abspath(__file__)),'laes_model.json')
def hent(M,m): return [r for f in sorted(glob.glob(f'{M}/{m}*.pkl')) for r in pickle.load(open(f,'rb'))]
def laer(X,y,w,nt,dy,lr,nf,nu,mi):   # små træer, der hver retter lidt på det, de forrige tog fejl af. nt træer med dybde dy, nf tal og nu rækker pr. træ, mindst mi i hvert blad
    NB=64; F=X.shape[1]; n=len(y); rg=np.random.default_rng(1); ex=ThreadPoolExecutor(8); s=rg.choice(n,min(n,100000),replace=False); ed=[np.unique(np.quantile(X[s,f],np.linspace(0,1,NB+1)[1:-1])) for f in range(F)]
    Q=np.stack(list(ex.map(lambda f:np.searchsorted(ed[f],X[:,f],'left').astype(np.uint8),range(F)))); st=float(np.average(y,weights=w)); p=np.full(n,st); tr=[]; T=time.time()
    for t in range(nt):
        u=np.sort(rg.choice(n,min(nu,n//2),replace=False)); wu=w[u]; g=(y-p)[u]*wu; i=np.zeros(len(u),np.int64); q=Q[:,u]; fs=rg.choice(F,nf,replace=False); FE,TH,lag=[],[],[]
        for d in range(dy):
            M=2**d
            def et(f):   # det bedste sted at dele på tal nr. f
                k=i*NB+q[f]; G=np.bincount(k,g,M*NB).reshape(M,NB).cumsum(1); C=np.bincount(k,wu,M*NB).reshape(M,NB).cumsum(1); gt,ct=G[:,-1:],C[:,-1:]; v=G**2/(C+mi)+(gt-G)**2/(ct-C+mi)-gt**2/(ct+mi); v[(C<mi)|(ct-C<mi)]=-1; a=v.argmax(1); return v[np.arange(M),a],a
            r=list(ex.map(et,fs)); V=np.stack([a for a,_ in r]); b=V.argmax(0); bf=fs[b]; bt=np.where(V.max(0)>0,np.stack([a for _,a in r])[b,np.arange(M)],NB); FE+=bf.tolist(); TH+=[float(f'{ed[f][k]:.4g}') if k<len(ed[f]) else 1e9 for f,k in zip(bf,bt)]; i=2*i+(q[bf[i],np.arange(len(u))]>bt[i]); lag.append((bf,bt))
        W=np.bincount(i,g,2**dy)/(np.bincount(i,wu,2**dy)+mi)*lr
        def laeg(c):
            j=np.zeros(len(c),np.int64)
            for bf,bt in lag: j=2*j+(Q[bf[j],c]>bt[j])
            p[c]+=W[j]
        list(ex.map(laeg,np.array_split(np.arange(n),8))); tr.append([FE,TH,[round(float(x),5) for x in W]])
        if t%50==49: print(t+1,'træer, fejl',round(float(np.average((y-p)**2,weights=w)),4),round(time.time()-T),'s',flush=True)
    return dict(start=st,dybde=dy,traer=tr)
def maal(R,p,krav,mi=.25):   # fund, facit og rigtige, efter at rækkerne er rettet ind
    t=np.zeros(3); i=0; st=laes.ST
    for r in R:
        B,G,h=r[5],r[8],r[4]; n=len(B); q=p[i:i+n]; i+=n; t[1]+=len(G); F=laes.raekker(B,q,h,krav); t[0]+=len(F)
        if F and len(G): y=np.array([[laes.iou([0,r[3]+f[0]*st,(h-f[3])*st,(f[1]-f[0])*st,(f[3]-f[2])*st],[0,*g]) for g in G] for f in F])
        else: continue
        while y.max()>=mi: a,b=np.unravel_index(y.argmax(),y.shape); t[2]+=1; y[a]=-1; y[:,b]=-1
    return t
if __name__=='__main__':
    hvad,M=sys.argv[1:3]; MO=json.load(open(UD)) if os.path.exists(UD) else {}; gem=lambda:json.dump(MO,open(UD,'w'),separators=(',',':'))
    if hvad in('punkt','punkt2'):
        Z=[np.load(f) for f in sorted(glob.glob(f'{M}/punkter{hvad[5:]}_*.npz'))]; X=np.concatenate([z['X'] for z in Z]).astype(np.float32); y=np.concatenate([z['Y'] for z in Z]); print(X.shape,'i en åbning',y.mean().round(3),flush=True); w=np.where(y>0,1,2.); MO[hvad]=laer(X,y,w/w.mean(),200,6,.1,28,400000,55); gem()
    else:
        L=[r for r in hent(M,'laer') if len(r[5])]; X=np.concatenate([r[6] for r in L]); y=np.concatenate([r[7].max(1) if r[7].shape[1] else np.zeros(len(r[5])) for r in L]); y=np.where(y<.2,0,y); print(len(L),'vægge',X.shape,flush=True); MO['dom']=laer(X,y,np.ones(len(y)),300,5,.09,24,10**9,20); gem()
        sys.argv=['laes.py','horsens','stensballe','ingen']; import laes
        for m in('proeve_store','proeve_smaa'):
            R=hent(M,m)
            if not R: continue
            q=laes.doem(np.concatenate([r[6] for r in R if len(r[5])]),MO['dom'])
            for k in(.2,.23,.26,.3): t=maal(R,q,k); print(m,k,f'finder {t[2]/t[1]:.0%}, rigtige {t[2]/t[0]:.0%}, F {2*t[2]/(t[0]+t[1]):.3f}')
