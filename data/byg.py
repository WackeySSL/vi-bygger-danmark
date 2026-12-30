# Bygger en by til siden: terræn, vand, huse, veje, arealer, træer og navne. Kør: python byg.py horsens   (hent først rådata med hent.py)
# Kilder: OpenStreetMap (ODbL), Danmarks Højdemodel via Mapterhorn, trækroner fra Meta/WRI (CC BY 4.0). Rådata i raa/<by>/, byens egne regler i byer/<by>.json.
import json,gzip,math,base64,zlib,hashlib,os,sys,time,collections,re
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import polygonize,unary_union
from PIL import Image,ImageDraw
from shapely import make_valid,affinity,STRtree,contains_xy
from scipy.ndimage import map_coordinates,gaussian_filter,maximum_filter
HER=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HER); import vejflader; BY=sys.argv[1] if len(sys.argv)>1 else 'horsens'; CF=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); RAA=f'{HER}/raa/{BY}/'; UD=f'{HER}/../side/{BY}.json'; T0=time.time(); P0=lambda *a:print(f'{time.time()-T0:5.1f}s',*a,flush=True)
LA0,LO0=CF['midte']; HX,HY=CF['halv']; KX=111320*math.cos(math.radians(LA0))*1.0023; KY=111340; X0,X1,Y0,Y1=-HX,HX,-HY,HY; Q=min(5,int(65535/(2*max(HX,HY))*4)/4)   # meter fra byens midte, op til 5 enheder pr. meter
if Q<3: sys.exit('Byen er for stor: højst 10 km til hver side')
xy=lambda la,lo:((lo-LO0)*KX,(la-LA0)*KY); ll=lambda x,y:(LA0+y/KY,LO0+x/KX)
laes=lambda n:json.load(gzip.open(RAA+n+'.json.gz'))['elements']; enc=lambda a:base64.b64encode(zlib.compress(np.asarray(a).tobytes(),9)).decode()
VIS=box(X0,Y0,X1,Y1); ud={}
def pts(g): return [xy(q['lat'],q['lon']) for q in g if q]
def ringe(ms): ls=[LineString(p) for p in (pts(m) for m in ms) if len(p)>1]; return list(polygonize(unary_union(ls))) if ls else []
def flade(e):
    if e['type']=='relation':
        g=lambda inner:[m['geometry'] for m in e.get('members',[]) if (m.get('role')=='inner')==inner and 'geometry' in m]
        o=unary_union(ringe(g(False))); i=ringe(g(True)); return o.difference(unary_union(i)) if i else o
    p=pts(e.get('geometry',[])); return make_valid(Polygon(p)) if len(p)>3 and p[0]==p[-1] else None
tag=lambda e,*k:next((e.get('tags',{}).get(x) for x in k if e.get('tags',{}).get(x)),None)
dele=lambda f:[g for g in (f.geoms if hasattr(f,'geoms') else [f]) if g.geom_type=='Polygon' and not g.is_empty]
REL=laes('rel'); ALT=[e for e in laes('land') if e['type']=='way']+REL; L=[e for e in ALT if 'highway' not in e.get('tags',{})]; V=[e for e in ALT if 'highway' in e.get('tags',{}) or 'waterway' in e.get('tags',{})]
set_=set(); B=[]
for e in [e for e in laes('byg') if e['type']=='way']+REL:
    if tag(e,'building') and (e['type'],e['id']) not in set_: set_.add((e['type'],e['id'])); B.append(e)
P0('læst',len(L),len(V),len(B))

# ---------- vand ----------
TE=np.load(RAA+'terraen.npz'); T4=gaussian_filter(TE['G'].astype(np.float32),.9)
def ter(x,y): return map_coordinates(T4,[(np.asarray(y,float)-TE['y0'])/TE['st'],(np.asarray(x,float)-TE['x0'])/TE['st']],order=1,mode='nearest')
kyst=[LineString(pts(e['geometry'])) for e in L if tag(e,'natural')=='coastline']; rand=VIS.buffer(400,join_style=2)
fl=list(polygonize(unary_union([*[k.intersection(rand) for k in kyst],rand.boundary])))
def hav(p): x0,y0,x1,y1=p.bounds; q=np.random.default_rng(1).uniform((x0,y0),(x1,y1),(4000,2)); k=contains_xy(p,q[:,0],q[:,1]); h=ter(q[k,0],q[k,1]); return len(h)>5 and np.median(abs(h))<.6 and np.percentile(h,90)<1.5
vand=[(p,0.) for p in fl if p.area>1e4 and hav(p)]
for e in L:
    if tag(e,'natural')=='water' or tag(e,'landuse')=='basin':
        f=flade(e)
        if f is None or f.area<180 or not f.intersects(VIS): continue
        g=np.array(f.convex_hull.exterior.coords); lv=CF.get('vandstand',{}).get(tag(e,'name')); lv=lv if lv is not None else float(np.percentile(ter(g[:,0],g[:,1]),12)); vand.append((f,lv))
VEJ={'motorway':(1,9),'trunk':(1,9),'primary':(1,9),'secondary':(2,8.4),'tertiary':(3,7.4),'unclassified':(4,5.6),'residential':(5,6),'living_street':(6,5.4),'pedestrian':(6,5.5),'service':(7,3.7),'cycleway':(8,2.4),'footway':(9,1.9),'path':(10,1.7),'track':(10,2.8),'bridleway':(10,2),'steps':(11,1.8)}
for k in list(VEJ): VEJ.setdefault(k+'_link',(VEJ[k][0],5.5))
bro=unary_union([LineString(pts(e['geometry'])).buffer(VEJ[tag(e,'highway')][1]/2+2.5) for e in V if tag(e,'bridge') and tag(e,'highway') in VEJ and 'geometry' in e and VEJ[tag(e,'highway')][0]<8])
VP=[]
for f,lv in vand:
    f=f.intersection(VIS).difference(bro).simplify(.7)
    for p in dele(f):
        if p.area>120: VP.append((Polygon(p.exterior,[r for r in p.interiors if Polygon(r).area>120]),lv))
hd,co=[],[]
for p,lv in VP:
    rs=[p.exterior,*p.interiors]; hd+=[len(rs),round(lv*100)]+[len(r.coords)-1 for r in rs]
    for r in rs: co+=[round((v-o)*Q) for c in r.coords[:-1] for v,o in zip(c,(X0,Y0))]
ud['VAND']=dict(n=len(VP),h=enc(np.array(hd,'<i2')),c=enc(np.clip(co,0,65535).astype('<u2'))); P0('vand',len(VP),len(co)//2)

# ---------- terræn: ét net med 12,5 m mellem punkterne ----------
ST=12.5; gx=np.arange(X0,X1+.1,ST); gy=np.arange(Y0,Y1+.1,ST); GX,GY=np.meshgrid(gx,gy); G=ter(GX,GY); G=gaussian_filter(G,.55)
G=np.maximum(G,.55)
for p,lv in VP:
    a,b,c,d=p.bounds; i0,i1=np.searchsorted(gx,[a-20,c+20]); j0,j1=np.searchsorted(gy,[b-20,d+20]); s=(slice(j0,j1),slice(i0,i1))
    if i1<=i0 or j1<=j0: continue
    ind=contains_xy(p,GX[s],GY[s]); G[s]=np.where(ind,np.minimum(G[s],lv-2.2),G[s])
# fint terræn, hvor udearealerne er målt: fire gange tættere net uden bump fra husene
FT=4; FIN=[]
def uden_huse(A,x0,y0): # jævner jorden hen under husene
    im=Image.new('L',A.shape[::-1]); d=ImageDraw.Draw(im); w=box(x0,y0,x0+A.shape[1],y0+A.shape[0])
    for e in B:
        f=flade(e)
        if f is not None and f.intersects(w):
            for p in dele(f): d.polygon([(x-x0,y-y0) for x,y in p.exterior.coords],fill=1,outline=1)
    m=maximum_filter(np.asarray(im),5)>0; r=m.copy(); U=A.copy()
    for s in (1.5,3,6,12,25,50):
        if not r.any(): break
        v=gaussian_filter((~m).astype(np.float32),s,truncate=2.5); q=gaussian_filter(np.where(m,0,A),s,truncate=2.5); k=r&(v>.12); U[k]=q[k]/v[k]; r&=~k
    return gaussian_filter(U,1.1)
for k_,(a,b,c,d) in enumerate(CF.get('fint_terraen',[])):
    A=uden_huse(np.load(RAA+'fint.npz')[f'G{k_}'],a,b); st=ST/FT; X,Y=np.meshgrid(np.arange(a,c+.01,st),np.arange(b,d+.01,st)); g=np.maximum(map_coordinates(A,[Y-b,X-a],order=1,mode='nearest'),.55); lav=np.zeros(g.shape,bool)
    for p,lv in VP:
        x0,y0,x1,y1=p.bounds
        if x1<a or x0>c or y1<b or y0>d: continue
        i=contains_xy(p,X,Y); g=np.where(i,np.minimum(g,lv-2.2),g); lav|=i
    i0,j0=round((a-X0)/ST),round((b-Y0)/ST); s=(slice(j0,j0+(g.shape[0]-1)//FT+1),slice(i0,i0+(g.shape[1]-1)//FT+1)); gl=map_coordinates(G,[(Y-Y0)/ST,(X-X0)/ST],order=1,mode='nearest'); v=np.clip(np.minimum.reduce([X-a,c-X,Y-b,d-Y])/75,0,1); g=gl*(1-v)+g*v; G[s]=g[::FT,::FT]
    q=np.round((g+20)*50).astype('<i4'); q=np.diff(np.diff(q,axis=1,prepend=0),axis=0,prepend=0); FIN.append(dict(x=a,y=b,st=st,w=g.shape[1],h=g.shape[0],z=enc(q.astype('<i2')))); P0('fint terræn',g.shape,len(FIN[-1]['z'])//1024,'KB')
ud['FIN']=FIN
H=np.round((G+20)*20).astype('<i4'); ud['HOJDE']=dict(w=len(gx),h=len(gy),z=enc(np.diff(H,axis=1,prepend=0).astype('<i2'))); P0('terræn',G.shape,len(ud['HOJDE']['z'])//1024,'KB',G.min(),G.max())
def Hn(x,y): return map_coordinates(G,[(np.asarray(y)-Y0)/ST,(np.asarray(x)-X0)/ST],order=1,mode='nearest')

# ---------- veje ----------
navne=[''];nidx={'':0}
def nv(n):
    if n not in nidx: nidx[n]=len(navne); navne.append(n)
    return nidx[n]
vh,vc,vn=[],[],[];VL=[];PL=[]
def stykker(c): # del ved kanten af byen
    out=[[]]
    for q in c: (out[-1].append(q) if X0+8<q[0]<X1-8 and Y0+8<q[1]<Y1-8 else out.append([]))
    return [s for s in out if len(s)>1]
# målte veje (data/veje/*.json) afløser forløb, bredde og fortov; punkter, der ikke er flyttet, beholder deres nøjagtige sted, så krydsene hænger sammen
MVF={fn:json.load(open(f'{HER}/veje/{fn}.json',encoding='utf8'))['veje'] for fn in CF.get('maalt_jord',[]) if os.path.exists(f'{HER}/veje/{fn}.json')}; MV={v['id']:v for l in MVF.values() for v in l}
for e in V+[e for e in L if tag(e,'railway')=='rail' and tag(e,'highway') is None]:
    if 'geometry' not in e: continue
    t=e.get('tags',{}); hw=t.get('highway'); c=pts(e['geometry'])
    mv=MV.get(e['id']) if e['type']=='way' else None
    if mv: gl={(round(x,2),round(y,2)):(x,y) for x,y in c}; c=[gl.get((x,y),(x,y)) for x,y in mv['linje']]
    if hw in VEJ:
        k,w=VEJ[hw]
        if t.get('area')=='yes' or (hw=='pedestrian' and c[0]==c[-1] and len(c)>4): PL.append(Polygon(c)) if len(c)>3 else 0; continue
        if t.get('tunnel') and t['tunnel']!='no' and k>=8: continue
        if t.get('service') in('parking_aisle',): w=5.2
        if t.get('service')=='driveway': w=3
        if k<=5 and t.get('oneway')=='yes' and t.get('junction')!='roundabout': w*=.72 if k<5 else .8
        try: w=float(t['width']) if 2<float(t.get('width',0))<16 else w
        except ValueError: pass
        fl_=(1 if t.get('oneway')=='yes' or t.get('junction')=='roundabout' else 0)|(2 if t.get('bridge') else 0)|(4 if k in(1,2,3,5,6) and t.get('sidewalk') not in('no','none') else 0)|(8 if t.get('lit')=='yes' or (k in(2,3,5) and t.get('lit')!='no') else 0)|(16 if t.get('service')=='parking_aisle' else 0)|(32 if t.get('junction')=='roundabout' else 0)|(64 if t.get('access') in('private','no') else 0)
        if mv and 'asfalt' in mv: w=float(np.mean(mv['asfalt'])); fl_=fl_&~4|(4 if mv.get('fortov') else 0)|128   # 128: tegnes som målte flader
        elif mv and 'bredde' in mv: w=mv['bredde']
        ms=t.get('maxspeed',''); sp=int(ms) if ms.isdigit() else {1:80,2:50,3:50,4:60,5:40,6:15,7:20}.get(k,0)
    elif t.get('railway')=='rail': k,w,fl_,sp=12,3,0,0
    elif t.get('waterway') in('river','stream','ditch','canal') and not t.get('tunnel'): k,w,fl_,sp=13,{'river':7,'canal':5,'stream':2.2}.get(t['waterway'],1.2),0,0
    else: continue
    for s in stykker(c):
        VL.append((k,w,fl_,LineString(s))); vh.append((k,fl_,round(w*10),sp)); vn+=[nv(t.get('name','') if k<12 else ''),len(s)]; vc+=[round((v-o)*Q) for q in s for v,o in zip(q,(X0,Y0))]
ud['VEJ']=dict(n=len(vh),h=enc(np.array(vh,'u1').T),i=enc(np.array(vn,'<u2')),c=enc(np.diff(np.array(vc,'<i4').reshape(-1,2),axis=0,prepend=0).astype('<i2').T)); P0('veje',len(vh),len(vc)//2,'punkter',{k:len(v)//1024 for k,v in ud['VEJ'].items() if k!='n'})
KOER=[(l.buffer(w/2+.9),k) for k,w,f,l in VL if k<=8]; KT=STRtree([a for a,_ in KOER])

# ---------- arealer til jorden ----------
AK={'farmland':1,'residential':2,'grass':3,'meadow':4,'grassland':4,'recreation_ground':3,'park':3,'village_green':3,'golf_course':3,'garden':3,'greenfield':4,'cemetery':5,'allotments':5,'orchard':5,'plant_nursery':5,'forest':6,'wood':6,'scrub':7,'shrubbery':7,'wetland':8,'sand':9,'beach':9,'industrial':10,'retail':11,'commercial':11,'farmyard':12,'construction':12,'brownfield':12,'railway':12,'pitch':13,'parking':14,'playground':15,'school':16,'basin':3,'flowerbed':7,'track':17,'swimming_pool':18,'marina':0,'quarry':12}
A=[]
for e in L+V:
    t=e.get('tags',{}); 
    if t.get('highway') or t.get('building') or t.get('parking') in('underground','multi-storey'): continue
    kl=next((AK[t[k]] for k in('landuse','natural','leisure','amenity') if t.get(k) in AK),None)
    if not kl: continue
    f=flade(e)
    if f is None or f.area<40 or not f.intersects(VIS): continue
    if t.get('surface') in('artificial_turf',): kl=13
    A.append((kl,f.intersection(VIS)))
A+=[(19,p.buffer(0).intersection(VIS)) for p in PL if p.intersects(VIS)]
A.sort(key=lambda a:-a[1].area); ah,ac=[],[]
for kl,f in A:
    f=f.simplify(.5 if f.area<3000 else 1.2)
    for p in dele(f):
        if p.area<30: continue
        rs=[p.exterior,*[r for r in p.interiors if Polygon(r).area>40]]; ah+=[kl,len(rs)]+[len(r.coords)-1 for r in rs]
        for r in rs: ac+=[round((v-o)*Q) for c in r.coords[:-1] for v,o in zip(c,(X0,Y0))]
ud['AREAL']=dict(h=enc(np.array(ah,'<u2')),c=enc(np.diff(np.array(ac,'<i4').reshape(-1,2),axis=0,prepend=0).astype('<i2').T)); P0('arealer',len(A),len(ac)//2,'punkter',len(ud['AREAL']['c'])//1024,'KB')
ZONE={k:[f for kl,f in A if kl==k] for k in(10,11,14,16)}; ZT={k:STRtree(v) for k,v in ZONE.items()}
izone=lambda k,p:len(ZT[k].query(p,predicate='within'))>0

# ---------- huse ----------
def rekt(p):
    c=np.array(p.exterior.coords); d=np.diff(c,axis=0); l=np.hypot(*d.T); a=np.arctan2(d[:,1],d[:,0])%(np.pi/2); w=np.angle((l*np.exp(4j*a)).sum())/4; q=affinity.rotate(p,-w,origin=(0,0),use_radians=True); c=np.array(q.exterior.coords)
    def snap(v):
        u=np.sort(v); g=[[u[0]]]
        for z in u[1:]: (g[-1].append(z) if z-g[-1][-1]<.7 else g.append([z]))
        return np.array([np.mean(k) for k in g])
    xs,ys=snap(c[:,0]),snap(c[:,1])
    if len(xs)<2 or len(ys)<2 or len(xs)>26 or len(ys)>26: return w,[]
    M=contains_xy(q,*np.meshgrid((xs[1:]+xs[:-1])/2,(ys[1:]+ys[:-1])/2)); out=[]
    for _ in range(6):
        best=(0,)
        for j0 in range(len(ys)-1):
            col=np.ones(len(xs)-1,bool)
            for j1 in range(j0,len(ys)-1):
                col&=M[j1]
                if not col.any(): break
                i0=None
                for i in range(len(xs)):
                    on=i<len(xs)-1 and col[i]
                    if on and i0 is None: i0=i
                    if not on and i0 is not None:
                        a_=(xs[i]-xs[i0])*(ys[j1+1]-ys[j0])
                        if a_>best[0]: best=(a_,i0,i,j0,j1+1)
                        i0=None
        if best[0]<7: break
        _,i0,i1,j0,j1=best; out.append((xs[i0],ys[j0],xs[i1],ys[j1])); M[j0:j1,i0:i1]=False
    return w,out
LAV={'garage','shed','carport','garages','hut','greenhouse','roof','service','allotment_house','storage','storage_tank','slurry_tank','silo'}
bh,bs,bc=[],[],[];BP=[];st_=collections.Counter()
# stil: 0 villa, 1 etagehus, 2 hal, 3 butik/midtby, 4 kirke, 5 skur uden vinduer, 6 kontor. tag: 0 fladt, 1 saddeltag, 2 mansard, 3 spir
def del_(p,stil,tg,ev,rej,mur,tf):
    n=len(p); a=sum(p[i][0]*p[(i+1)%n][1]-p[(i+1)%n][0]*p[i][1] for i in range(n))
    if a<0: p=p[::-1]; p=p[-1:]+p[:-1] if tg==1 else p; p=p[1:]+p[:1] if tg==1 and math.dist(p[0],p[1])<math.dist(p[1],p[2]) else p
    bh.append((stil,tg,min(255,round(ev*5)),min(255,round(rej*10)),mur,tf,n)); bs.extend((round((p[0][0]-X0)*Q),round((p[0][1]-Y0)*Q))); q=[(round(x*10),round(y*10)) for x,y in p]
    for i in range(1,n): bc.extend((q[i][0]-q[i-1][0],q[i][1]-q[i-1][1]))
    BP.append(Polygon(p)); st_[(stil,tg)]+=1
def mitre(p,d): # indad langs vinkelhalveringen; None hvis taget folder sig
    n=len(p); o=[]
    for i in range(n):
        a,b,c=np.array(p[i-1]),np.array(p[i]),np.array(p[(i+1)%n]); u,v=(b-a)/np.hypot(*(b-a)),(c-b)/np.hypot(*(c-b)); m=np.array([-u[1]-v[1],u[0]+v[0]]); q=1+u@v
        if q<.25: return None
        o.append(tuple(b+m*d/q))
    P=Polygon(o); return o if P.is_valid and P.area>0 and Polygon(p).contains(P) else None
KE=CF.get('bykerne',{}); KR=KE.get('radius',0); KF=KE.get('felt',[0,0,0,0]); EGNE=CF.get('huse',{})
# målte huse (data/huse/*.json) afløser skønnene; PAL er deres egne farver, solc deres solceller
MAALT={}; PAL=[]; solc=[]; FORM={}; BLIND={}; TAGE={'flad':0,'saddel':1,'valm':4,'ensidig':5,'form':6}  # mål i filen er i decimeter
for fn in CF.get('maalte_huse',[]): MAALT.update(json.load(open(f'{HER}/huse/{fn}.json',encoding='utf8'))['huse'])
RGB=lambda h:[int(h[i:i+2],16) for i in(1,3,5)]
def farve(h): # der er plads til 224 farver; næsten ens farver deles om én plads
    if h not in PAL:
        k=min(PAL,key=lambda q:math.dist(RGB(q),RGB(h)),default=None)
        if k and (len(PAL)>=224 or math.dist(RGB(k),RGB(h))<5): h=k
        else: PAL.append(h)
    return 32+PAL.index(h)
def maalte(m,stil):
    for d in m['dele']:
        p=[(x/10,y/10) for x,y in zip(d['p'][::2],d['p'][1::2])]; t=TAGE[d['t']]; del_(p,d['stil'] if 'stil' in d else stil if Polygon(p).area>=30 or stil!=0 else 5,t,d['e']/10,d.get('r',0)/10,farve(d.get('mur',m['mur'])),farve(d['f']))
        if 'blind' in d: BLIND[len(bh)-1]=sum(1<<i for i in d['blind']) # sider uden vinduer
        if 'flader' in d: FORM[len(bh)-1]=d['flader'] # egne tagflader: [farve, x,y,z, x,y,z ...], z er over jorden
        for q in d.get('s',[]): solc.append((len(bh)-1,*q))
for e in B:
    f=flade(e)
    if f is None or f.area<9: continue
    f=max(dele(f),key=lambda g:g.area,default=None)
    if f is None or not VIS.buffer(-25).contains(f): continue
    a=f.area; c=f.centroid; dm=math.hypot(c.x,c.y); ty=tag(e,'building'); nm=tag(e,'name') or ''; lv=tag(e,'building:levels'); lv=float(lv) if lv and lv.replace('.','').isdigit() else 0
    h=int(hashlib.md5(str(e['id']).encode()).hexdigest()[:8],16); r=lambda k:((h>>(k*5))&31)/31; by=dm<KR or (KF[0]<c.x<KF[2] and KF[1]<c.y<KF[3]); f=f.simplify(.25)
    if f.geom_type!='Polygon': continue
    mur,tf=int(r(5)*7.99),1+int(r(4)*6.99); sp=min(np.ptp(np.array(f.minimum_rotated_rectangle.exterior.coords)@np.array([[math.cos(q),math.sin(q)]]).T) for q in np.arange(0,3.1,.1))
    if ty in LAV or a<40: stil,ev,rej,tg=5,2.3+(1.6 if a>150 else 0),(0 if r(1)<.6 else 1.1),(0 if r(1)<.6 else 1)
    elif ty in('church','chapel','mosque') or 'Kirke' in nm or 'kirken' in nm: stil,ev,rej,tg,mur,tf=4,(8.5 if a>400 else 5.2),(7.5 if a>400 else 4.5),1,(0 if 'Frelsers' in nm or 'Kloster' in nm else 5),1
    elif ty=='stadium': stil,ev,rej,tg=2,13,0,0
    elif ty=='industrial' or ty=='warehouse' or (izone(10,c) and a>220): stil,ev,rej,tg=2,5+4*r(2)+(3 if a>4000 else 0),0,0
    elif by and a>45: n=lv or (2 if a<90 else 2+int(r(2)*2.4) if dm<900 else 2+int(r(2)*1.6)); stil,ev,rej,tg=3 if dm<700 else 1,3.1*n+.7,2.6+1.4*r(3),1
    elif ty in('retail','supermarket','commercial') or izone(11,c) and a>260: stil,ev,rej,tg=3 if a<1500 else 2,(3.2*lv+.8) if lv else 5.2+1.5*r(2),0,0
    elif ty in('apartments','dormitory','hotel') or lv>=3 or (ty in('residential','hospital','office','university') and a>420): n=lv or (4 if a>700 else 3); stil,ev=(6 if ty in('office','hospital','university','hotel') else 1),2.9*n+.5; tg=0 if sp>14 or r(1)<.45 or n>5 else 1; rej=2.8*tg
    elif ty in('school','kindergarten') or izone(16,c) and a>200 or a>620: stil,ev,rej,tg=6,3.8+(3 if r(2)<.3 else 0),0,0
    elif ty in('terrace','semidetached_house'): stil,ev,rej,tg=0,2.7+(2.6 if r(2)<.35 else 0),2.6,1
    else: n=lv if 0<lv<3 else (2 if r(6)<.16 else 1); stil,ev=0,2.6*n+.15*r(3); fl_=sp>13.5 or r(1)<.24; tg=0 if fl_ else 1; rej=0 if fl_ else 1.9+2.4*r(2)**1.5; tf=tf if not fl_ else 0
    if by and a>1000 and sp>20 and nm not in EGNE and stil in(1,3): stil,ev,rej,tg=(3 if dm<420 else 6 if lv or r(2)<.5 else 2),(3.1*lv+.8 if lv else 7.5+3*r(2)),0,0
    if nm in EGNE: E=EGNE[nm]; stil,ev,rej,tg,mur,tf=(E.get(k,v) for k,v in zip(('stil','mur_hoejde','tag_hoejde','tag','mur','tagfarve'),(stil,ev,rej,tg,mur,tf)))
    nøgle=('r' if e['type']=='relation' else '')+str(e['id'])
    if nøgle in MAALT and nm not in EGNE: maalte(MAALT[nøgle],stil); continue
    if tg==0: tf=0
    ydre=[tuple(q) for q in f.exterior.coords[:-1]]
    if tg==1:
        w,rs=rekt(f); da=sum((q[2]-q[0])*(q[3]-q[1]) for q in rs)
        if rs and da>.9*a and (da<1.12*a):
            x0,y0,x1,y1=rs[0]; s0=min(x1-x0,y1-y0)
            for k,(a0,b0,a1,b1) in enumerate(rs):
                W_,L_=a1-a0,b1-b0; lav_=min(W_,L_)<3 and k>0; m=s0/2
                if k and not lav_: # vinkler går ind under hovedtaget
                    if abs(a1-x0)<.8 and b1>y0 and b0<y1: a1+=min(m,x1-x0)
                    elif abs(a0-x1)<.8 and b1>y0 and b0<y1: a0-=min(m,x1-x0)
                    elif abs(b1-y0)<.8 and a1>x0 and a0<x1: b1+=min(m,y1-y0)
                    elif abs(b0-y1)<.8 and a1>x0 and a0<x1: b0-=min(m,y1-y0)
                W_,L_=a1-a0,b1-b0; K=[(a0,b0),(a1,b0),(a1,b1),(a0,b1)]; K=K if W_>=L_ else K[1:]+K[:1]; K=[(x*math.cos(w)-y*math.sin(w),x*math.sin(w)+y*math.cos(w)) for x,y in K]; b_=min(W_,L_)
                del_(K,stil,0 if lav_ else 1,ev if not lav_ else min(ev,2.6),0 if lav_ else min(rej,b_*.62) if stil!=4 else min(rej,b_*.8),mur,0 if lav_ else tf)
            if stil==4: # tårn i vestenden
                x0,y0,x1,y1=rs[0]; lx=x1-x0>=y1-y0; b_=min(x1-x0,y1-y0); t_=min(b_*.62,9); ender=[(x0-t_*.2,(y0+y1)/2),(x1+t_*.2,(y0+y1)/2)] if lx else [((x0+x1)/2,y0-t_*.2),((x0+x1)/2,y1+t_*.2)]; R=lambda x,y:(x*math.cos(w)-y*math.sin(w),x*math.sin(w)+y*math.cos(w)); q=min(ender,key=lambda p:R(*p)[0])
                del_([R(q[0]+i*t_/2,q[1]+j*t_/2) for i,j in((-1,-1),(1,-1),(1,1),(-1,1))],4,3,24 if a>400 else 11,14 if a>400 else 6,mur,8)
            continue
        if stil in(1,3) and mitre(ydre if Polygon(ydre).exterior.is_ccw else ydre[::-1],2.2) and a>80: tg,rej=2,2.6
        else: tg,rej,tf=0,0,0
    if len(ydre)>200: ydre=[tuple(q) for q in f.simplify(1).exterior.coords[:-1]]
    if len(ydre)<3 or len(ydre)>250: continue
    del_(ydre,stil,tg,ev,rej,mur,tf)
for nøgle,m in MAALT.items(): # huse, der mangler på OpenStreetMap
    if nøgle.startswith('ny'): maalte(m,0)
assert len(PAL)<=224,'for mange farver'
ud['HUSE']=dict(pal=PAL,form=FORM,blind=BLIND,sol=enc(np.array(solc,'<u2')) if solc else 0,n=len(bh),h=enc(np.array(bh,'u1').T),s=enc(np.array(bs,'<u2')),c=enc(np.array(bc,'<i2').reshape(-1,2).T)); P0('huse',len(bh),dict(st_),{k:len(v)//1024 for k,v in ud['HUSE'].items() if isinstance(v,str)})
BT=STRtree(BP)

# ---------- træer ----------
Z=np.load(RAA+'kroner.npz'); C0=Z['A']; N=65536; SP=int(Z['spring']); cx0,cy0=int(Z['x0']),int(Z['y0'])
def lx(i,j): lo=(i+.5+cx0)/N/512*360-180; la=np.degrees(np.arctan(np.sinh(np.pi*(1-2*(j+.5+cy0)/N/512)))); return (lo-LO0)*KX,(la-LA0)*KY
RK=(len(C0)-1)*SP+1; STR=1200; KANT=40
def strimmel(a): # rækkerne imellem regnes ud, og toppen af hver krone findes. Strimler holder hukommelsen nede
    r0,r1=max(0,a-KANT),min(RK,a+STR+KANT); jj=np.arange(r0,r1); kj=np.minimum(jj//SP,len(C0)-2); wj=((jj-kj*SP)/SP)[:,None].astype(np.float32); C=gaussian_filter(C0[kj]*(1-wj)+C0[kj+1]*wj,1.3); ud=[]
    for lo,hi,win,v in((3,6,7.5,5.2),(6,10,9,5.2),(10,15,12,7),(15,60,14,7.8)): # v: afstand mellem kroner, prøvet af mod alle rækker
        n=int(v/.67)|1; j,i=np.nonzero((C>=lo)&(C<hi)&(C==maximum_filter(C,n))); k=(j+r0>=a)&(j+r0<a+STR); j,i=j[k],i[k]; x,y=lx(i,j+r0); ud.append(np.c_[x,y,C[j,i]*1.06+.4,np.full(len(x),win*.36)])
    return np.concatenate(ud)
with ThreadPoolExecutor(4) as ex: TR=np.concatenate(list(ex.map(strimmel,range(0,RK,STR))))
k=(TR[:,0]>X0+5)&(TR[:,0]<X1-5)&(TR[:,1]>Y0+5)&(TR[:,1]<Y1-5); TR=TR[k]; P0('kroner fundet',len(TR))
# målt jord (data/jord/*.json.gz): træer, hække og faste flader efter luftfoto afløser skønnene inden for dækningen
MJ=[json.load(gzip.open(f'{HER}/jord/{fn}.json.gz')) for fn in CF.get('maalt_jord',[])]; HV=STRtree([p for p,_ in VP])
TR=np.c_[TR,np.full((len(TR),2),255.)]; LAG={}; LOV=[]; from shapely import points,prepare,shortest_line,get_coordinates   # felt 5 og 6: farve og art efter luftfotoet, 255 = ikke målt
for fn,m in zip(CF.get('maalt_jord',[]),MJ):
    if fn not in MVF: continue
    m['lag'],m['kanter'],g=vejflader.flader(MVF[fn],m['kanter'],m['felt'],P0); LAG[fn]=unary_union([g['fortov'].buffer(-.15),g['asfalt'].buffer(.3),g['vejgrus']]); prepare(LAG[fn])
for m in MJ:
    # traktorspor og græstotter ligner hække og buske fra luften: på marker og langt fra huse tæller kun det, der er stort nok
    mk=make_valid(unary_union([f for kl,f in A if kl==1])).buffer(-6); prepare(mk); fjern=lambda x,y:(contains_xy(mk,x,y),~np.isin(np.arange(len(x)),BT.query(points(x,y),predicate='dwithin',distance=38)[0]))
    t_=np.array(m['traeer'],float); im_,lv_=fjern(t_[:,0],t_[:,1]); st=len(t_); m['traeer']=[t for t,a_,b_ in zip(m['traeer'],im_,lv_) if not((a_ or b_) and (t[2]<3.4 or t[3]<1.6))]
    mid=np.array([LineString(np.array(h[3:]).reshape(-1,2)).interpolate(.5,normalized=True).coords[0] for h in m['haekke']]); im_,lv_=fjern(*mid.T); le=np.array([LineString(np.array(h[3:]).reshape(-1,2)).length for h in m['haekke']]); sh=len(le); bb=np.array([h[1] for h in m['haekke']]); m['haekke']=[h for h,k in zip(m['haekke'],~im_&~(lv_&((le<18)|(bb<.95)))) if k]; P0('uden for haverne fjernet: buske',st-len(m['traeer']),'hække',sh-len(m['haekke']))
    # korte stumper, der hverken støder op til en anden hæk, et hus eller en vej, er buske
    hl=[LineString(np.array(h[3:]).reshape(-1,2)) for h in m['haekke']]; ht=STRtree(hl); nytr,nyh=[],[]; vk_=LAG.get(fn_:=CF['maalt_jord'][MJ.index(m)])
    for i,(h,l) in enumerate(zip(m['haekke'],hl)):
        e=[Point(l.coords[0]),Point(l.coords[-1])]
        if l.length>=11 or any(any(j!=i for j in ht.query(p,predicate='dwithin',distance=2.2)) or len(BT.query(p,predicate='dwithin',distance=2)) or (vk_ is not None and vk_.distance(p)<1.6) for p in e): nyh.append(h); continue
        for k,q in enumerate(np.arange(.7,l.length,1.7)): p=l.interpolate(q); r=.7+.5*((i*7+k*3)%5)/5; nytr.append([round(p.x,1),round(p.y,1),round(1+1.2*r,1),round(r,1),h[0],6 if (i+k)%2 else 7])
    P0('løse stumper lavet til buske',len(m['haekke'])-len(nyh)); m['haekke']=nyh; m['traeer']+=nytr
    dk=make_valid(unary_union([Polygon(p) for p in m['daekning']])); TR=np.concatenate([TR[~contains_xy(dk,TR[:,0],TR[:,1])],np.array([[*t[:4],t[4]+len(LOV),t[5]] for t in m['traeer']],float).reshape(-1,6)]); m['lov0']=len(LOV); LOV+=m.get('farver',[])
for g in LAG.values(): TR=TR[~contains_xy(g,TR[:,0],TR[:,1])]   # ingen stammer på kørebane og fortov
PT=[Point(*p) for p in TR[:,:2]]; ud_=np.zeros(len(TR),bool)
for T in(KT,BT,STRtree([p for p,_ in VP])): a_,_=T.query(PT,predicate='within'); ud_[a_]=True
TR=TR[~ud_]; TR=TR[np.lexsort((TR[:,1]//250,TR[:,0]//250))]
ud['TRAE']=dict(n=len(TR),d=enc(np.concatenate([np.round((TR[:,0]-X0)*Q).astype('<u2').view('u1'),np.round((TR[:,1]-Y0)*Q).astype('<u2').view('u1'),np.clip(np.round(TR[:,2]*6),0,255).astype('u1'),np.clip(np.round(TR[:,3]*10),0,255).astype('u1'),TR[:,5].astype('u1'),TR[:,4].astype('u1')]))); ud['LOV']=LOV; P0('træer',len(TR),len(ud['TRAE']['d'])//1024,'KB')

JO=[]
for fn,m in zip(CF.get('maalt_jord',[]),MJ):
    x0,y0,br=m['felt']; HK=[]; gr=None
    if fn in LAG: e=[np.array(r.coords) for g in dele(LAG[fn]) for r in (g.exterior,*g.interiors)]; gr=STRtree([LineString(c[i:i+9]) for c in e for i in range(0,len(c)-1,8)])
    for c,b,hh,*p in m['haekke']:   # hække flyttes ud til kanten af fortovet, og de stopper ved huse og vand
        _,q,_,_=vejflader.langs(np.array(p,float).reshape(-1,2),1.5); vaek=np.zeros(len(q),bool); PT=[Point(*v) for v in q]
        for T in(BT,HV): a_,_=T.query(PT,predicate='within'); vaek[a_]=True
        if gr is not None:
            fast=vaek.copy()
            i,j=gr.query_nearest(PT,max_distance=4,all_matches=False); ind=contains_xy(LAG[fn],q[:,0],q[:,1]); vaek[ind]=True
            for i_,j_ in zip(i,j):
                n_=np.array(gr.geometries[j_].interpolate(gr.geometries[j_].project(PT[i_])).coords[0]); d=n_-q[i_]; l=float(np.hypot(*d)); sd=-l if ind[i_] else l; mgl=b/2+.12-sd
                if mgl<=0: continue
                if mgl>2.2 or l<1e-6: vaek[i_]=True; continue
                q[i_]+=d/l*(mgl if ind[i_] else -mgl); vaek[i_]=fast[i_]
        k=0
        while k<len(q):
            if vaek[k]: k+=1; continue
            e=k
            while e+1<len(q) and not vaek[e+1] and np.hypot(*(q[e+1]-q[e]))<3: e+=1
            if e>k:
                l=LineString(q[k:e+1]).simplify(.12)
                if l.length>2.2: v=np.array(l.coords)[:250]; HK.append((c+m.get('lov0',0),b,hh,v))
            k=e+1
    def pak(kanter,vand=0):   # ringe pr. felt på 125 m: felter, antal punkter og punkter som forskelle i 1/20 m
        ce,ln,ko=[],[],[]
        for k,lo in kanter.items():
            i,j=map(int,k.split('_')); a0,b0=x0+i*125,y0+j*125; n=0
            for l in lo:
                q=np.array(l)
                if vand and any(contains_xy(VP[t][0],q[:,0],q[:,1]).all() for t in HV.query(box(*q.min(0),*q.max(0)))): continue
                g=[q] # stykker, der rager ud over feltet, skæres til ved kanten
                if vand and (q[:,0].min()<a0 or q[:,1].min()<b0 or q[:,0].max()>a0+125 or q[:,1].max()>b0+125):
                    g=Polygon(q); g=(g if g.is_valid else g.buffer(0)).intersection(box(a0,b0,a0+125,b0+125)); g=[np.array(e.exterior.coords)[:-1] for e in getattr(g,'geoms',[g]) if e.geom_type=='Polygon' and e.area>.2]
                for q in g: q=np.round((q-(a0,b0))*20).astype(int); ln.append(len(q)); ko.append(np.diff(q,axis=0,prepend=0)); n+=1
            if n: ce+=[i,j,n]
        return dict(ce=enc(np.array(ce,'<u2')),ln=enc(np.array(ln,'<u2')),ko=enc((np.concatenate(ko) if ko else np.zeros((0,2))).T.astype('<i2')))
    JO.append(dict(navn=fn,felt=m['felt'],fliser=m['fliser'],daek=m['daekning'],**pak(m['kanter'],1),lag={k:pak(v) for k,v in m.get('lag',{}).items()},hn=enc(np.array([[len(v),c,round(b*100),round(hh*80)] for c,b,hh,v in HK],float).clip(0,255).astype('u1').T),
        hp=enc(np.diff(np.round((np.concatenate([v for *_,v in HK])-(x0,y0))*20).astype('i4'),axis=0,prepend=0).astype('<i2').T))); P0('målt jord',fn,'hække',len(HK),round(sum(LineString(v).length for *_,v in HK)/1000,1),'km',{k:len(v)//1024 for k,v in JO[-1].items() if isinstance(v,str)},{k:sum(len(x) for x in v.values())//1024 for k,v in JO[-1]['lag'].items()},'KB')
ud['JORD']=JO
# baner: sport, belægning, midte, retning, længde, bredde
SP={'soccer':1,'tennis':2,'basketball':3,'handball':4}; BA=[]
for e in L:
    if tag(e,'leisure')!='pitch' or tag(e,'sport') not in SP: continue
    f=flade(e)
    if f is None or f.area<120 or not VIS.contains(f): continue
    r=f.minimum_rotated_rectangle
    if r.geom_type!='Polygon' or f.area<.86*r.area: continue
    c=np.array(r.exterior.coords); u,v=c[1]-c[0],c[2]-c[1]; u,v=(u,v) if np.hypot(*u)>=np.hypot(*v) else (v,u); su=tag(e,'surface') or ''; BA.append([SP[tag(e,'sport')],1 if 'artificial' in su else 2 if su=='clay' else 0,*(round(float(q),3) for q in(*r.centroid.coords[0],math.atan2(u[1],u[0]),np.hypot(*u),np.hypot(*v)))])
ud['BANER']=BA; P0('baner',len(BA))

# ---------- steder til søgning og skilte ----------
sted={}; SKIP=re.compile('|'.join(map(re.escape,CF.get('skjul_navne',[]))) or '(?!)')
for e in B+L+V:
    n=tag(e,'name')
    if not n or tag(e,'highway','waterway','railway') or SKIP.search(n) or 'geometry' not in e and e['type']!='relation': continue
    f=flade(e)
    if f is None or f.is_empty or not VIS.contains(f.centroid) or n in sted: continue
    c=f.representative_point(); sted[n]=(n,round(c.x),round(c.y),0 if tag(e,'building') else 1 if tag(e,'natural')=='water' else 2,round(math.sqrt(f.area)))
ud['STED']=sorted(sted.values(),key=lambda s:-s[4]); ud['NAVNE']=navne; ud['RAMME']=[X0,X1,Y0,Y1,ST,Q]; ud['MIDTE']=CF['midte']; ud['NAVN']=CF['navn']; ud['SKEL']=int(os.path.exists(f'{HER}/../side/{BY}-skel.json')); P0('steder',len(sted),'vejnavne',len(navne))
json.dump(ud,open(UD,'w'),ensure_ascii=False,separators=(',',':')); P0('i alt KB',os.path.getsize(UD)//1024); print('største steder:',', '.join(s[0] for s in ud['STED'][:40]))
