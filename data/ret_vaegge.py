# Retter vægge, hvor vinduer og døre er læst skævt. Kør: python ret_vaegge.py <by> <område> find [huse] --noegle <fil>     og så: python ret_vaegge.py <by> <område> skriv
# Et skråfoto kan ligge 10-70 cm forkert. En læsning fra ét foto arver fejlen. Her lægges alle fotos af væggen oven i hinanden, og midten af dem gælder.
# Ligger hele huset forskudt på fotoene, er vinduerne læst rigtigt fra hjørnet. Derfor trækkes hjørnernes forskydning fra, og en væg uden to tydelige hjørner flyttes ikke til siden.
# Væggens åbninger flyttes samlet. Det sker kun, når to ting er enige: punktkortet fra laes.py og de skarpe kanter på fotoet. Døre bliver på jorden. Fundene ligger i data/raa/<by>/ret_<område>.json, til de skrives.
import sys
import laes
from laes import *
MX,MIND=8,.25   # søg op til 80 cm, og lad væggen være, hvis den er mindre end 25 cm skæv
def kant(i):   # mønsteret på væggen uden lys og skygge, i 10 cm
    a=np.log(halv(i.astype(np.float32)).mean(-1)+12); return np.clip(a-uf(a,(15,21),mode='nearest'),-.5,.5)
def skub(a,b,m):   # hvor meget b skal flyttes for at ligge oven i a
    h,w=a.shape; R=np.full((2*m+1,2*m+1),-1.)
    for y in range(-m,m+1):
        for x in range(-m,m+1):
            p=a[max(0,-y):h-max(0,y),max(0,-x):w-max(0,x)]; q=b[max(0,y):h-max(0,-y),max(0,x):w-max(0,-x)]; p=p-p.mean(); q=q-q.mean(); R[y+m,x+m]=(p*q).sum()/np.sqrt((p*p).sum()*(q*q).sum()+1e-6)-.004*(abs(x)+abs(y))
    j=np.unravel_index(R.argmax(),R.shape); return (j[0]-m,j[1]-m) if R[j]>.25 else None
def midt(I):   # fotoene lagt oven i hinanden, med midten af dem som det rigtige sted. Dem, der ikke passer med de andre, er ude
    K=[kant(i) for i in I]; h,w=K[0].shape; m=min(MX,h//4,w//4); best=None
    for r in range(min(3,len(I))):   # det foto, flest andre passer med, er udgangspunkt
        s=[(0,0) if i==r else skub(K[r],K[i],m) for i in range(len(I))]; n=sum(x is not None for x in s)
        if best is None or n>best[0]: best=(n,s)
    n,s=best
    if n<3: return None
    c=np.median([x for x in s if x is not None],0); H_,W_=I.shape[1:3]; ud=[]
    for i,x in zip(I,s):
        if x is not None: y,x=[int(round(2*(q-o))) for q,o in zip(x,c)]; ud.append(i[np.clip(np.arange(H_)+y,0,H_-1)][:,np.clip(np.arange(W_)+x,0,W_-1)])
    return np.stack(ud)
def skaev(I,v,G):   # (til højre, op) i meter, og hvor meget bedre punktkort og kanter passer
    x=punkttal(I,v,tagkant(v,I.shape[2])); h,w=x.shape[:2]; p=gennemsyn(x,MODEL['punkt']); p=uf(gennemsyn(np.concatenate([x,naboer(p)],-1),MODEL['punkt2']),3,mode='nearest'); a=np.log(np.median([halv(i.astype(np.float32)).mean(-1) for i in I],0)+12); gx,gy=uf(np.abs(np.gradient(a,axis=1)),(1,3)),uf(np.abs(np.gradient(a,axis=0)),(3,1)); gx,gy=gx/(gx.mean()+.01),gy/(gy.mean()+.01)
    def tal_(dx,dy):
        P_,K_=[],[]
        for q in G:
            y=0 if q[2]<.1 else dy; x0,x1,y0,y1=[int(round(c)) for c in((q[1]-v['s0'])*10+dx,(q[1]+q[3]-v['s0'])*10+dx,h-(q[2]+q[4])*10-y,h-q[2]*10-y)]; X0,X1,Y0,Y1=max(0,x0),min(w,x1),max(0,y0),min(h,y1)
            if X1-X0<2 or Y1-Y0<2: P_.append(-.3); K_.append(0.); continue
            i=p[Y0:Y1,X0:X1]; o=p[max(0,y0-3):y1+3,max(0,x0-3):x1+3]; n=o.size-i.size; P_.append(i.mean()-((o.sum()-i.sum())/n if n else 0)); k=[gx[Y0:Y1,c].mean() for c in(x0,x1) if 0<=c<w]+[gy[c,X0:X1].mean() for c in(y0,y1) if 0<=c<h-2]; K_.append(np.mean(k) if k else 0.)
        return np.mean(P_),np.mean(K_)
    R=range(-MX,MX+1); dor=all(q[2]<.1 for q in G); T={(a_,b_):tal_(a_,b_) for a_ in R for b_ in([0] if dor else R)}; f=lambda k:T[k][0]+.12*T[k][1]-.004*(abs(k[0])+abs(k[1])); b=max(T,key=f); return b[0]/10,b[1]/10,T[b][0]-T[0,0][0],T[b][1]-T[0,0][1],T[b][0]
def sikker(r): dx,dy,dp,dk,p=r; return max(abs(dx),abs(dy))>=MIND and max(abs(dx),abs(dy))<MX/10-.05 and (dp>.04 and dk>.1 and p>.12 or dp>-.02 and dk>.6 and dy>.25 and abs(dx)<.25) and (dy>-.25 or dk>1)
def hjoerner(v,KM=15):   # hvor meget væggens to lodrette kanter ligger til højre (+) for kortets, i meter. None: kanterne er ikke tydelige
    k=KM/10; P_=np.array(H[v['k']]['dele'][v['del_']]['p']).reshape(-1,2)/10; lg=float(np.hypot(*(P_[(v['kant']+1)%len(P_)]-P_[v['kant']])))
    if v['s0']>=.3 or v['s0']+v['L']<=lg-.3: return None   # en anden bygning dækker en del af væggen
    u=(v['b']-v['a'])/np.hypot(*(v['b']-v['a'])); tk=tagkant(v,max(8,int(v['L']*10)))-v['z0']; I,_=billeder(dict(v,a=v['a']-u*k,b=v['b']+u*k,L=v['L']+2*k,top=v['top']+1),7)
    I=midt(I) if I is not None and len(I)>2 else None
    if I is None: return None
    a=np.log(np.median([halv(i.astype(np.float32)) for i in I],0)+12); h,w=a.shape[:2]; E=[]
    for x0,t in((KM,tk[0]),(w-KM,tk[-1])):   # et lodret skel, der er der i hele væggens højde
        b=a[max(0,int(h-t*10)+2):h-4]
        if len(b)<6: return None
        d=b[:,3:]-b[:,:-3]; m=np.median(d,0); e=np.abs(m).mean(-1)*np.clip((np.sign(d)==np.sign(m)).mean(0).mean(-1)-.5,0,1)*2; E.append(e[np.clip(np.arange(x0-12,x0+9),0,len(e)-1)])
    T=[(min(E[0][i],.5)+min(E[1][j],.5)-.004*abs(i+j-20),i,j) for i in range(21) for j in range(21) if -4<=i-j<=16]; _,i,j=max(T); return (i+j-20)/20 if min(E[0][i],E[1][j])>=.06 else None
def find(k):
    ud=[]
    for v,G in facit(k):
        if not G: continue
        I,_=billeder(v,7)
        if I is None or len(I)<3: continue
        I=midt(I)
        if I is None: continue
        r=[round(float(x),3) for x in skaev(I,v,G)]
        if abs(r[0])>=MIND and sikker(r): c=hjoerner(v); g=0. if c is None else max(0.,abs(r[0])-max(0.,c*np.sign(r[0]))); r[0]=round(float(g*np.sign(r[0])),2) if g>=MIND else 0.
        ud.append([v['del_'],v['kant'],round(v['s0'],2),round(v['L'],2),*r])
    return ud
if __name__=='__main__':
    fil=f'{RAA}ret_{OMR}.json'
    if ARG[0]=='_find':
        for k in ARG[1:]:
            try: print(json.dumps([k,find(k)]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    elif ARG[0]=='find':
        from concurrent.futures import ThreadPoolExecutor
        noegle(); F=json.load(open(fil)) if os.path.exists(fil) else {}; L=ARG[1:] or [k for k in sorted(DET) if k in H and k not in F and all('z' in d for d in H[k]['dele'])]; L.sort(key=lambda k:(H[k]['dele'][0]['p'][0]//2000,H[k]['dele'][0]['p'][1]//2000)); n=min(8,max(1,(os.cpu_count() or 4)-2)); B=[L[i:i+15] for i in range(0,len(L),15)]
        def koer(b): return [json.loads(l) for l in subprocess.run([sys.executable,__file__,BY,OMR,'_find',*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout.splitlines()]
        with ThreadPoolExecutor(n) as ex:
            for i,r in enumerate(ex.map(koer,B)):
                for x in r:
                    if x[1] is None: print('fejl',*x)
                    else: F[x[0]]=x[1]
                json.dump(F,open(fil,'w')); i%20==19 and print(len(F),'huse',flush=True)
        R=[w for l in F.values() for w in l]; print(f'{len(R)} vægge på {len(F)} huse, {sum(sikker(w[4:]) for w in R)} er skæve')
    elif ARG[0]=='skriv':   # kun de huse, der rettes, skrives om. Hvert hus står på sin egen linje
        F=json.load(open(fil)); n=m=0
        for p in sorted(glob.glob(f'{HER}/detaljer/{OMR}/*.json')):
            L=open(p,encoding='utf8').read().split('\n'); nyt=False
            for i,l in enumerate(L):
                if not l.startswith('"') or '":' not in l: continue
                k=l[1:l.index('":')]; W=[w for w in F.get(k,[]) if sikker(w[4:])]
                if not W: continue
                h=json.loads(l[l.index('":')+2:].rstrip(',')); n0=n
                for d,e,s0,Le,dx,dy,*_ in W:
                    x=h['dele'][str(d)]; P_=np.array(H[k]['dele'][d]['p']).reshape(-1,2)/10; lg=float(np.hypot(*(P_[(e+1)%len(P_)]-P_[e])))
                    if any(q[0]==e for q in x.get('foran',[])): continue   # altaner, baldakiner og svalegange er læst sammen med dørene: dem flyttes der ikke på
                    for q in x['aabninger']:
                        if q[0]!=e or not s0-.2<q[1]+q[3]/2<s0+Le+.2: continue
                        q[1]=round(min(max(0.,q[1]+dx),max(0.,lg-q[3])),2); m+=1
                        if q[2]>=.1: q[2]=round(max(.1,q[2]+dy),2)
                    n+=1
                if n>n0: L[i]=f'"{k}":'+json.dumps(h,ensure_ascii=False,separators=(',',':'))+(',' if l.endswith(',') else ''); nyt=True
            if nyt: open(p,'w',encoding='utf8').write('\n'.join(L))
        os.replace(fil,fil.replace('.json','_skrevet.json')); print(n,'vægge flyttet,',m,'vinduer og døre')   # så de ikke bliver flyttet to gange
