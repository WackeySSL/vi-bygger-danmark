# Ser efter på skråfotos dér, hvor de lodrette fotos er i tvivl: fortov eller græs under et træ, og maling eller en bil, en solplet eller en skygge.
# Kør: python vejskraa.py <by> <område> [fortov] [maling] --noegle <fil med nøgle>     efter vejting.py og før byg.py. Uden ord til sidst måles begge dele. Skriver data/veje/<område>_skraa.json. Se data/VEJE.md.
# Et foto fra siden, der lægges fladt ned på jorden, viser jorden på sin rigtige plads. Alt, der rager op, flytter sig fra foto til foto: trækroner, biler og tage. Kantsten, fliser og maling bliver liggende.
from foto import *
import foto as ft, collections, threading
from concurrent.futures import ThreadPoolExecutor
from shapely.geometry import Polygon,Point
from shapely.ops import unary_union
from shapely import STRtree,prepare,contains_xy,make_valid
RET=('nadir','north','east','south','west'); _L={}; _laas=threading.Lock()
class Let(ft.Foto):   # som Foto, men felterne gemmes kun i hukommelsen. Ellers fylder skråfotos flere GB på disken
    def hent(s,k):
        with _laas:
            if (s.id,k) in _L: _L[s.id,k]=_L.pop((s.id,k)); return _L[s.id,k]
        p=f'{RAA}fotolager/{s.niv}_{s.id}_{k}.npy'
        if os.path.exists(p): a=np.load(p)[...,:3]
        else: d=orto.aabn(s.url,s.k,(s.o[k],s.o[k]+s.n[k]-1)); im=Image.open(io.BytesIO(s.tab[:-2]+d[2:])); a=np.asarray(im); a=(255-a if im.mode=='CMYK' else a)[...,:3]
        with _laas:
            _L[s.id,k]=a
            while len(_L)>900: _L.pop(next(iter(_L)))
        return a
_F2={}
def aaben(f):
    with _laas: s=_F2.get(f['id'])
    if s is None:
        s=Let(f,0)
        with _laas: _F2[f['id']]=s
    return s
def vaelg(E,N,Z,lod=3,side=2):   # de fotos, der ser stedet bedst: de lodrette, der hænger tættest på, og et par stykker fra hver side
    ud=[]; h=[int(np.argmin(E)),int(np.argmax(E)),int(np.argmin(N)),int(np.argmax(N))]
    for r in RET:
        c=[]
        for f in liste():
            if f['properties']['direction']!=r: continue
            q=ser(f,E.mean(),N.mean(),Z.mean())
            if q and all(ser(f,E[i],N[i],Z[i],20) for i in h): c.append((np.hypot(*q),f['id'],f))
        ud+=[(r,f) for *_,f in sorted(c,key=lambda q:q[:2])[:lod if r=='nadir' else side]]
    return ud
def proev(P,lod=3,side=2):   # farven i hvert punkt på hvert foto: [(retning, tid, farver)]
    P=np.asarray(P,float); E,N=til(P[:,0],P[:,1]); Z=jord(P[:,0],P[:,1]); ud=[]
    for r,f in vaelg(E,N,Z,lod,side):
        try:
            s=aaben(f); U,V=s.ret(E,N,Z); u0,v0=int(U.min())-2,int(V.min())-2; a=s.klip(u0,v0,int(U.max())+4,int(V.max())+4).astype(np.float32)
            ud.append((r,f['properties']['datetime'][11:16],np.stack([map_coordinates(a[...,c],[V-v0,U-u0],order=1) for c in range(3)],-1)))
        except Exception as e: print('foto sprunget over',f['id'],type(e).__name__,file=sys.stderr)
    return ud
def ser_ud(x,vej):   # hvad hvert punkt ligner på ét foto: 1 belægning, 2 grønt, 0 ved ikke (skygge, bil, tørt græs). vej: kørebanens farve på det samme foto
    l=x.mean(-1); s=x.sum(-1)+1; g=(2*x[...,1]-x[...,0]-x[...,2])/s; varm=(x[...,0]-x[...,2])/s-(vej[0]-vej[2])/(vej.sum()+1); v=vej.mean(); return np.where((g>.03)&(l>50),2,np.where((g<.02)&(varm<.075)&(l>max(95,.62*v))&(l<v+48)&(l<232),1,0))
def dom(R,n):   # er der belægning eller græs? R: farver fra proev(). De første n punkter ligger på fortovets plads og resten på kørebanen. Svar: [b belægning, g græs eller ? ved ikke, belægningens lys minus kørebanens]
    bel=[]; gr=0; D=[]
    for r,h,x in R:
        q=x[n:]; l=q.mean(-1); vej=np.median(q[l>=np.median(l)],0); k=ser_ud(x[:n],vej); gr+=(k==2).mean()>.5
        if (k==1).mean()>.7 and np.std(x[:n][k==1].mean(-1))<13:   # en flade, der er jævn. En parasol eller et tag er det sjældent på to fotos
            bel.append((r,x[:n][k==1].mean(0)-vej)); ok=ser_ud(q,vej)==1
            if ok.mean()>.5: D.append(float(np.median(x[:n][k==1].mean(-1))-np.median(q[ok].mean(-1))))
    ens=len(bel)>1 and np.ptp([b.mean() for _,b in bel])<22
    return ['b' if len(bel)>2 or len(bel)==2 and ens else 'g' if not bel and gr>=.75*len(R) and len(R)>=6 else '?',round(float(np.median(D)),1) if len(D)>1 else None]
def strimmel(l,s,A):   # punkterne på fortovets plads (0,5-1,5 m inde) og på kørebanen ud for et sted på kørebanens kant
    c=lambda d:np.array(l.interpolate((s+d)%l.length if l.is_ring else min(max(s+d,0),l.length)).coords[0]); a,b,p=c(-2),c(2),c(0); u=(b-a)/max(np.hypot(*(b-a)),1e-6); n=np.array([-u[1],u[0]]); n=-n if A.contains(Point(p+n*.7)) else n; la=np.arange(-2.4,2.5,.4)
    return np.array([p+u*x+n*y for y in(.5,.75,1,1.25,1.5) for x in la]),np.array([p+u*x-n*y for y in(.6,.85,1.1,1.35,1.6) for x in la])
def kanter():
    import gzip; J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); A,F=[unary_union([fl(r) for r in J['vejnet'].get(k,[])]) for k in('asfalt','fortov')]; return A,F,[r for p in getattr(A,'geoms',[A]) for r in(p.exterior,*p.interiors)]
def steder(ting):   # hvor de lodrette fotos er i tvivl: [(hvilken liste, x, y, kantlinje, plads på linjen)]
    A,F,K=kanter(); T=STRtree(K); ud=[]
    for q in ting['fortov']:
        if q[2] in 'g?': k=K[T.nearest(Point(q[:2]))]; ud.append(('fortov',q[0],q[1],k,k.project(Point(q[:2]))))
    FB=F.buffer(.6); prepare(FB)
    for k in K:   # huller i fortovet, højst 150 m lange
        if k.length<30: continue
        n=int(k.length/.5); p=np.array([k.interpolate(i*k.length/n).coords[0] for i in range(n)]); har=contains_xy(FB,p[:,0],p[:,1])
        if har.all() or not har.any(): continue
        o=int(np.flatnonzero(har)[0]); h=np.roll(har,-o); e=np.flatnonzero(np.diff(np.r_[1,h.astype(int),1]))
        for i,j in zip(e[::2],e[1::2]):
            m=(j-i)*.5
            if 2<m<=150:
                for s in np.linspace(i,j,max(1,round(m/6))+2)[1:-1]: z=(int(s)+o)%n; ud.append(('huller',float(p[z][0]),float(p[z][1]),k,z*k.length/n))
    return A,ud
def belaegning(ting):
    A,S=steder(ting)
    def en(q):
        try: i,u=strimmel(q[3],q[4],A); R=proev(np.r_[i,u]); return q[0],[round(q[1],1),round(q[2],1),*dom(R,len(i))] if R else None
        except Exception as e: print('sprunget over',q[1:3],repr(e),file=sys.stderr); return q[0],None
    with ThreadPoolExecutor(10) as ex: U=list(ex.map(en,sorted(S,key=lambda q:(q[1]//60,q[2]))))
    return {k:[v for n,v in U if n==k and v] for k in('fortov','huller')}
def maling():   # står pletten fast? [x, y, hvor stor en del af de fotos, der kan se stedet, der også viser pletten, hvor mange fotos der kan se stedet, hvor mange retninger, areal]
    import glob; A,_,_=kanter(); A=A.buffer(.3); prepare(A); pl=[]
    for f in sorted(glob.glob(f'{HER}/felter/{OMR}/*.json')):
        for m in json.load(open(f)).get('maerker',[]):
            e=make_valid(Polygon(np.array(m).reshape(-1,2)))
            if e.area>.03 and A.contains(e.centroid): pl.append(e)
    G=collections.defaultdict(list)
    for e in pl: G[int(e.centroid.x//12),int(e.centroid.y//12)].append(e)
    def en(g):
        I=[]; d=[]
        for e in g:
            b=e.bounds; X,Y=np.meshgrid(np.arange(b[0]-.9,b[2]+.95,.1),np.arange(b[1]-.9,b[3]+.95,.1)); X,Y=X.ravel(),Y.ravel(); ke=e.buffer(-.04); ke=e if ke.is_empty else ke; i=contains_xy(ke,X,Y); r=contains_xy(e.buffer(.8),X,Y)&~contains_xy(e.buffer(.3),X,Y)
            if i.sum()<2: i=contains_xy(e.buffer(.05),X,Y)
            st=max(1,int(i.sum()//150)); sr=max(1,int(r.sum()//150)); pi=np.c_[X[i],Y[i]][::st]; pr=np.c_[X[r],Y[r]][::sr]; d.append((e,sum(map(len,I)),len(pi),len(pr))); I+=[pi,pr]
        try: R=proev(np.concatenate(I))
        except Exception as x: print('sprunget over',repr(x),file=sys.stderr); return []
        ud=[]
        for e,a,n,m in d:
            ser_=vis=0; ret=set()
            for r,h,x in R:
                u=x[a+n:a+n+m]; i=x[a:a+n].mean(-1)
                if len(u)<4 or len(i)<1: continue
                l=u.mean(-1); md=np.median(u,0); gr=(2*md[1]-md[0]-md[2])/(md.sum()+1)
                if md.mean()<95 or gr>.02 or np.percentile(l,75)-np.percentile(l,25)>26: continue   # skygge, blade eller uro rundt om: fotoet kan ikke bruges
                vis+=1; ret.add(r); ser_+=np.median(i)-np.median(l)>12
            ud.append([round(e.centroid.x,2),round(e.centroid.y,2),round(ser_/vis,2) if vis else 0,vis,len(ret),round(e.area,2)])
        return ud
    with ThreadPoolExecutor(10) as ex: return [q for r in ex.map(en,[G[k] for k in sorted(G)]) for q in r]
if __name__=='__main__':
    T0=time.time(); liste(); noegle(); hvad=ARG or ['fortov','maling']; fil=f'{HER}/veje/{OMR}_skraa.json'; ny={}
    if 'fortov' in hvad: ny.update(belaegning(json.load(open(f'{HER}/veje/{OMR}_ting.json',encoding='utf8')))); print({k:dict(collections.Counter(q[2] for q in ny[k])) for k in('fortov','huller')})
    if 'maling' in hvad: ny['pletter']=maling(); print('pletter',len(ny['pletter']),'står fast',sum(q[3]>2 and q[2]>=.7 for q in ny['pletter']),'flytter sig',sum(q[3]>2 and q[2]<.4 for q in ny['pletter']))
    ud=json.load(open(fil,encoding='utf8')) if os.path.exists(fil) else {}   # læses lige før, der skrives: de to dele kan køre samtidig
    ud.update(ny,kilde='Målt på Skråfotos billeder lige oppefra og fra fire sider (Skråfoto 2025, DMI, Kort og Grunddata, CC BY 4.0).'); json.dump(ud,open(fil,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':')); print(round(time.time()-T0),'s')
