# Finder p-båsene på parkeringspladserne. Kør: python pbaase.py <by> <område> --noegle <fil>     (efter tegn.py; et par minutter)
# Der ledes på alle parkeringspladser fra OpenStreetMap og på al belægning over 250 m2. maerker.py ser kun på vejene.
# En lys streg alene kan være en bil, en kantsten eller en fuge. Båse kendes på, at stregerne er lige lange og står på række med samme afstand.
#   1. Streger: lysere end begge sider i mindst 1,6 m, i den samme retning, på tre lodrette fotos på én gang.
#   2. Rækker: mindst fire streger med samme afstand (2,2-3,1 m), samme retning og samme længde.
#   3. En streg, der mangler inde i en række, tegnes med: dér holder der en bil. Ud over rækkens ender gættes der ikke.
# Resultat: data/veje/<område>_pbaase.json {"pladser": [[x,y,...]], "linjer": [[x1,y1,x2,y2]]}. vejflader.py tegner dem i stedet for det, maerker.py har målt på pladserne.
import sys,gzip,subprocess,math
from concurrent.futures import ThreadPoolExecutor
from foto import *
import maerker as mk
from scipy import ndimage as nd
from shapely.geometry import Polygon,box,Point,LineString
from shapely.ops import unary_union
from shapely import contains_xy,STRtree,prepare
ST=mk.ST; DEL,KANT=60.,12.; BRED=.12; AFST=(2.2,3.1)
OSMP=[]   # p-pladserne i OpenStreetMap, sat af pladser()
def pladser():
    J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); x0,y0,b=J['felt']; bb=box(x0,y0,x0+b,y0+b); C=hg.C; O=[]
    for e in json.load(gzip.open(f'{HER}/raa/{BY}/land.json.gz'))['elements']:
        if e.get('tags',{}).get('amenity')=='parking' and e['type']=='way' and len(e.get('geometry',[]))>3:
            g=Polygon([((q['lon']-C['midte'][1])*hg.KX,(q['lat']-C['midte'][0])*hg.KY) for q in e['geometry']]).buffer(0)
            if g.intersects(bb): O.append(g.buffer(1))
    OSMP[:]=O
    B=unary_union([fl(q[1:]).buffer(.15) for q in J['belaegning'] if q[0]!='jord']); B=B.buffer(-2).buffer(2); O=unary_union([*O,*[g for g in getattr(B,'geoms',[B]) if g.area>250]]).intersection(bb); H=[Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0) for h in json.load(open(f'{HER}/huse/{OMR}.json',encoding='utf8'))['huse'].values() for d in h['dele'] if len(d.get('p',[]))>5 and not d.get('stolper')]
    return [g for g in getattr(O,'geoms',[O])],STRtree(H),H
def lyst(x0,y0,W,pl):   # hvor meget lysere end jorden rundt om, og om det er uden farve. Midterværdien af tre fotos
    x,y,O=mk.paa_jorden(x0,y0,W,W); X,Y=np.meshgrid(x,y); m=contains_xy(pl,X,Y); D=[]
    for f in O: g=f.mean(-1); D.append(np.clip(g-nd.uniform_filter(nd.median_filter(g[::4,::4],9).repeat(4,0).repeat(4,1)[:g.shape[0],:g.shape[1]],5),-60,60)*(f.max(-1)-f.min(-1)<38))
    return x,y,np.median(np.array(D),0).astype(np.float32),m
def streger(x0,y0,W,pl):   # [(midte x, y, retning, fra, til, styrke)]
    x,y,d,m=lyst(x0,y0,W,pl); ud=[]; L=1.6; n=int(L/ST)
    if not m.any(): return []
    R=[]; V=np.arange(0,180,5.)
    for v in V:   # stregens midte mod begge sider, og så jævnt langs stregen. En bil er lys over en bredere flade og falder ud
        a=math.radians(v); c,s=math.cos(a),math.sin(a); skub=lambda q:nd.shift(d,(-c*q/ST,s*q/ST),order=1,mode='nearest'); mid=nd.gaussian_filter(d,.7); r=np.minimum(mid,45)-np.maximum(skub(.36),skub(-.36)); r=np.clip(r,-12,30)
        k=np.zeros((n|1,)*2,np.float32); h=(n|1)//2
        for t in np.linspace(-h,h,4*h): k[int(round(h+s*t)),int(round(h+c*t))]=1
        from scipy.signal import fftconvolve
        R.append(fftconvolve(r,k/k.sum(),'same'))
    R=np.array(R); b=R.max(0)*m; w=R.argmax(0); brugt=np.zeros(b.shape,bool); top=np.argwhere((b==nd.maximum_filter(b,5))&(b>7)); top=top[np.argsort(-b[tuple(top.T)])]
    for j,i in top:
        if brugt[j,i]: continue
        bedst=None
        for dv in(-3,-2,-1,0,1,2,3):
            a=math.radians(V[w[j,i]]+dv); c,s=math.cos(a),math.sin(a); t=np.arange(-12,12.01,.1); px,py=i+c*t/ST,j+s*t/ST; p=[nd.map_coordinates(d,[py+c*q/ST,px-s*q/ST],order=1,mode='constant') for q in(-.08,0,.08,-.38,.38)]; r=np.minimum(np.maximum(np.maximum(p[0],p[1]),p[2]),45)-np.maximum(p[3],p[4]); r=nd.uniform_filter1d(r,5); god=r>5; o=len(t)//2
            fri=nd.binary_closing(np.pad(god,8),np.ones(7))[8:-8]; z=np.flatnonzero(fri[max(0,o-3):o+4])
            if not len(z): continue
            lb,_=nd.label(fri); q=np.flatnonzero(lb==lb[max(0,o-3)+z[len(z)//2]]); f=r[q].clip(-5,25).sum()
            if bedst is None or f>bedst[0]: bedst=(f,a,t[q[0]],t[q[-1]],r[q].mean())
        if bedst is None or bedst[3]-bedst[2]<1.4: continue
        f,a,t0,t1,st=bedst; c,s=math.cos(a),math.sin(a); t=np.arange(t0,t1,.05); u=np.zeros(b.shape,bool); jj=np.clip(np.round(j+s*t/ST).astype(int),0,b.shape[0]-1); ii=np.clip(np.round(i+c*t/ST).astype(int),0,b.shape[1]-1)
        if brugt[jj,ii].mean()>.5: continue
        for q in range(-3,4): brugt[np.clip(jj+int(round(c*q)),0,b.shape[0]-1),np.clip(ii-int(round(s*q)),0,b.shape[1]-1)]=True
        ud.append([float(x[0]+i*ST+c*(t0+t1)/2),float(y[0]+j*ST+s*(t0+t1)/2),a%math.pi,float(t1-t0),float(st)])
    return ud
vink=lambda a,b:abs((a-b+math.pi/2)%math.pi-math.pi/2)
def raekker(Z):   # Z: streger. Finder rækkerne grådigt: den række, flest streger er enige om, tages først
    Z=[z for z in Z if 1.6<=z[3]<=13]; fri=set(range(len(Z))); ud=[]
    if len(Z)<4: return ud
    C=np.array([z[:2] for z in Z]); A=np.array([z[2] for z in Z]); LN=np.array([z[3] for z in Z])
    from scipy.spatial import cKDTree
    T=cKDTree(C)
    def tael(i,j):
        u=np.array([math.cos(A[i]),math.sin(A[i])]); n=np.array([-u[1],u[0]]); v=C[j]-C[i]; p=v@n
        if not AFST[0]<=abs(p)<=AFST[1] or abs(v@u)>3.4: return None
        o=C[i].copy(); K={}
        for runde in range(3):   # afstanden rettes til, efterhånden som rækken vokser
            K={}
            for q in T.query_ball_point(o,70):
                if q not in fri or vink(A[q],A[i])>math.radians(5): continue
                w=C[q]-o; k=(w@n)/(v@n); kr=round(k); af=abs(k-kr)*abs(v@n); lg=abs((w-kr*v)@u)
                if af<.28 and lg<max(.6,abs(LN[q]-LN[i])/2+.5): 
                    if kr not in K or lg<K[kr][0]: K[kr]=(lg,q)
            ks=sorted(K)   # højst fire pladser i træk må mangle
            if 0 not in K: return None
            a=b=ks.index(0)
            while a>0 and ks[a]-ks[a-1]<=5: a-=1
            while b<len(ks)-1 and ks[b+1]-ks[b]<=5: b+=1
            K={k:K[k][1] for k in ks[a:b+1]}
            if len(K)<3: return None
            kk=np.array(sorted(K)); P_=C[[K[k] for k in kk]]; M=np.c_[kk,np.ones(len(kk))]; s=np.linalg.lstsq(M,P_@n,rcond=None)[0]; e=np.median((P_-o)@u-kk*(v@u)); 
            if len(kk)>3: m2=np.median([(P_[b_]-P_[a_])@u/(kk[b_]-kk[a_]) for a_ in range(len(kk)) for b_ in range(a_+1,len(kk))])
            else: m2=v@u
            v=n*s[0]+u*m2; o=n*s[1]+u*np.median(P_@u-kk*m2)
            if not AFST[0]<=abs(s[0])<=AFST[1]: return None
        return K,o,v,u
    while True:
        bedst=None; F=sorted(fri)
        for i in F:
            for j in T.query_ball_point(C[i],4.6):
                if j<=i or j not in fri or vink(A[i],A[j])>math.radians(4): continue
                r=tael(i,j)
                if r is None: continue
                K=r[0]; sp=max(K)-min(K)+1; p=len(K)-.45*(sp-len(K))+.1*min(8,np.median(LN[list(K.values())]))
                if len(K)>=4 and (bedst is None or p>bedst[0]): bedst=(p,*r)
        if bedst is None: break
        _,K,o,v,u=bedst; ids=list(K.values()); ks=np.array(sorted(K)); hele=np.array([K[k] for k in ks]); a=float(np.median(A[hele]-np.round((A[hele]-A[hele[0]])/math.pi)*math.pi)); ur=np.array([math.cos(a),math.sin(a)]); ur=ur if ur@u>0 else -ur
        e0=[(C[q]-(o+k*v))@ur-LN[q]/2 for k,q in K.items()]; e1=[(C[q]-(o+k*v))@ur+LN[q]/2 for k,q in K.items()]; t0,t1=float(np.percentile(e0,35)),float(np.percentile(e1,65)); fri-=set(ids)
        if not 3.7<=t1-t0<=11.5 or len(K)<.6*(ks[-1]-ks[0]+1): continue   # under træer og i hække findes der altid lyse prikker, der tilfældigt står med den rigtige afstand
        linj=[[*(o+k*v+ur*t0),*(o+k*v+ur*t1)] for k in range(ks[0],ks[-1]+1)]; g=LineString([o+ks[0]*v,o+ks[-1]*v]).buffer(max(1.,(t1-t0)/2-.2),cap_style='flat'); fri-={q for q in list(fri) if g.contains(Point(C[q])) and vink(A[q],a)<.1}
        tv=[]   # den lange streg på tværs, som båsene hænger sammen med
        vv=v/np.hypot(*v); va=math.atan2(v[1],v[0])
        for q,z in enumerate(ALLE):
            if vink(z[2],va)<math.radians(4) and z[3]>3.5:
                w=np.array(z[:2])-o; tt=np.linalg.solve(np.c_[ur,vv],w)
                if t0-.4<=tt[0]<=t1+.4 and ks[0]*np.hypot(*v)-1<tt[1]<ks[-1]*np.hypot(*v)+1: tv.append((tt[0],z[3]))
        if tv:
            m=float(np.median([t for t,_ in tv])); l=sum(z for t,z in tv if abs(t-m)<.4)
            if l>.35*np.hypot(*v)*(ks[-1]-ks[0]): linj.append([*(o+ks[0]*v+ur*m),*(o+ks[-1]*v+ur*m)])
        ud.append(dict(antal=len(K),pladser=int(ks[-1]-ks[0]+1),afstand=round(float(abs(v@np.array([-ur[1],ur[0]]))),2),laengde=round(t1-t0,2),linjer=np.round(linj,2).tolist()))
    return ud
ALLE=[]
def en_plads(nr):
    global ALLE; import warnings; warnings.simplefilter('ignore'); G,HT,H=pladser(); g=G[nr]; h=[H[i].buffer(.5) for i in HT.query(g.buffer(3))]; pl=g.difference(unary_union(h)) if h else g; x0,y0,x1,y1=pl.bounds; Z=[]
    prepare(pl)
    for i in range(max(1,math.ceil((x1-x0)/DEL))):
        for j in range(max(1,math.ceil((y1-y0)/DEL))):
            a,b=x0+i*DEL,y0+j*DEL
            if pl.intersection(box(a,b,a+DEL,b+DEL)).area<20: continue
            Z+=[z for z in streger(a-KANT,b-KANT,DEL+2*KANT,pl) if a<=z[0]<a+DEL and b<=z[1]<b+DEL]
    ALLE=Z; R=raekker(Z); hu=unary_union(h) if h else Polygon()
    for r in R: r['linjer']=[[*map(float,np.round(np.array(l.coords).ravel(),2))] for q in r['linjer'] for l in [LineString([q[:2],q[2:]]).difference(hu)] for l in getattr(l,'geoms',[l]) if l.length>1]   # ikke ind under huse
    return dict(streger=Z,raekker=R)
def sorter(R,g):   # to regler mod fliser og brædder, der ligner båse: en rigtig bås er højst 2,68 m bred her, og uden for de kendte p-pladser skal mindst én række være på syv streger
    R=[r for r in R if r['afstand']<2.69]; kendt=any(o.intersection(g).area>.2*o.area for o in OSMP); return R if kendt or any(r['antal']>=7 for r in R) else []
def midter(r):   # midten af hver bås og bilens retning i grader mod uret fra øst. Lange streger er to båse efter hinanden
    L=[np.array(l,float).reshape(2,2) for l in r['linjer']]; L=[l for l in L if np.hypot(*(l[1]-l[0]))>.6*r['laengde']]; ud=[]
    if len(L)<2: return ud
    d=[(l[1]-l[0])/np.hypot(*(l[1]-l[0])) for l in L]; u=max(d,key=lambda e:sum(abs(e@f)>.98 for f in d)); L=[l if (l[1]-l[0])@u>0 else l[::-1] for l,e in zip(L,d) if abs(e@u)>.98]; n=np.array([-u[1],u[0]]); L.sort(key=lambda l:l.mean(0)@n)
    for a,b in zip(L,L[1:]):
        if not .85<(b.mean(0)-a.mean(0))@n/r['afstand']<1.15: continue
        p,q=(a[0]+b[0])/2,(a[1]+b[1])/2
        for k in((.25,.75) if r['laengde']>7.5 else (.5,)): m=p+(q-p)*k; ud.append([round(float(m[0]),1),round(float(m[1]),1),round(math.degrees(math.atan2(u[1],u[0])))])
    return ud
def main():
    T=time.time(); liste(); noegle(); G,_,_=pladser(); ids=sorted(range(len(G)),key=lambda i:-G[i].area)
    def koer(i): r=subprocess.run([sys.executable,__file__,BY,OMR,'plads',str(i),*(['--noegle',NFIL] if NFIL else [])],capture_output=True,text=True); return (i,json.loads(r.stdout)) if not r.returncode else sys.exit(f'plads {i}: '+r.stderr[-600:])
    if '--fra' in ARG: R={int(k):v for k,v in json.load(open(ARG[ARG.index('--fra')+1])).items()}   # kun reglerne igen, ud fra en fil gemt med --vis
    else:
        with ThreadPoolExecutor(6) as ex: R=dict(ex.map(koer,ids))
    for i in R: R[i]['raekker']=sorter(R[i]['raekker'],G[i])
    med=[i for i in range(len(G)) if R[i]['raekker']]; LI=[l for i in med for r in R[i]['raekker'] for l in r['linjer']]
    fl=[np.round(np.array(e.exterior.coords)[:-1],1).ravel().tolist() for i in med for e in [G[i]]]
    BA=[m for i in med for r in R[i]['raekker'] for m in midter(r)]; json.dump(dict(pladser=fl,linjer=LI,baase=BA),open(f'{HER}/veje/{OMR}_pbaase.json','w'),separators=(',',':')); print(len(G),'pladser set efter;',len(med),'med båse;',sum(len(R[i]['raekker']) for i in med),'rækker;',len(LI),'streger;',len(BA),'båse',round(time.time()-T),'s')
    if '--vis' in ARG: json.dump({str(i):dict(R[i],g=np.array(G[i].exterior.coords).tolist()) for i in R},open(ARG[ARG.index('--vis')+1],'w'))
if __name__=='__main__':
    if ARG and ARG[0]=='plads': liste(); noegle(); print(json.dumps(en_plads(int(ARG[1]))))
    elif ARG and ARG[0]=='antal': G,_,_=pladser(); print(len(G),round(sum(g.area for g in G)),[(i,round(g.centroid.x),round(g.centroid.y),round(g.area)) for i,g in enumerate(G) if g.area>1200])
    else: main()
