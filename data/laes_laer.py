# Lærer laes.py at kende en åbning. Træerne skrives i data/laes_model.json. Kør: python laes_laer.py <mappe med lærestof fra laes.py _data> [antal træer]
# Huse i filer, der begynder med "proeve", bruges kun til at måle med.
import sys,os,json,glob,pickle,time,numpy as np
M=sys.argv[1]; NT=int(sys.argv[2]) if len(sys.argv)>2 else 220; DY,LR,NB=5,.09,48; UD=os.path.join(os.path.dirname(os.path.abspath(__file__)),'laes_model.json')
def hent(m): return [r for f in sorted(glob.glob(f'{M}/{m}*.pkl')) for r in pickle.load(open(f,'rb'))]
def maal2(R,p,krav,mi=.25):   # det samme, men efter at rækkerne er rettet ind
    t=np.zeros(3); i=0; st=laes.ST
    for r in R:
        B,G,h=r[5],r[8],r[4]; n=len(B); q=p[i:i+n]; i+=n; t[1]+=len(G); F=laes.raekker(B,q,h,krav); t[0]+=len(F)
        if F and len(G): y=np.array([[laes.iou([0,r[3]+f[0]*st,(h-f[3])*st,(f[1]-f[0])*st,(f[3]-f[2])*st],[0,*g]) for g in G] for f in F])
        else: continue
        while y.max()>=mi: a,b=np.unravel_index(y.argmax(),y.shape); t[2]+=1; y[a]=-1; y[:,b]=-1
    return t
def maal(R,p,krav,mi=.25):   # fund, facit, rigtige
    t=np.zeros(3); i=0
    for r in R:
        B,Y=r[5],r[7]; n=len(B); q=p[i:i+n]; i+=n; t[1]+=Y.shape[1]
        if not n: continue
        v=laes.vaelg(B,q,krav); t[0]+=len(v)
        if Y.shape[1] and v:
            y=Y[v].copy()
            while y.max()>=mi: a,b=np.unravel_index(y.argmax(),y.shape); t[2]+=1; y[a]=-1; y[:,b]=-1
    return t
def laer(X,y):
    ed=[np.unique(np.quantile(X[:,f],np.linspace(0,1,NB+1)[1:-1])) for f in range(X.shape[1])]; Q=np.stack([np.searchsorted(ed[f],X[:,f],'left') for f in range(X.shape[1])],1).astype(np.int32); st=float(y.mean()); p=np.full(len(y),st); tr=[]; rg=np.random.default_rng(1)
    for n in range(NT):
        g=y-p; u=np.flatnonzero(rg.random(len(y))<.5); i=np.zeros(len(y),np.int32); F,TH=[],[]; fs=rg.choice(X.shape[1],min(20,X.shape[1]),replace=False); gu=g[u]
        for d in range(DY):
            K=2**d; bedst=np.zeros(K); bf=np.zeros(K,int); bt=np.full(K,NB)
            for f in fs:
                k=i[u]*NB+Q[u,f]; G=np.bincount(k,gu,K*NB).reshape(K,NB).cumsum(1); C=np.bincount(k,minlength=K*NB).reshape(K,NB).cumsum(1); gt,ct=G[:,-1:],C[:,-1:]; v=G**2/(C+20)+(gt-G)**2/(ct-C+20)-gt**2/(ct+20); v[(C<25)|(ct-C<25)]=-1; a=v.argmax(1); w=v[np.arange(K),a]; b=w>bedst; bedst[b]=w[b]; bf[b]=f; bt[b]=a[b]
            F+=bf.tolist(); TH+=[float(ed[f][t]) if t<len(ed[f]) else 1e9 for f,t in zip(bf,bt)]; i=2*i+(Q[np.arange(len(y)),bf[i]]>bt[i])
        W=np.bincount(i[u],gu,2**DY)/(np.bincount(i[u],minlength=2**DY)+20)*LR; p+=W[i]; tr.append([F,TH,[round(float(w),5) for w in W]])
    return dict(start=st,dybde=DY,traer=tr)
if __name__=='__main__':
    T=time.time(); L=[r for r in hent('laer') if len(r[5])]; X=np.concatenate([r[6] for r in L]); y=np.concatenate([r[7].max(1) if r[7].shape[1] else np.zeros(len(r[5])) for r in L]); y=np.where(y<.2,0,y); print(len(L),'vægge',X.shape,'rigtige',(y>.5).mean().round(3),round(time.time()-T),'s',flush=True)
    MO=laer(X,y) if NT else json.load(open(UD)); NT and json.dump(MO,open(UD,'w'),separators=(',',':')); print('lært',round(time.time()-T),'s',flush=True)
    sys.argv=['laes.py','horsens','stensballe','ingen']; import laes
    for m in('proeve_store','proeve_smaa'):
        R=hent(m); q=laes.doem(np.concatenate([r[6] for r in R if len(r[5])]),MO)
        for k in(.16,.2,.25,.3): t=maal(R,q,k); print(m,k,f'finder {t[2]/t[1]:.0%}, rigtige {t[2]/t[0]:.0%}, F {2*t[2]/(t[0]+t[1]):.3f}',t.astype(int).tolist())
        for k in(.18,.22,.26): t=maal2(R,q,k); print('  med rækker',k,f'finder {t[2]/t[1]:.0%}, rigtige {t[2]/t[0]:.0%}, F {2*t[2]/(t[0]+t[1]):.3f}')
        mu=sum((r[7].max(0)>=.5).sum() for r in R if r[7].size)/sum(r[7].shape[1] for r in R); print('  forslagene dækker',round(float(mu),2))
