# Læser selv vinduer og døre på husenes vægge ud fra skråfotos. Kør: python laes.py <by> <område> <husnumre> --noegle <fil>     Måling mod huse, der er læst i forvejen: python laes.py <by> <område> maal <antal> <frø> --noegle <fil>
# Forslagene lægges i data/raa/<by>/laes_<område>.json med billeder i data/raa/<by>/laes/. Se data/OPSKRIFT.md.
# Sådan virker det: hvert foto af væggen rettes op. Væggens egen farve findes, også hvor den skifter mellem sol og skygge. For hvert punkt på 10 x 10 cm bedømmes det, om det ligger i en åbning: farven mod væggen og mod naboerne, højden, og hvor ens fotoene er. Så ses der en gang til, nu med det, der blev fundet omkring punktet. Et træ eller en bil foran flytter sig fra foto til foto og falder fra.
# Punkterne samles til firkanter, og hver firkant får en dom. Begge dele er lært af huse, der er læst i forvejen (laes_laer.py).
import sys,subprocess,time,warnings,random,glob; warnings.simplefilter('ignore')
import ark as A
from ark import *
from scipy.ndimage import uniform_filter as uf,binary_closing,median_filter,gaussian_filter,label,find_objects,binary_fill_holes,binary_opening,zoom
ST=.05   # meter pr. punkt
def vaegfarve(I):   # væggens farve i hvert punkt (log): et stort medianfilter, hvor åbningerne tages ud anden gang
    g=I[::4,::4]; w=(max(3,int(1.6/ST/4)|1),max(3,int(5/ST/4)|1)); m=np.stack([median_filter(g[...,c],w,mode='nearest') for c in range(3)],-1)
    for _ in range(2):
        x=np.where((np.abs(g-m).mean(-1)>.16)[...,None],m,g); m=np.stack([median_filter(x[...,c],w,mode='nearest') for c in range(3)],-1)
    return np.stack([zoom(m[...,c],(I.shape[0]/m.shape[0],I.shape[1]/m.shape[1]),order=1,mode='nearest',grid_mode=True)[:I.shape[0],:I.shape[1]] for c in range(3)],-1)
def billeder(v,n=6):   # væggen rettet op på de bedste fotos, og hvilke fotos det er
    kd=[f for _,f in A.kandidater(v,9) if A.aabent(v,f)>=.75][:n]
    return (np.stack([ret_op(v,f,st=ST,ned=0,op=0,kant=0) for f in kd]),kd) if kd else (None,kd)
def afvig(I):   # hvor meget hvert punkt afviger fra væggen på hvert foto
    d=[]; gr=[]
    for i in I.astype(float): a=np.log(i+12); d.append(a-vaegfarve(a)); gr.append((i[...,1]>i[...,0]*1.04)&(i[...,1]>i[...,2]*1.06))
    d=np.stack(d); l=d.mean(-1); E=np.median(np.abs(l)+1.6*np.abs(d-l[...,None]).mean(-1),0); return dict(E=gaussian_filter(E,.6),l=np.stack([gaussian_filter(x,.6) for x in l]),L=np.median(l,0),C=np.median(d,0),G=np.mean(gr,0))
def tagkant(v,w):   # tagets højde over hvert punkt langs væggen, så en gavl ikke bliver til en firkant
    D=H[v['k']]['dele'][v['del_']]; x=np.linspace(0,1,min(w,40)); return np.interp(np.linspace(0,1,w),x,[A.taghoejde(D,*(v['a']+(v['b']-v['a'])*q)) for q in x])
def halv(a):   # fra 5 til 10 cm
    h,w=a.shape[-3]//2*2,a.shape[-2]//2*2; a=a[...,a.shape[-3]-h:,:w,:]; return (a[...,::2,::2,:]+a[...,1::2,::2,:]+a[...,::2,1::2,:]+a[...,1::2,1::2,:])/4
def flyt(a,dy,dx):   # naboens tal
    h,w=a.shape; y=np.clip(np.arange(h)+dy,0,h-1); x=np.clip(np.arange(w)+dx,0,w-1); return a[y][:,x]
def punkttal(I,v,tag):   # 72 tal for hvert punkt på 10 cm
    i=halv(I.astype(np.float32)); a=np.log(i+12); n,h,w,_=a.shape; zt=tag[::2][:w]; zt=np.pad(zt,(0,w-len(zt)),mode='edge'); z=(h-np.arange(h)-.5)*.1; u=(zt-v['z0'])[None]-z[:,None]; mur=u>0
    d=[]
    for q in a:   # væggens farve: tag og himmel over murkanten tæller ikke med
        m0=np.array([np.median(q[...,c][mur]) if mur.any() else 0 for c in range(3)]); g=np.where(mur[...,None],q,m0)[::2,::2]; r=(9,25); m=np.stack([median_filter(g[...,c],r,mode='nearest') for c in range(3)],-1)
        for _ in range(2): x=np.where((np.abs(g-m).mean(-1)>.16)[...,None],m,g); m=np.stack([median_filter(x[...,c],r,mode='nearest') for c in range(3)],-1)
        m=np.repeat(np.repeat(m,2,0),2,1)[:h,:w]; d.append(q-m)
    d=np.stack(d); l=d.mean(-1); L=np.median(l,0); E=np.median(np.abs(l)+1.6*np.abs(d-l[...,None]).mean(-1),0); C=np.median(d,0); R,B=C[...,0]-L,C[...,2]-L; S=np.abs(l-L).mean(0); G=np.median(i[...,1]-(i[...,0]+i[...,2])/2,0)/40; gx=np.median(np.abs(np.gradient(a.mean(-1),axis=2)),0); gy=np.median(np.abs(np.gradient(a.mean(-1),axis=1)),0); M=np.median(a.mean(-1),0); M=M-np.median(M[mur]) if mur.any() else M
    f=[L,E,R,B,S,G,gx,gy,M,np.median(l.min(0)[None],0),l.max(0)]
    for q in(L,E,S,G,M): f+=[uf(q,3,mode='nearest'),uf(q,7,mode='nearest'),uf(q,15,mode='nearest')]
    for q in(gx,gy): f+=[uf(q,(7,3),mode='nearest'),uf(q,(3,7),mode='nearest')]
    L3,E3,M3=uf(L,3,mode='nearest'),uf(E,3,mode='nearest'),uf(M,3,mode='nearest')
    for dy,dx in((0,-5),(0,5),(0,-10),(0,10),(0,-18),(0,18),(-5,0),(5,0),(-10,0),(10,0),(18,0)): f+=[flyt(L3,dy,dx),flyt(E3,dy,dx)]
    for dy,dx in((0,-3),(0,3),(-3,0),(3,0)): f+=[flyt(M3,dy,dx)-M3,flyt(gx if dx else gy,dy,dx)]
    Em=np.where(mur,E,np.nan)
    with np.errstate(all='ignore'): ra=np.nan_to_num(np.nanmedian(Em,1)); so=np.nan_to_num(np.nanmedian(Em,0))
    o=np.ones((h,w),np.float32); x=(np.arange(w)+.5)*.1
    f+=[o*ra[:,None],o*so[None],o*z[:,None],u,o*x,o*(w*.1-x),o*w*.1,o*(zt-v['z0']),o*n,o*(zt.max()-zt),o*float(np.nanmedian(Em) if mur.any() else 0),o*float(np.median(a.mean(-1)))]
    return np.stack(f,-1).astype(np.float32)
def gennemsyn(x,T):   # hvor sandsynligt det er, at hvert punkt på 10 cm ligger i en åbning
    s=x.shape; return doem(x.reshape(-1,s[-1]),T).reshape(s[:2]).astype(np.float32)
def naboer(p):   # hvad siger første gennemsyn omkring punktet
    h,w=p.shape; f=[p]+[uf(p,n,mode='nearest') for n in(3,7,15)]; a=f[1]
    for d in(3,6,10,16,26): f+=[flyt(a,0,-d),flyt(a,0,d)]
    for d in(3,6,10,16,26): f+=[flyt(a,-d,0),flyt(a,d,0)]
    o=np.ones((h,w),np.float32); f+=[uf(p,(3,9),mode='nearest'),uf(p,(9,3),mode='nearest'),o*p.mean(1)[:,None],o*p.max(1)[:,None],o*p.mean(0)[None],o*np.sort(p,1)[:,-max(1,w//5)][:,None],o*p.mean(),p-f[3]]
    return np.stack(f,-1).astype(np.float32)
def punktkort(x,h,w):   # to gennemsyn: først hvert punkt for sig, så sammen med det, første gennemsyn sagde om naboerne. Givet i 5 cm
    p=gennemsyn(x,MODEL['punkt']); p=gennemsyn(np.concatenate([x,naboer(p)],-1),MODEL['punkt2']); p=np.repeat(np.repeat(p,2,0),2,1); return gaussian_filter(np.pad(p,((h-p.shape[0],0),(0,w-p.shape[1])),mode='edge').astype(np.float32),1.)
TR=(.045,.07,.1,.15,.22,.32,.5)   # så meget skal et punkt afvige: hver grænse giver sine forslag
def forslag1(R):   # firkanter, der kan være en åbning [x0,x1,y0,y1] i punkter
    E,L=R['E'],R['L']; h,w=E.shape; ud=[]
    def tag(M,luk=0):
        if luk: M=binary_closing(np.pad(M,luk),np.ones((luk,luk)))[luk:-luk,luk:-luk]   # sprosser deler ruden i små stykker: luk hullerne
        M=binary_opening(binary_fill_holes(np.pad(M,1))[1:-1,1:-1],np.ones((4,4))); lb,_=label(M)
        for i,s in enumerate(find_objects(lb)):
            m=lb[s]==i+1; c0,c1=m.sum(0),m.sum(1)
            for k in(.25,.6):
                c=np.flatnonzero(c0>=k*c0.max()); r=np.flatnonzero(c1>=k*c1.max()); q=(s[1].start+c[0],s[1].start+c[-1]+1,s[0].start+r[0],s[0].start+r[-1]+1); b_,h_=(q[1]-q[0])*ST,(q[3]-q[2])*ST
                if .3<=b_<=9 and .3<=h_<=3.2: ud.append(q)
    for t in TR: tag(E>t); t>.08 and(tag(L<-t),tag(L>t)); .06<t<.3 and tag(E>t,7)
    X=sorted(set(ud)); ny=[]
    for q in X:
        b_,h_=(q[1]-q[0])*ST,(q[3]-q[2])*ST; to,bu=(h-q[2])*ST,(h-q[3])*ST
        if .65<=b_<=5 and 1.75<to<2.6 and .15<bu<1.6: ny.append((q[0],q[1],q[2],h))   # en dør, hvor kun ruden skiller sig ud: prøv den helt ned til jorden
        for o in X:   # to stykker ved siden af hinanden i samme højde er måske ét vindue
            if 0<=o[0]-q[1]<=.35/ST and abs(o[2]-q[2])<5 and abs(o[3]-q[3])<5 and (o[1]-q[0])*ST<6: ny.append((q[0],o[1],min(q[2],o[2]),max(q[3],o[3])))
    X=np.array(sorted(set(X)|set(ny))); beh=[]
    for q in X:   # næsten ens forslag er ét
        if not beh or max(ov(q,np.array(beh)))<.85: beh.append(q)
    return np.array(beh) if beh else np.zeros((0,4),int)
def ov(q,B):   # overlap mellem én firkant og mange
    i=np.clip(np.minimum(q[1],B[:,1])-np.maximum(q[0],B[:,0]),0,None)*np.clip(np.minimum(q[3],B[:,3])-np.maximum(q[2],B[:,2]),0,None); return i/((q[1]-q[0])*(q[3]-q[2])+(B[:,1]-B[:,0])*(B[:,3]-B[:,2])-i)
def tal1(R,B,v):   # det, der skal til for at bedømme hvert forslag
    E,L,C,G,l=R['E'],R['L'],R['C'],R['G'],R['l']; h,w=E.shape; I=lambda a:np.pad(a.astype(float).cumsum(0).cumsum(1),((1,0),(1,0))); iE,iL,iG,iE2,iA=I(E),I(L),I(G),I(E**2),I(np.ones_like(E)); iC=[I(C[...,c]-L) for c in(0,2)]
    par_=[(I(l[a]*l[b]),) for a in range(len(l)) for b in range(a)][:6]; i2=[I(x**2) for x in l]; i1=[I(x) for x in l]; pr=[(a,b) for a in range(len(l)) for b in range(a)][:6]
    def s(i,x0,x1,y0,y1): x0,x1,y0,y1=[int(q) for q in(max(0,x0),min(w,x1),max(0,y0),min(h,y1))]; return (i[y1,x1]-i[y0,x1]-i[y1,x0]+i[y0,x0]) if x1>x0 and y1>y0 else 0.
    def m(i,*q): n=s(iA,*q); return s(i,*q)/n if n else 0.
    stoej=float(np.percentile(E,30)); andel=float((E>.15).mean()); ud=[]; bu,to=h-B[:,3],h-B[:,2]
    for n,(x0,x1,y0,y1) in enumerate(B):
        q=(x0,x1,y0,y1); k=3; r=5; bx,by=x1-x0,y1-y0; e=m(iE,*q); al=(x0-r,x1+r,y0-r,y1+r); na=s(iA,*al)-s(iA,*q); ring=(s(iE,*al)-s(iE,*q))/max(1,na)
        kv=[m(iE,x0,x0+k,y0,y1)-m(iE,x0-k-1,x0-1,y0,y1),m(iE,x1-k,x1,y0,y1)-m(iE,x1+1,x1+k+1,y0,y1),m(iE,x0,x1,y0,y0+k)-m(iE,x0,x1,y0-k-1,y0-1),m(iE,x0,x1,y1-k,y1)-m(iE,x0,x1,y1+1,y1+k+1)]
        ko=[]
        for (a,b),(p,) in zip(pr,par_):
            ma,mb=m(i1[a],*al),m(i1[b],*al); ko.append((m(p,*al)-ma*mb)/np.sqrt(max(1e-4,m(i2[a],*al)-ma**2)*max(1e-4,m(i2[b],*al)-mb**2)))
        mid=m(iE,x0+bx//4,x1-bx//4,y0+by//4,y1-by//4); sp=np.sqrt(max(0,m(iE2,*q)-e*e))
        ud.append([bx*ST,by*ST,bx/by,(h-y1)*ST,y0*ST,min(x0,w-x1)*ST,w*ST,h*ST,e,ring,e-ring,e/(stoej+.02),*sorted(kv),kv[2],kv[3],sp/(e+.02),mid,m(iL,*q),m(iG,*q),m(iG,*al),m(iC[0],*q),m(iC[1],*q),np.mean(ko) if ko else -.5,min(ko) if ko else -.5,len(l),stoej,andel,float(((np.abs(bu-bu[n])<3)&(np.abs(to-to[n])<3)).sum()),m(iE,x0,x1,y1+2,y1+14),m(iE,x0,x1,y0-14,y0-2)])
    return np.array(ud,np.float32).reshape(len(B),33)
PTR=(.08,.12,.18,.25,.33,.42,.52,.63,.75)
def forslag(R,Pm):   # firkanter af punktkortet og af det, der afviger fra væggen
    h,w=Pm.shape; ud=[]
    for t in PTR:
        for er in(0,5):
            M=Pm>t
            if er: M=binary_opening(M,np.ones((er+4,er+4)))
            lb,_=label(binary_fill_holes(M))
            for i,s in enumerate(find_objects(lb)):
                m=lb[s]==i+1; c0,c1=m.sum(0),m.sum(1)
                for k in(.3,.6):
                    c=np.flatnonzero(c0>=k*c0.max()); r=np.flatnonzero(c1>=k*c1.max()); q=(s[1].start+c[0],s[1].start+c[-1]+1,s[0].start+r[0],s[0].start+r[-1]+1); b_,h_=(q[1]-q[0])*ST,(q[3]-q[2])*ST
                    if .3<=b_<=9 and .3<=h_<=3.4:
                        ud.append(q)
                        if (h-q[3])*ST<.7 and h_>1.2: ud.append((q[0],q[1],q[2],h))
    B0=[tuple(map(int,q)) for q in forslag1(R)]; X=list(dict.fromkeys(ud+B0)); beh=[]
    for q in X:
        if not beh or max(ov(q,np.array(beh)))<.87: beh.append(q)
    return np.array(beh) if beh else np.zeros((0,4),int)
def tal(R,B,v,Pm,tag):   # hertil kommer, hvordan punktkortet ser ud i, omkring og ved kanterne af firkanten
    z0=v['z0']
    h,w=Pm.shape; I=lambda a:np.pad(a.astype(float).cumsum(0).cumsum(1),((1,0),(1,0))); iP,iA=I(Pm),I(np.ones_like(Pm)); ud=[]
    def m(x0,x1,y0,y1): x0,x1,y0,y1=max(0,x0),min(w,x1),max(0,y0),min(h,y1); return (iP[y1,x1]-iP[y0,x1]-iP[y1,x0]+iP[y0,x0])/((x1-x0)*(y1-y0)) if x1>x0 and y1>y0 else 0.
    for x0,x1,y0,y1 in B:
        x0,x1,y0,y1=map(int,(x0,x1,y0,y1)); e=m(x0,x1,y0,y1); k=5; s=[m(x0-k,x0,y0,y1),m(x1,x1+k,y0,y1),m(x0,x1,y0-k,y0),m(x0,x1,y1,y1+k)]; i=[m(x0,x0+k,y0,y1),m(x1-k,x1,y0,y1),m(x0,x1,y0,y0+k),m(x0,x1,y1-k,y1)]; t=tag[max(0,x0):max(x1,x0+1)]; top=z0+(h-y0)*ST
        a=Pm[max(0,y0):y1,max(0,x0):x1]; kol=a.mean(0) if a.size else np.zeros(1); j=[max(2,(x1-x0)//6),max(2,(y1-y0)//6)]
        ud.append([e,*s,*i,*[p-q for p,q in zip(i,s)],min(p-q for p,q in zip(i,s)),e-np.mean(s),float(kol.min()),float((a>.3).mean()) if a.size else 0,float((a>.15).mean()) if a.size else 0,m(x0-20,x1+20,y0-20,y1+20),float(t.min()-top) if len(t) else 0,float(t.max()-t.min()) if len(t) else 0,float(t.mean()-z0) if len(t) else 0,(iP[h,w])/(h*w),m(0,w,y0,y1),e*(x1-x0)*(y1-y0)/max(1.,iP[h,w])])
    return np.c_[tal1(R,B,v),np.array(ud,np.float32).reshape(len(B),25)]
def doem(X,T):   # træerne (laes_model.json) lægger hver lidt til: hvor godt passer firkanten
    if 'a' not in T: T['a']=[tuple(np.array(q) for q in t) for t in T['traer']]
    y=np.full(len(X),T['start']); r=np.arange(len(X))
    for f,t,w in T['a']:   # hvert træ er fuldt med dybde D: f og t i niveauer, w i bladene
        i=np.zeros(len(X),int)
        for d in range(T['dybde']): j=2**d-1+i; i=2*i+(X[r,f[j]]>t[j])
        y+=w[i]
    return y
MF=f'{HER}/laes_model.json'; MODEL=json.load(open(MF)) if os.path.exists(MF) else None; KRAV=.26
def vaelg(B,p,krav=KRAV):   # de bedste, uden at de ligger oven i hinanden
    ud=[]
    for i in np.argsort(-p):
        if p[i]<krav: break
        if not ud: ud.append(i); continue
        b=B[ud]; x=np.clip(np.minimum(B[i][1],b[:,1])-np.maximum(B[i][0],b[:,0]),0,None)*np.clip(np.minimum(B[i][3],b[:,3])-np.maximum(B[i][2],b[:,2]),0,None); a=(B[i][1]-B[i][0])*(B[i][3]-B[i][2]); ab=(b[:,1]-b[:,0])*(b[:,3]-b[:,2])
        if (x/np.minimum(a,ab)).max()<.25: ud.append(i)
    return ud
def kryds(B,sik,E):   # etagehuse har vinduer i rækker og søjler: hvor en række og en søjle mødes, og der mangler et vindue, ses der efter med et lavere krav
    S=B[sik]; ud=[]
    def snit(x0,x1,y0,y1): a=E[max(0,y0):y1,max(0,x0):x1]; return float(a.mean()) if a.size else 0.
    def kon(q):
        x0,x1,y0,y1=[int(round(c)) for c in q]; i=snit(x0,x1,y0,y1); k=4; a=E[max(0,y0-k):y1+k,max(0,x0-k):x1+k]; n=a.size-(x1-x0)*(y1-y0); return i-(a.sum()-i*(x1-x0)*(y1-y0))/max(1,n)
    K_=[kon(q) for q in S]
    for a in S:
        ra=[i for i,o in enumerate(S) if abs(o[2]-a[2])<4 and abs(o[3]-a[3])<5]
        if len(ra)<3: continue
        kr=max(.018,.3*float(np.median([K_[i] for i in ra])))
        for b in S:   # samme bredde i en anden etage
            if abs(b[2]-a[2])<20 or abs((b[3]-b[2])-(a[3]-a[2]))>7: continue
            q=np.array([b[0],b[1],np.median([S[i][2] for i in ra]),np.median([S[i][3] for i in ra])])
            x=np.clip(np.minimum(q[1],S[:,1])-np.maximum(q[0],S[:,0]),0,None)*np.clip(np.minimum(q[3],S[:,3])-np.maximum(q[2],S[:,2]),0,None)
            if x.max()>0 or any(ov(q,np.array([u]))[0]>.1 for u in ud): continue
            if kon(q)>kr: ud.append(q)
    return ud
def raekker(B,p,h,krav=KRAV,lav=.09,E=None):   # vinduer står i rækker: ens vinduer får samme størrelse, og et svagt forslag tæller med, når det ligner to sikre i samme række. Giver [x0,x1,y0,y1,p]
    if not len(B): return []
    sik=vaelg(B,p,krav); B=B.astype(float); q=p.copy(); t,w,hj=B[:,2],B[:,1]-B[:,0],B[:,3]-B[:,2]
    for i in range(len(B)):
        n=sum(1 for j in sik if j!=i and abs(t[j]-t[i])<4 and abs(hj[j]-hj[i])<5 and abs(w[j]-w[i])<5 and ov(B[i],B[[j]])[0]<.1)
        if n>=1 and not(h-B[i,3]<1.3/ST and hj[i]<1.05/ST): q[i]+=.05*min(3,n)
    q[(h-B[:,3]<1.3/ST)&(hj<1.05/ST)&(w>1.2/ST)|(h-B[:,3]<.4/ST)&(hj<1.5/ST)]-=.12   # lavt ved jorden: oftest en busk eller en bænk
    ud=[i for i in vaelg(B,q,krav) if p[i]>lav]; F=[[*B[i],float(p[i])] for i in ud]
    if E is not None and len(ud)>=6: F+=[[*q,.2] for q in kryds(B,ud,E)]
    for a,b,m in((2,3,5),(0,1,0)):   # ret toppen og højden ind efter de andre i rækken, og bredden efter dem af samme slags
        G=[list(f) for f in F]
        for f,g in zip(F,G):
            l=[o for o in F if abs(o[2]-f[2])<5 and abs((o[3]-o[2])-(f[3]-f[2]))<6 and abs((o[1]-o[0])-(f[1]-f[0]))<6]
            if len(l)<2: continue
            if m: g[2],g[3]=float(np.median([o[2] for o in l])),float(np.median([o[3] for o in l]))
            else: c,w_=(f[0]+f[1])/2,float(np.median([o[1]-o[0] for o in l])); g[0],g[1]=c-w_/2,c+w_/2
        F=G
    return F
def slags(b,w,h):
    if b<.1 and h>1.5: return 'glasdoer' if w>1.25 else 'doer'
    if b>1.5 and h>1.75 and w<1.6: return 'glasdoer'   # altandør
    return 'vindue'
def felt_(v,q,h): x0,x1,y0,y1=q; return [v['kant'],round(float(v['s0']+x0*ST),2),round(float((h-y1)*ST),2),round(float((x1-x0)*ST),2),round(float((y1-y0)*ST),2)]
def alt(v):   # fotos, forslag og tal for én væg
    I,kd=billeder(v)
    if I is None: return None
    h,w=I.shape[1:3]; t=tagkant(v,w); Pm=punktkort(punkttal(I,v,t),h,w); R=afvig(I); B=forslag(R,Pm); return R,B,tal(R,B,v,Pm,t) if len(B) else np.zeros((0,58),np.float32),Pm,kd
def vaegge(k):
    for v in A.vaegge(k,2.5): v['k']=k; yield v
def vaeg(v):
    r=alt(v)
    if r is None: return None
    R,B,X,Pm,kd=r; h=Pm.shape[0]; ud=[]
    if len(B):
        p=doem(X,MODEL['dom'])
        for *b,pi in raekker(B,p,h,E=R['E']):
            q=felt_(v,b,h)
            if q[2]<.45 and q[4]>1.4 or q[2]<.85 and q[4]>1.3 and .65<q[3]<1.4:   # en dør går til jorden, også når dens fod er skjult
                q[4]=round(q[4]+q[2],2); q[2]=0.
            ud.append([*q,slags(*q[2:]),round(pi,2)])
    return ud,Pm,kd
DET={}
for o in glob.glob(f'{HER}/detaljer/{OMR}/*.json'): DET.update(json.load(open(o)))
def iou(a,b):
    x=min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1]); y=min(a[2]+a[4],b[2]+b[4])-max(a[2],b[2]); i=max(0,x)*max(0,y); return i/(a[3]*a[4]+b[3]*b[4]-i)
def par(F,G,mi=.25):   # hvilke fund svarer til facit
    q=sorted(((iou(a,b),i,j) for i,a in enumerate(F) for j,b in enumerate(G)),reverse=True); A_,B_=set(),set(); ud=[]
    for s,i,j in q:
        if s>=mi and i not in A_ and j not in B_: A_.add(i); B_.add(j); ud.append((i,j,s))
    return ud
def hus(k,mappe=None):
    ud={}; rk=[]
    for v in vaegge(k):
        r=vaeg(v)
        if r is None: continue
        ud.setdefault(str(v['del_']),[]).append([v['kant'],v['s0'],v['L'],r[0]])
        if mappe: rk.append((v,r))
    if mappe and rk:
        p=30; B=1900; x=y=rh=0; W=Image.new('RGB',(B,9000),'#222'); g=ImageDraw.Draw(W)
        for v,(Q,E,kd) in rk:
            a=Image.fromarray(lys(ret_op(v,kd[0],st=1/p,ned=0,op=0,kant=0))); d=ImageDraw.Draw(a); e=Image.fromarray((E*255).clip(0,255).astype(np.uint8)).resize(a.size).convert('RGB')
            for q in Q: d.rectangle([(q[1]-v['s0'])*p,a.height-(q[2]+q[4])*p,(q[1]-v['s0']+q[3])*p,a.height-q[2]*p],outline={'vindue':'#00ffff','doer':'#ff40ff','glasdoer':'#ffff00'}[q[5]],width=2)
            b=max(a.width,150)
            if x and x+b>B: x=0; y+=rh; rh=0
            if y+2*a.height+30>9000: break
            g.text((x,y),f"{v['del_']}_{v['kant']} {len(kd)} fotos",fill='yellow',font=FT); W.paste(a,(x,y+18)); W.paste(e,(x,y+22+a.height)); x+=b+10; rh=max(rh,2*a.height+34)
        W.crop((0,0,B,y+rh)).save(f'{mappe}/{k}.jpg',quality=86)
    return ud
def facit(k):   # vægge fra et læst hus og deres åbninger
    for v in vaegge(k):
        x=DET[k]['dele'].get(str(v['del_']))
        if not x or x.get('udgaar') or x.get('stolper'): continue
        G=[q for q in x.get('aabninger',[]) if q[0]==v['kant'] and v['s0']-.2<q[1]+q[3]/2<v['s0']+v['L']+.2]
        if not any(q[5]=='aaben' for q in G): yield v,G
def maske(G,s0,h,w,dx=0.,dy=0.):   # 1 i de punkter på 10 cm, der ligger i en åbning
    y=np.zeros((h,w),np.float32)
    for q in G: a=[max(0,round(c)) for c in(h-(q[2]+q[4]+dy)*10,h-(q[2]+dy)*10,(q[1]-s0+dx)*10,(q[1]+q[3]-s0+dx)*10)]; y[a[0]:a[1],a[2]:a[3]]=1
    return y
def retfacit(G,s0,p):   # flyt væggens åbninger samlet, så de passer med det, fotoet viser
    if not G: return 0.,0.
    h,w=p.shape
    def v(dx,dy):
        y=maske(G,s0,h,w,dx,dy); n=y.sum(); r=uf(y,7,mode='constant')>0; r=r&(y==0); return (p[y>0].mean() if n else 0)-(p[r].mean() if r.any() else 0)
    n0=v(0,0); bed=(n0+.02,0.,0.)
    for dx in np.arange(-.5,.51,.1):
        for dy in np.arange(-.6,.61,.1):
            q=v(dx,dy)-.03*(abs(dx)+abs(dy))
            if q>bed[0]: bed=(q,float(dx),float(dy))
    return bed[1],bed[2]
def punktdata(k,rg,to):   # en stikprøve af punkter med tal, og om de ligger i en åbning. to: lærestof til andet gennemsyn
    X,Y=[],[]
    for v,G in facit(k):
        I,_=billeder(v)
        if I is None: continue
        x=punkttal(I,v,tagkant(v,I.shape[2])); h,w=x.shape[:2]; d=(0.,0.)
        if to: p=gennemsyn(x,MODEL['punkt']); d=retfacit(G,v['s0'],uf(p,3)); x=np.concatenate([x,naboer(p)],-1)
        y=maske(G,v['s0'],h,w,*d); m=rg.random(y.shape)<np.where(y>0,.16,.08); X.append(x[m].astype(np.float16)); Y.append(y[m])
    return X,Y
def data(k,ret):   # alle forslag på husets vægge med tal og facit, til dommen
    ud=[]
    for v,G in facit(k):
        r=alt(v)
        if r is None: continue
        R,B,X,Pm,_=r; h,w=Pm.shape; dx,dy=retfacit(G,v['s0'],uf(Pm[h%2::2,:w//2*2:2],3)) if ret else (0.,0.); F=[felt_(v,b,h) for b in B]; Y=np.array([[iou(f,[0,g[1]+dx,g[2]+dy,g[3],g[4]]) for g in G] for f in F],np.float32).reshape(len(F),len(G)); ud.append((k,v['del_'],v['kant'],v['s0'],h,B,X,Y,np.array([[*q[1:5],q[5]!='vindue'] for q in G],np.float32).reshape(-1,5)))
    return ud
def maal(k):   # fund, facit og rigtige på vægge, der kan ses
    r=hus(k); t=[0,0,0]; sl=0; fe=[]
    for d,l in r.items():
        x=DET[k]['dele'].get(d)
        if not x or x.get('udgaar') or x.get('stolper'): continue
        for i,s0,L,F in l:
            G=[q for q in x.get('aabninger',[]) if q[0]==i and s0-.2<q[1]+q[3]/2<s0+L+.2]
            if any(q[5]=='aaben' for q in G): continue
            p=par(F,G); t[0]+=len(F); t[1]+=len(G); t[2]+=len(p); sl+=sum((F[a][5]=='vindue')==(G[b][5]=='vindue') for a,b,_ in p); fe+=[s for *_,s in p]
    return t,sl,fe
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    ud=f'{RAA}laes'; os.makedirs(ud,exist_ok=True)
    def kør(m,L):
        n=min(8,max(1,(os.cpu_count() or 4)-2))
        with ThreadPoolExecutor(n) as ex: return [json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,m,*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,[L[i::n] for i in range(n) if L[i::n]]) for l in r.splitlines()]
    if ARG[0]=='_data':
        import pickle; R=[]
        for k in ARG[2:]:
            try: R+=data(k,not os.path.basename(ARG[1]).startswith('proeve'))
            except Exception as e: print(json.dumps([k,repr(e)[:200]]),flush=True)
        pickle.dump(R,open(ARG[1],'wb'))
    elif ARG[0] in('_punkter','_punkter2'):
        X,Y=[],[]; rg=np.random.default_rng(1)
        for k in ARG[2:]:
            try: x,y=punktdata(k,rg,ARG[0]=='_punkter2'); X+=x; Y+=y
            except Exception as e: print(json.dumps([k,repr(e)[:200]]),flush=True)
        np.savez(ARG[1],X=np.concatenate(X),Y=np.concatenate(Y))
    elif ARG[0] in('_hus','_maal'):
        for k in ARG[1:]:
            try: print(json.dumps([k,hus(k,ud) if ARG[0]=='_hus' else maal(k)]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    elif ARG[0]=='maal':   # huse med mindst 8 åbninger, trukket tilfældigt
        T=time.time(); noegle(); random.seed(int(ARG[2])); L=sorted(k for k,h in DET.items() if k in H and all('z' in d for d in H[k]['dele']) and sum(len(x.get('aabninger',[])) for x in h['dele'].values())>=8); L=random.sample(L,int(ARG[1])); R=kør('_maal',L); R=[r for r in R if r[1] or print('fejl',r)]
        t=np.sum([r[1][0] for r in R],0); s=sum(r[1][1] for r in R); f=[q for r in R for q in r[1][2]]; print(f'{len(R)} huse: fandt {t[2]/t[1]:.0%} af {t[1]}, {t[2]/t[0]:.0%} af {t[0]} fund er rigtige, F {2*t[2]/(t[0]+t[1]):.3f}, rigtig slags {s/t[2]:.0%}, overlap {np.mean(f):.2f}, {time.time()-T:.0f} s')
        json.dump({r[0]:r[1][0] for r in R},open(f'{ud}/maal.json','w'))
    elif ARG[0]=='kladde':   # fundene skrevet som en læsning, der skal ses efter: laes.py <by> <område> kladde <fil> <huse>. Murens farve, materialet og taget kan scriptet ikke se. De står som ?, og tjek.py klager, til de er skrevet
        F=json.load(open(f'{RAA}laes_{OMR}.json')); ud={}
        for k in ARG[2:]:
            ud[k]={'ramme':'hvid','dele':{}}
            for j in range(len(H[k]['dele'])):
                A=[]
                for i,_,_,Q in F.get(k,{}).get(str(j),[]):
                    for _,x,b,w,h,t,p in Q:
                        if b<.8 and w>1.9 and t=='glasdoer' or t=='vindue' and b<1.15 and h<1.2 and w>1.15: continue   # havemøbler, bede og hække ved jorden
                        if t=='vindue' and b<1.3 and h>1.5 and w<1.2: h+=b; b=0; t='glasdoer'   # en havedør, hvis fod er skjult
                        A.append([i,round(x,1),round(b,1),round(w,1),round(h,1),t,max(1,round(w/.95)),1])
                ud[k]['dele'][str(j)]={'mur':'?','slags':'?','tag':'?','aabninger':A}
        json.dump(ud,open(ARG[1],'w',encoding='utf8'),ensure_ascii=False,indent=1); print(len(ud),'huse i',ARG[1])
    else:
        noegle(); p=f'{RAA}laes_{OMR}.json'; F=json.load(open(p)) if os.path.exists(p) else {}; R=kør('_hus',ARG); [print('fejl',*r) for r in R if r[1] is None]; F.update({r[0]:r[1] for r in R if r[1]}); json.dump(F,open(p,'w')); [print(r[0],sum(len(w[3]) for l in r[1].values() for w in l),'åbninger') for r in R if r[1]]
