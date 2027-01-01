# Måler væggenes farve på skråfoto for alle huse i et område. Kør: python mure.py <by> <område> <alle|felt ...|husnumre> --noegle <fil>
# Hver fri væg ses forfra på det skråfoto, der ser den bedst. Farven tages fra 0,9 til 2,2 meter over jorden (under tagfoden), uden ruder og planter foran.
# Fotoets klokkeslæt fortæller, hvor solen stod, så en væg i sol og en væg i skygge kan regnes om til samme lys. Det rå resultat (hver væg for sig)
# ligger i data/raa/<by>/mure_<område>.json, og den farve, hver del af huset får, i data/mure/<område>.json {hus: {del: '#rrggbb'}}.
# Farven er den, væggen har på fotoet, når solen står skråt på den. byg.py regner den om til kortets farve (skaerm.py).
# Fotos hentes i halv skarphed: det er nok til en farve.
import sys,subprocess,glob,threading
from concurrent.futures import ThreadPoolExecutor
from ark import *
import skaerm
FIL=f'{HER}/mure/{OMR}.json'; RAAFIL=f'{RAA}mure_{OMR}.json'; ST=.12
def baand(w):   # det stykke af væggen, farven tages fra: over fliser og buske foran væggen, og under tagfoden og dens skygge
    if w['top']-w['z0']>6: return w['z0']+2.8,w['top']-.3   # en høj væg: over soklen, som tit er mørk, og op til taget
    lo,hi=w['z0']+.9,min(w['z0']+2.2,w['top']-.3); return (lo,hi) if hi-lo>=.5 else (w['z0']+.4,max(w['z0']+.9,w['top']-.2))
def strimmel(w,f):   # væggen set lige forfra
    L=w['L']; u=(w['b']-w['a'])/L; s=np.arange(.3,L-.3,ST); lo,hi=baand(w); z=np.arange(hi,lo,-ST); S_,Z=np.meshgrid(s,z); X=w['a'][0]+u[0]*S_; Y=w['a'][1]+u[1]*S_
    q=hg.til(np.c_[X[0],Y[0]]); E,N=np.broadcast_to(q[:,0],X.shape),np.broadcast_to(q[:,1],X.shape); s_=foto(f,1); U,V_=s_.ret(E,N,Z); u0,v0=math.floor(U.min())-2,math.floor(V_.min())-2; a=s_.klip(u0,v0,math.ceil(U.max())+3,math.ceil(V_.max())+3).astype(np.float32)
    return np.stack([map_coordinates(a[...,c],[V_-v0,U-u0],order=1,mode='nearest') for c in range(3)],-1)
def vaegfarve(a,sol_=True):   # væggens egen farve: den farve, der er mest af, når planter er taget fra. I sol er det den lyseste farve, der fylder mindst en femtedel
    b=a.reshape(-1,3); g=b.mean(1); gr=(b[:,1]>b[:,0]+4)&(b[:,1]>b[:,2]+4); b,g=b[~gr],g[~gr]   # (ruder er mørke i sol, men kan spejle himlen i skygge)
    if len(b)<40: return None
    h=np.convolve(np.bincount((g/10).astype(int),minlength=27),[.5,1,.5],'same'); top=[k for k in range(27) if h[k]>=h[max(0,k-1)] and h[k]>=h[min(26,k+1)] and (np.abs(g-(k*10+5))<=15).mean()>=.2]
    m=(max(top) if sol_ and top else int(h.argmax()))*10+5; return np.median(b[np.abs(g-m)<=12],0),float(gr.mean())
def raa(k):   # hver væg: [del, side, længde, hvor lige fotoet ser på den, andel planter, sol på væggen (0 = skygge), solens højde, rød, grøn, blå]
    ud=[]
    for w in vaegge(k):
        if w['L']<1.8: continue
        for cs,f in bedste(w,1):
            s=sol(f); ns=float(max(0,s[0]*w['n'][0]+s[1]*w['n'][1]))
            try: v=vaegfarve(strimmel(w,f),ns>.12)
            except Exception: v=None
            if v is not None: ud.append([w['del_'],w['kant'],round(w['L'],1),round(cs,2),round(v[1],2),round(ns,3),round(float(s[2]),3),*(int(round(x)) for x in v[0])])
    return ud
LOFT=3e9   # så meget må de hentede fotos fylde. De ældste slettes først
def ryd():
    F=[]
    for p in glob.glob(RAA+'fotolager/*'):   # en fil kan nå at blive flyttet af en anden tråd, mens der ryddes
        try: F.append((os.path.getmtime(p),os.path.getsize(p),p))
        except OSError: pass
    F.sort(); n=sum(f[1] for f in F)
    for _,st_,p in F:
        if n<LOFT: break
        try: os.remove(p); n-=st_
        except FileNotFoundError: pass
def sted(k): p=np.concatenate([np.array(d['p']).reshape(-1,2)/10 for d in H[k]['dele']]); c=(p.min(0)+p.max(0))/2; return (int(c[0]//FELT),int(c[1]//FELT),k)   # naboer efter hinanden, så de deler fotos
# ---- fra vægge til én farve pr. del
# Lyset på en væg i forhold til en vandret flade i sol. SKY_V er himlens lys på en væg og SKY_F på en vandret flade, begge i forhold til solens.
# Målt i Stensballe: 9.700 par af vægge på samme hus, én i sol og én i skygge (skyggen har 21-27 % af solvæggens lys), og plæner i skygge mod plæner i sol.
SKY_V=np.array([.157,.166,.224]); SKY_F=np.array([.15,.14,.2]); ANTAL=180
def lys(ns,sz): return ((ns if ns>.12 else 0)+SKY_V)/(sz+SKY_F)
def hus(V,areal):   # {del: farve som lineære tal}. Den væg, der ses bedst og står klarest i solen, bestemmer. En del, der kun er set i skygge, følger husets største del, medmindre den er tydeligt mørkere
    S,K={},{}
    for d,_,L,cs,gr,ns,sz,*c in V:
        if gr<=.4 and not .12<ns<.3: (S if ns>=.3 else K).setdefault(d,[]).append((max(.001,min(1,L/4)*cs*(1-gr)*min(1,ns/.5 if ns else 1)),skaerm.lin(np.array(c,float)/255)/lys(ns,sz)))   # strejflys (sol under 0,3) er for usikkert
    bedst=lambda l:(lambda q:np.average([t[1] for t in q],axis=0,weights=[t[0] for t in q]))([t for t in l if t[0]>=.7*max(u[0] for u in l)])
    sol={d:bedst(l) for d,l in S.items()}; sky={d:bedst(l) for d,l in K.items()}
    if not sol: return sky
    stor=max(sol,key=lambda d:areal.get(d,0)); ud=dict(sol)
    for d,c in sky.items():
        if d not in ud: f=float((c/sky[stor]).mean()) if stor in sky else float(c.mean()/sol[stor].mean()); ud[d]=sol[stor]*f if f<.6 else sol[stor]
    return ud
def afgoer(R_):
    F={k:{d:np.clip(c,.012,1) for d,c in hus(V,{j:Polygon(np.array(q['p']).reshape(-1,2)/10).area for j,q in enumerate(H[k]['dele'])}).items()} for k,V in R_.items() if k in H}
    C=np.array([255*skaerm.srgb(np.clip(c*lys(.6,.8),0,1)) for v in F.values() for c in v.values()]); from scipy.cluster.vq import kmeans2   # som væggen ser ud på fotoet, når solen står skråt på den
    if len(C)>ANTAL: m,l=kmeans2(C,ANTAL,minit='++',seed=7,iter=40); C=m[l]   # så få farver, at de kan deles om pladserne i kortets fil
    C=iter(C); return {k:{str(d):skaerm.hx(next(C)) for d in v} for k,v in F.items() if v}
if __name__=='__main__':
    if ARG[0]=='del':
        for k in ARG[1:]:
            try: print(json.dumps([k,raa(k)]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    else:
        T=time.time(); os.makedirs(os.path.dirname(FIL),exist_ok=True); UD=json.load(open(RAAFIL)) if os.path.exists(RAAFIL) else {}
        maalte=sorted([k for k,h in H.items() if all('z' in d for d in h['dele'])],key=sted); huse=[k for k in maalte if k not in UD] if ARG[0]=='alle' else [] if ARG[0]=='afgoer' else [k for a in ARG for k in ([a] if a[0]=='g' else i_felt(a))]
        if huse:
            noegle(); n=max(1,min(6,(os.cpu_count() or 4)//2)) if NFIL else 1; B=[huse[i::n] for i in range(n) if huse[i::n]]
            laas=threading.Lock()
            def koer(b):
                for i in range(0,len(b),30):
                    r=[json.loads(l) for l in subprocess.run([sys.executable,__file__,BY,OMR,'del',*b[i:i+30],*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout.splitlines() if l.startswith('[')]
                    with laas:
                        UD.update({q[0]:q[1] for q in r if q[1] is not None}); print(f'{time.time()-T:5.0f}s',len(UD),'huse',flush=True)
                        if b is B[0]:   # gem undervejs, så det kan stoppes og startes igen
                            try: json.dump(UD,open(RAAFIL+'.ny','w')); os.replace(RAAFIL+'.ny',RAAFIL); ryd()
                            except Exception as e: print('kunne ikke gemme undervejs:',e,flush=True)
            with ThreadPoolExecutor(n) as ex: list(ex.map(koer,B))
            json.dump(UD,open(RAAFIL,'w'))
        F=afgoer(UD)
        with open(FIL,'w') as o: o.write('{\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,separators=(',',':')) for k,v in sorted(F.items()))+'\n}\n')
        print('vægge målt på',len(UD),'huse;',len(F),'har fået farve;',round(time.time()-T),'s:',FIL)
