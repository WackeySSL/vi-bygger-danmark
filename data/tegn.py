# Tegner veje, stier, hække, indkørsler og haver med lige linjer. Kør: python tegn.py horsens stensballe
# Først skal hent_geo.py hente de opmålte streger, og orto.py et skarpt luftfoto. Med 'belaegning' til sidst laves kun trin 4 om, og med 'vejnet' kun trin 2.
# 1. Luftfotoet deles i fast (asfalt, fliser, grus) og grønt. Det kan man se på det infrarøde lys, som planter kaster tilbage.
# 2. Vejene: de opmålte vejkanter lukkes til flader, og hver flade bliver til kørebane, fortov eller sti.
# 3. Hækkene: langs hvert skel ser scriptet efter, om der står en hæk. Den bliver én lige streg i skellet. Hække inde i haverne findes på billedet.
# 4. Resten af de faste flader bliver til indkørsler, terrasser og pladser. Kanterne drejes, så de følger huset eller vejen, og hjørnerne skæres skarpt.
# 5. Græssets farve på marker og enge kommer fra billedet, uden træer og skygger.
# Resultatet ligger i jord/<område>.json.gz, veje/<område>.json og ../side/jord/, og byg.py samler det til kortet.
import sys,os,json,gzip,math,time,collections
import skaerm
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image,ImageDraw
from scipy.ndimage import gaussian_filter as gf,uniform_filter1d as u1,uniform_filter,map_coordinates as mc,binary_opening,binary_closing,binary_dilation,label,distance_transform_edt,find_objects
from contourpy import contour_generator
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,polygonize
from shapely import make_valid,STRtree,affinity,clip_by_rect
HER=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HER); import vejflader,former
BY,OMR=sys.argv[1:3]; CF=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); RAA=f'{HER}/raa/{BY}/'; JORD=f'{HER}/jord/{OMR}.json.gz'; VEJE=f'{HER}/veje/{OMR}.json'
KX=111320*math.cos(math.radians(CF['midte'][0]))*1.0023; KY=111340; ST=.2; FL=250; PX=int(FL/ST); MASK=RAA+'orto/klasser.npy'
import felter; JO=json.load(gzip.open(JORD)); JO['daekning'],JO['fliser']=felter.daekket(JO,HER,OMR); X0,Y0,BR=JO['felt']; NF=int(BR/FL); FELTER=[(i,j) for j in range(NF) for i in range(NF)]; VD=json.load(open(VEJE,encoding='utf8'))
dele=lambda g,m=.5:[e for e in (g.geoms if hasattr(g,'geoms') else [g]) if e.geom_type=='Polygon' and e.area>m]
drej=lambda t:(t+math.pi/4)%(math.pi/2)-math.pi/4   # vinkel til nærmeste retning på langs eller tværs

# ---------- huse og retninger ----------
GEO=None
def geo_(navn):   # alt, hvad hent_geo.py har hentet af en slags
    global GEO
    if GEO is None: GEO=json.load(gzip.open(RAA+'geo.json.gz','rt')) if os.path.exists(RAA+'geo.json.gz') else {}
    return GEO.get(navn,[])
def _huse():
    if (GD:=geo_('bygning')):   # statens opmålte omrids, når de er hentet
        ud=[Polygon(*(lambda q:(q[0],q[1:]))([list(zip(v[::2],v[1::2])) for v in r])).buffer(0) for r in GD if X0-60<r[0][0]<X0+BR+60 and Y0-60<r[0][1]<Y0+BR+60]; return [e for g in ud for e in dele(g,4)]
    xy=lambda q:((q['lon']-CF['midte'][1])*KX,(q['lat']-CF['midte'][0])*KY); ud={}
    for e in json.load(gzip.open(RAA+'byg.json.gz'))['elements']+json.load(gzip.open(RAA+'rel.json.gz'))['elements']:
        if not e.get('tags',{}).get('building'): continue
        if e['type']=='way': r=[[xy(q) for q in e.get('geometry',[]) if q]]
        else: r=[list(p.exterior.coords) for p in polygonize(unary_union([LineString([xy(q) for q in m['geometry'] if q]) for m in e.get('members',[]) if m.get('role')!='inner' and len(m.get('geometry',[]))>1]))]
        g=unary_union([make_valid(Polygon(p)) for p in r if len(p)>3]); c=g.centroid
        if not g.is_empty and X0-60<c.x<X0+BR+60 and Y0-60<c.y<Y0+BR+60: ud[('r' if e['type']!='way' else '')+str(e['id'])]=g
    f=f'{HER}/huse/{OMR}.json'
    for k,h in (json.load(open(f,encoding='utf8'))['huse'] if os.path.exists(f) else {}).items():   # målte huse: grundplanen, som kortet viser den
        d=[make_valid(Polygon(np.array(p['p']).reshape(-1,2)/10)) for p in h['dele'] if len(p.get('p',[]))>5]
        if d: ud[k]=unary_union([*d,*([ud[k]] if k in ud else [])])
    return [e for g in ud.values() for e in dele(g,4)]
HUSE=_huse(); HT=STRtree(HUSE); HC=np.array([h.centroid.coords[0] for h in HUSE])
def _retninger():
    ud=[]
    for h in HUSE: p=np.array(h.exterior.coords); d=np.diff(p,axis=0); k=np.hypot(*d.T).argmax(); ud.append((*HC[len(ud)],math.atan2(d[k,1],d[k,0])%(math.pi/2)))
    for v in VD['veje']:
        for a,b in zip(np.array(v['linje']),np.array(v['linje'][1:])):
            l=np.hypot(*(b-a)); ud+=[(*(a+(b-a)*min(1,(t+min(6,l/2))/max(l,.1))),math.atan2(*(b-a)[::-1])%(math.pi/2)) for t in np.arange(0,l,12)]
    return np.array(ud)
AKS=_retninger()
def akse(x,y): d=np.hypot(AKS[:,0]-x,AKS[:,1]-y); k=d.argmin(); return float(AKS[k,2]) if d[k]<45 else None
def raster(g,x0,y0,W,st=ST):
    n=int(round(W/st)); im=Image.new('L',(n,n)); d=ImageDraw.Draw(im); f=lambda r:[((p[0]-x0)/st,(p[1]-y0)/st) for p in r.coords]
    for e in sorted(dele(g),key=lambda e:-e.area): d.polygon(f(e.exterior),fill=1); [d.polygon(f(q),fill=0) for q in e.interiors]
    return np.asarray(im)>0
husraster=lambda x0,y0,W,st=ST:raster(unary_union([HUSE[k] for k in HT.query(box(x0,y0,x0+W,y0+W))]) if len(HUSE) else Polygon(),x0,y0,W,st)

# ---------- luftfoto ----------
def hent(x0,y0,x1,y1):   # rød, grøn, blå, infrarød; række 0 er mod syd
    n,m=int(round((x1-x0)/ST)),int(round((y1-y0)/ST)); ud=np.zeros((m,n,4),np.uint8); a0,b0=int(round((x0-X0)/ST)),int(round((y0-Y0)/ST))
    for j in range(b0//PX,(b0+m-1)//PX+1):
        for i in range(a0//PX,(a0+n-1)//PX+1):
            f=f'{RAA}orto/{OMR}_{i}_{j}.npy'
            if not os.path.exists(f): continue
            q=np.load(f,mmap_mode='r'); u0,u9,v0,v9=max(a0,i*PX),min(a0+n,(i+1)*PX),max(b0,j*PX),min(b0+m,(j+1)*PX); ud[v0-b0:v9-b0,u0-a0:u9-a0]=q[v0-j*PX:v9-j*PX,u0-i*PX:u9-i*PX]
    return ud
def billede(x0,y0,x1,y1,s=.8): f=np.stack([gf(hent(x0,y0,x1,y1)[...,c].astype(np.float32),s) for c in range(4)],-1); return f,(f[...,3]-f[...,0])/(f[...,3]+f[...,0]+8),f[...,:3].mean(-1)
FAST,HUS,SKYGGE,PLANTE=1,2,4,8
def klasser(ij):   # skygge får den klasse, der ligger lige ved siden af
    x0,y0=X0+ij[0]*FL-12,Y0+ij[1]*FL-12; W=FL+24; f,nd,L=billede(x0,y0,x0+W,y0+W); hus=husraster(x0,y0,W); hu=binary_dilation(hus,iterations=2); sk=(L<74)&(nd<.1); fast=(nd<-.045)&~sk&~hu; groen=(nd>=-.045)&~sk&~hu
    k=np.where(sk|hu,distance_transform_edt(~fast)<distance_transform_edt(~groen),fast)&~hus; u=k*FAST+hus*HUS+(sk&~hus)*SKYGGE+((nd>.135)&~hus)*PLANTE; return ij,u[60:-60,60:-60].astype(np.uint8)
KL=None
def klas(x0,y0,W):
    global KL
    if KL is None: KL=np.load(MASK,mmap_mode='r')
    n=int(round(W/ST)); a,b=int(round((x0-X0)/ST)),int(round((y0-Y0)/ST)); ud=np.zeros((n,n),np.uint8); m=KL.shape[0]; u0,u9,v0,v9=max(a,0),min(a+n,m),max(b,0),min(b+n,m)
    if u9>u0 and v9>v0: ud[v0-b:v9-b,u0-a:u9-a]=KL[v0:v9,u0:u9]
    return ud

# ---------- fra raster til flader med lige kanter ----------
def omrids(m,x0,y0):
    ud=Polygon(); L=[np.array(l) for l in contour_generator(x0+(np.arange(-1,m.shape[1]+1)+.5)*ST,y0+(np.arange(-1,m.shape[0]+1)+.5)*ST,np.pad(m.astype(np.float32),1)).lines(.5)]
    for q in sorted((make_valid(Polygon(l)) for l in L if len(l)>4),key=lambda q:-q.area): ud=ud.symmetric_difference(q) if q.area>.3 else ud
    return ud
def ring_lige(c,ax,tol):   # kanter, der næsten følger huset, drejes helt ind; hjørnet er dér, hvor to kanter skærer hinanden
    p=np.array(LineString(np.r_[c,c[:1]]).simplify(tol).coords)[:-1]
    if len(p)<4: return p if len(p)==3 else None
    p=np.roll(p,-int(np.hypot(*(np.roll(p,-1,0)-p).T).argmax()),0); E=[]
    for a,b in zip(p,np.roll(p,-1,0)):
        l=float(np.hypot(*(b-a)))
        if l<.05: continue
        t=math.atan2(*(b-a)[::-1])
        if ax is not None and abs(drej(t-ax))<math.radians(17 if l<8 else 9): t-=drej(t-ax)
        E.append([(a+b)/2,t,l])
    igen=True
    while igen and len(E)>4:
        igen=False
        for i in range(len(E)):
            j=(i+1)%len(E); (m,t,l),(n,s,k)=E[i],E[j]
            if abs((t-s+math.pi)%(2*math.pi)-math.pi)<math.radians(4) and abs((n-m)@np.array([-math.sin(t),math.cos(t)]))<.7: E[i]=[(m*l+n*k)/(l+k),t if l>k else s,l+k]; E.pop(j); igen=True; break
            if l<.7 and abs((E[i-1][1]-s+math.pi/2)%math.pi-math.pi/2)>math.radians(25): E.pop(i); igen=True; break
    ud=[]
    for i in range(len(E)):
        (m,t,l),(n,s,k)=E[i],E[(i+1)%len(E)]; a,b=np.array([math.cos(t),math.sin(t)]),np.array([math.cos(s),math.sin(s)]); D=a[0]*b[1]-a[1]*b[0]; e=(m+a*l/2+n-b*k/2)/2
        if abs(D)>math.sin(math.radians(12)):
            q=n-m; X=m+a*((q[0]*b[1]-q[1]*b[0])/D)
            if np.hypot(*(X-e))<2.2: ud.append(X); continue
        ud+=[m+a*((e-m)@a),n+b*((e-n)@b)]
    return np.array(ud) if len(ud)>2 else None
def lige(g,ax,tol=.45):
    def en(r):   # passer den rette udgave for dårligt, beholdes den forenklede
        e=Polygon(r); q=ring_lige(np.array(r.coords)[:-1],ax,tol); P=make_valid(Polygon(q)) if q is not None else None; return e.simplify(.35) if P is None or P.area<.4 or P.symmetric_difference(e).area>max(2.,.16*e.area+.12*e.length) else P
    ud=[]
    for e in dele(g): H=[en(q) for q in e.interiors if Polygon(q).area>2.5]; P=en(e.exterior); ud.append(P.difference(unary_union(H)) if H else P)
    return unary_union(ud) if ud else Polygon()

def med_skraa(q,e,ax):   # skrå kanter (langs et skævt skel fx) lægges tilbage i den retvinklede flade, så de ikke bliver til trapper. Resten af fladen forbliver retvinklet
    c=np.array(e.exterior.coords); v=np.diff(c,axis=0); l=np.hypot(*v.T); t=np.abs((np.arctan2(v[:,1],v[:,0])-ax+math.pi/4)%(math.pi/2)-math.pi/4); K=np.flatnonzero((l>=2.5)&(t>math.radians(20)))
    if l[K].sum()<4: return q
    b=unary_union([LineString([c[i],c[i+1]]).buffer(1.6,cap_style='flat') for i in K]); q=unary_union([q.difference(b),e.intersection(b)])
    r=q.buffer(.25,join_style='mitre').buffer(-.5,join_style='mitre').buffer(.25,join_style='mitre'); return r if not r.is_empty and abs(r.area-q.area)<.1*q.area+1 else q
def kantet(g,ax,kun=False):   # samme flade med lutter rette vinkler, som følger huset. Kun når den stadig passer: skrå og runde flader beholder deres form, eller tages ud med kun
    ud=[]
    for e in dele(g):
        n=former.net(former_drejet(e,-ax).simplify(.5),1.25) if ax is not None and e.area<600 and len(e.exterior.coords)<70 else None; q=None
        if n: xs,ys,M=n; q=unary_union([box(xs[i],ys[j],xs[i+1],ys[j+1]) for j,i in np.argwhere(M)]); q=former_drejet(q,ax)
        ud.append(med_skraa(q,e,ax) if q is not None and not q.is_empty and q.symmetric_difference(e).area<max(3.,.3*e.area) else Polygon() if kun and e.area<60 else e)
    return unary_union(ud) if ud else Polygon()
former_drejet=lambda g,v:affinity.rotate(g,v,origin=(0,0),use_radians=True)

# ---------- veje ----------
flade=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); streg=lambda g:[e for e in (g.geoms if hasattr(g,'geoms') else [g]) if e.geom_type=='LineString']; VEJ=('asfalt','vejgrus','fortov','sti','stigrus')
def geo(*navne):   # de opmålte streger i området
    R=box(X0-30,Y0-30,X0+BR+30,Y0+BR+30); return [e for n in navne for r in geo_(n) if len(r)>3 for l in [LineString(np.array(r).reshape(-1,2))] if l.intersects(R) for e in streg(l.intersection(R))]
def fast(e):   # hvor stor en del af fladen, der er asfalt eller fliser på billedet; er den skjult af træer, ved man det ikke
    e=e.intersection(box(X0,Y0,X0+BR,Y0+BR))
    if e.is_empty: return 0
    x0,y0,x1,y1=e.bounds; W=math.ceil(max(x1-x0,y1-y0)/2)*2+2; x0,y0=[round((v-1-o)/2)*2+o for v,o in((x0,X0),(y0,Y0))]; m=klas(x0,y0,W); r=raster(e,x0,y0,W); v=m[r]; v=v[(v&(PLANTE|HUS))==0]; return float((v&FAST).mean()) if len(v)>.25*r.sum() else .5
def vejnet(V):   # vejkanter, skel og husmure deler området i flader, og hver flade får sin slags
    N=unary_union(geo('vejkant')); L=streg(N); S=geo('skel','vejskel')+[h.exterior for h in HUSE]; tal=collections.Counter(p for l in L for p in(l.coords[0],l.coords[-1])); alle=streg(unary_union([N,*S])); T=STRtree(alle); luk=[]
    for l in L:   # en kant, der bare holder op, føres videre til den næste streg
        for a,b in((0,1),(-1,-2)):
            if tal[l.coords[a]]>1: continue
            p,q=np.array(l.coords[a]),np.array(l.coords[b]); u=(p-q)/max(np.hypot(*(p-q)),1e-6); P=Point(p); s=LineString([p+u*.02,p+u*6]); d=[P.distance(x) for x in(alle[i].intersection(s) for i in T.query(s)) if not x.is_empty]
            if d: luk.append(LineString([p,p+u*(min(d)+.02)])); continue
            c=min(((P.distance(alle[i]),i) for i in T.query(P.buffer(4)) if P.distance(alle[i])>.02),default=(9,0))
            if c[0]<4: x=np.array(alle[c[1]].interpolate(alle[c[1]].project(P)).coords[0]); luk.append(LineString([p,x+(x-p)*.01]))
    g=vejflader.lag(V); pl={k:dele(g[k],0) for k in VEJ}; PT={k:STRtree(v) for k,v in pl.items()}; kb=[l.buffer(.04) for l in(*L,*luk)]; KT=STRtree(kb); hus=unary_union(HUSE); I=[]; ud=collections.defaultdict(list)
    for e in polygonize(unary_union([N,*S,*luk,box(X0-30,Y0-30,X0+BR+30,Y0+BR+30).exterior])):
        if e.area<.2: continue
        b=2*e.area/e.length; vk=sum(e.boundary.intersection(kb[i]).length for i in KT.query(e))/e.length if e.area<2e5 else 0   # bredden, og hvor meget af kanten der er vejkant
        if vk>=.05 or e.area<=400: I.append((e,vk,b,{k:sum(pl[k][i].intersection(e).area for i in PT[k].query(e))/e.area for k in pl}))
    vej=lambda o:o['asfalt']+o['vejgrus']>.5; vb=unary_union([e for e,vk,b,o in I if vej(o) and not hus.contains(e.representative_point())]).buffer(.05)
    ML=[LineString(v['linje']) for v in V if 'asfalt' in v]; MT=STRtree(ML); baand=[]   # vejenes midterlinjer
    for e,vk,b,o in I:
        if b<.25: k='smal'
        elif HT.query(e.representative_point(),predicate='within').size: continue
        elif vej(o) and vk>.9 and .5<b<4.2 and e.length>16 and not any(ML[i].intersects(e) for i in MT.query(e)):   # kantsten på begge sider og ingen vej i midten: cykelsti eller fortov langs kørebanen. En grøn ø (midten af en rundkørsel) er ikke belægning
            if fast(e)<.5: continue
            k='fortov' if b<3.5 else 'sti'
        elif vej(o): k='vejgrus' if o['vejgrus']>o['asfalt'] else 'asfalt'
        elif vk>.6 and b>4.2 and o['asfalt']>.2 and sum(ML[i].intersection(e).length for i in MT.query(e))>.3*e.length/2 and fast(e)>.6: k='asfalt'   # opmålte kanter på begge sider og en vej på langs i midten: det er kørebanen, også når midterlinjen ligger skævt, og fladen er stor
        elif o['sti']+o['stigrus']>.4 and vk>.3: k='stigrus' if o['stigrus']>o['sti'] else 'sti'
        elif b<3.5 and vk>.1 and (o['fortov']>.35 or (e.boundary.intersection(vb).length>.25*e.length and fast(e)>.6)): k='fortov'   # en stribe langs vejen; er den grøn, er det rabat
        elif b<4.2 and e.length>6 and (vk>.6 or (vk>.3 and fast(e)>.55)): k='sti'
        elif vk<.6 and vk>.4 and b>=3 and e.length>40*b and fast(e)>.45: baand.append(e); continue   # et langt bånd med kantsten på den ene side: fortov og rabat langs en vej
        elif vk>.3 and e.area<8000 and b>=3 and fast(e)>.62: k='asfalt'   # parkering
        else: continue
        ud[k].append(e)
    kv=unary_union([vb,*ud['asfalt'],*ud['fortov'],*ud['sti']]).buffer(.05)
    for e in baand:   # fortovet får én bredde hele vejen: så langt ud fra kanten, som der er belægning på billedet
        if e.boundary.intersection(kv).length<.25*e.length:
            if fast(e)>.62 and e.area<8000: ud['asfalt'].append(e)
            continue
        w=0.; x0,y0,x1,y1=e.bounds; kn=clip_by_rect(kv,x0-9,y0-9,x1+9,y1+9)
        while w<4 and (z:=e.intersection(kn.buffer(w+.5)).difference(kn.buffer(w))).area>.1*e.length/2 and fast(z)>.6: w+=.5
        if w>=1: ud['fortov'].append(unary_union([q for q in dele(e.intersection(kn.buffer(w,join_style='mitre')),1)]))
    smal=unary_union(ud['smal']); har=Polygon(); net={}
    for k in VEJ: e=unary_union(ud[k]); e=unary_union([e,smal.intersection(e.buffer(.3))]).buffer(.15,join_style='mitre').buffer(-.15,join_style='mitre').difference(har); net[k]=e; har=unary_union([har,e])
    bred,naer,mer=har.buffer(2.5),har.buffer(.6),har
    for k in VEJ:   # det, der ikke er målt op, tegnes ud fra vejens midterlinje
        r=g[k].difference(mer).buffer(-.5,join_style='mitre').buffer(.5,join_style='mitre'); r=unary_union([e for e in dele(r) if e.difference(bred).area>max(25,.35*e.area) and e.boundary.intersection(naer).length<.3*e.length and fast(e)>.45]).difference(hus); net[k]=unary_union([net[k],r]); mer=unary_union([mer,r])
    return net
def nye_veje(V):   # veje fra OpenStreetMap, der rører området, men mangler i vejfilen. Bredden måles af ret_veje()
    std=dict(motorway=9,trunk=9,primary=9,secondary=8.4,tertiary=7.4,unclassified=5.6,residential=6,living_street=5.4); sti=dict(cycleway=2.4,footway=1.9,path=1.7,track=2.8,steps=1.8); har={v['id'] for v in V}; R=box(X0,Y0,X0+BR,Y0+BR); ud=[]
    K=unary_union(geo('vejkant')); F=[e for e in polygonize(unary_union([K,R.exterior]))]; FT=STRtree(F)
    for e in json.load(gzip.open(RAA+'land.json.gz'))['elements']:
        t=e.get('tags',{}); h=t.get('highway')
        if e['type']!='way' or e['id'] in har or h not in std and h not in sti or t.get('area')=='yes' or t.get('tunnel','no')!='no': continue
        p=[[round((q['lon']-CF['midte'][1])*KX,2),round((q['lat']-CF['midte'][0])*KY,2)] for q in e.get('geometry',[]) if q]
        if len(p)<2 or LineString(p).intersection(R).length<12: continue
        v=dict(id=e['id'],type=h)
        if t.get('name'): v['navn']=t['name']
        if h in std: l=LineString(p); b=[(l.intersection(F[i]).length,2*F[i].area/F[i].length) for i in FT.query(l,predicate='intersects')]; b=max((q for q in b if 4<q[1]<18),default=(0,std[h])); v['asfalt']=round(b[1] if b[0]>20 else std[h],1)
        else: v['bredde']=sti[h]
        if t.get('surface') in('gravel','fine_gravel','compacted','unpaved','ground','dirt','grass'): v['belaegning']='grus'
        v['linje']=p; ud.append(v)
    return ud
def ret_veje(net):   # midterlinjerne lægges midt mellem de rigtige kanter. De bruges til striber, lygter og biler
    V=json.loads(json.dumps(VD['veje'])); ny=collections.defaultdict(list); flyt=[]; vaek=0; K={}
    for s,k in((0,('asfalt','vejgrus')),(1,('sti','stigrus'))): K[s]=[LineString(p) for e in dele(unary_union([net[q] for q in k]),0) for l in(e.exterior,*e.interiors) for p in zip(l.coords,l.coords[1:])]
    T={s:STRtree(k) for s,k in K.items()}; A={s:np.array([l.coords for l in k]) for s,k in K.items()}
    for v in V:
        sti=int(bool(v.get('bredde')))
        if not sti and 'asfalt' not in v: continue
        b=v['bredde'] if sti else max(vejflader.aendre(v['asfalt'])); p=np.array(v['linje'],float); s,q,no,L=vejflader.langs(p,2.); d=np.full((2,len(s)),np.nan)
        for e,sg in enumerate((1,-1)):
            r=b/2+3; i,j=T[sti].query([LineString([a,a+sg*r*n]) for a,n in zip(q,no)],predicate='intersects'); a,c=A[sti][j,0]-q[i],A[sti][j,1]-A[sti][j,0]; n=sg*no[i]; D=n[:,0]*c[:,1]-n[:,1]*c[:,0]; x=(a[:,0]*c[:,1]-a[:,1]*c[:,0])/np.where(np.abs(D)<1e-6,np.inf,D); m=np.full(len(s),np.inf); np.minimum.at(m,i,np.where(x>.2,x,np.inf)); d[e]=np.where(np.isfinite(m),m,np.nan)
        w=d.sum(0); W=float(np.nanmedian(w)) if np.isfinite(w).sum()>2 else np.nan; ok=np.abs(w-W)<1.5; dd=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]
        if np.isfinite(W) and sti: v['bredde']=round(float(np.clip(W,1.2,4.5)),1)
        elif np.isfinite(W): n=len(vejflader.aendre(v['asfalt'])); a=[round(float(np.median(z)),1) if len(z:=w[ok&(s>=L*k/n)&(s<=L*(k+1)/n)]) else round(W,1) for k in range(n)]; v['asfalt']=a if n>1 else a[0]
        for i,di in enumerate(dd):
            k=ok&(np.abs(s-di)<15); f=float(np.median((d[0]-d[1])[k]))/2 if k.sum()>2 else 0.; flyt.append(abs(f)); ny[tuple(v['linje'][i])].append(no[np.abs(s-di).argmin()]*np.clip(f,-2,2))
    for v in V: v['linje']=[[round(float(c),2) for c in np.array(p)+(np.mean(ny[tuple(p)],0) if tuple(p) in ny else 0)] for p in v['linje']]   # et punkt, flere veje deler, flyttes ens i dem alle
    for v in V:
        if 'asfalt' in v:   # en vej, der løber gennem et hus, er en indkørsel, der ligger forkert
            b=LineString(v['linje']).buffer(np.mean(vejflader.aendre(v['asfalt']))/2-.3,cap_style='flat'); o=sum(b.intersection(HUSE[k]).area for k in HT.query(b))
            if o>12 and o>.1*b.area: [v.pop(k,0) for k in('asfalt','fortov','striber')]; v['type']='service'; vaek+=1
    print('midterlinjer rettet ind, i snit',round(float(np.mean(flyt)),2),'m; gennem huse',vaek,flush=True); return V

# ---------- pladser, indkørsler og terrasser ----------
KOER=STI=None; SLAGS=['graa','lys','roed','jord']
def stof(f,L,ukendt):   # belægningens slags efter farven, jævnet så hver plet er et par meter
    rb,rg=f[...,0]-f[...,2],f[...,0]-f[...,1]; k=np.zeros(L.shape,np.uint8); k[(L>179)&(rb<13)]=1; k[(rg>9)&(rb>15)]=2; k[(rb>13)&(k!=2)&(L>112)]=3; vg=~ukendt&(L>100); s=np.stack([uniform_filter(((k==i)&vg).astype(np.float32),13) for i in range(4)]); s[0]+=.02; return s.argmax(0)
def private(ij):
    R=40.; x0,y0=X0+ij[0]*FL-R,Y0+ij[1]*FL-R; W=FL+2*R; m=klas(x0,y0,W); f,_,L=billede(x0,y0,x0+W,y0+W); b=box(x0,y0,x0+W,y0+W); r=raster(KOER.intersection(b),x0,y0,W)|raster(STI.intersection(b),x0,y0,W); hus=(m&HUS)>0; n=len(r); kv=lambda k:np.ones((k,k),bool)
    fj=distance_transform_edt(~hus)*ST; k=binary_opening(((m&FAST)>0)&~r&~hus&(fj<40),kv(5)); k|=binary_dilation(hus,iterations=3)&binary_dilation(k,iterations=4)&~hus; k=binary_closing(np.pad(k,6),kv(5))[6:-6,6:-6]&~r&~hus; lab,_=label(~k&~hus&~r); s=np.bincount(lab.ravel()); k|=(s[lab]<62)&(lab>0)
    lab,_=label(k); s=np.bincount(lab.ravel()); mt=stof(f,L,((m&SKYGGE)>0)|hus); naer=binary_dilation(r|hus,iterations=4); q0=int(R/ST); ud=[]
    for a,o in enumerate(find_objects(lab),1):
        if o is None or s[a]<125: continue
        z=lab[o]==a; v=np.argwhere(z)[0]; gj,gi=o[0].start+v[0],o[1].start+v[1]; kant=min(o[0].start,o[1].start)==0 or max(o[0].stop,o[1].stop)==n
        anden=not kant and not(q0<=gj<n-q0 and q0<=gi<n-q0)   # fladen hører til nabofeltet. Men når den for naboen går ud over kanten, klipper naboen den af, og så mangler stykket her
        if anden and not z[max(0,q0-o[0].start):max(0,n-q0-o[0].start),max(0,q0-o[1].start):max(0,n-q0-o[1].start)].any(): continue
        ar=s[a]*ST*ST; ma=np.bincount(mt[o][z],minlength=4); ho=int(ma.argmax()); af=fj[o][z].min(); ved=(naer[o]&z).any()
        nej=(not ved and (af>35 or ar<15)) or (ho==3 and (ar>400 or af>20))   # bar jord og langt fra huse: ikke belægning
        if nej and not(kant and ar<8000): continue
        p=tuple(slice(max(0,e.start-6),min(n,e.stop+6)) for e in o); z=lab[p]==a
        if ho==2 and (z&(fj[p]>2)).sum()*ST*ST<10: ho=0   # smal rød stribe ved muren er tagets kant
        z|=binary_dilation(z,iterations=3)&(r|hus)[p]; ox,oy=x0+p[1].start*ST,y0+p[0].start*ST; g=omrids(z,ox,oy)
        if g.is_empty: continue
        c=g.representative_point(); ax=akse(c.x,c.y); h=kantet(lige(g,ax),ax)
        if nej: h=h.intersection(box(x0+R,y0+R,x0+W-R,y0+W-R)); ud+=[('?',h)] if h.area>15 else []; continue   # fladen fortsætter i nabofeltet, og samlet() spørger det
        if anden: h=h.intersection(box(x0+R,y0+R,x0+W-R,y0+W-R)); ud+=[('!'+SLAGS[ho],h)] if h.area>3 else []; continue   # samlet() tager det med, hvis naboen ikke har det
        ud.append((SLAGS[ho],h)) if not kant else ud.append((SLAGS[ho],h:=h.intersection(box(x0+R,y0+R,x0+W-R,y0+W-R))))
        mi=12 if ar<400 else 40 if ar<1500 else 120
        for t in range(4):
            if t==ho or ma[t]*ST*ST<mi: continue
            lt,nt=label(binary_opening(z&(mt[p]==t)&((fj[p]>2)|(t!=2)),kv(11 if t==2 else 7))); sz=np.bincount(lt.ravel())
            for q in range(1,nt+1):
                if sz[q]*ST*ST>=mi and (gt:=kantet(lige(omrids(lt==q,ox,oy),ax,.55),ax,True).intersection(h)).area>.7*mi: ud.append((SLAGS[t],gt))
    return ud
def samlet(pr):   # hvert felt afgør for sig selv, om en flade er belægning eller bar jord. En flade, der går hen over feltets kant, skal have samme svar på begge sider, ellers ender den i en snorlige linje
    ja=[e for e in pr if e[0][0] not in '?!']; nej=[g for k,g in pr if k=='?']; T=STRtree([g for _,g in ja]); m=0
    for k,g in [e for e in pr if e[0][0]=='!']:
        r=g.difference(unary_union([ja[i][1] for i in T.query(g)])).buffer(-.3).buffer(.3)
        for e in dele(r,15): ja.append((k[1:],e.intersection(g))); m+=e.area; print('manglede ved feltets kant',[round(c) for c in e.centroid.coords[0]],round(e.area),'m2',k[1:],flush=True)
    T=STRtree([g for _,g in ja]); n=0
    for g in nej:
        L={}
        for i in T.query(g.buffer(.3)):
            l=g.buffer(.3).intersection(ja[i][1]).area/.3
            if l>=12: L[ja[i][0]]=L.get(ja[i][0],0)+l
        L.pop('jord',None)
        if L: ja.append((max(L,key=L.get),g)); n+=1; print('samlet hen over feltets kant',[round(c) for c in g.centroid.coords[0]],round(g.area),'m2',max(L,key=L.get),flush=True)
    return ja

# ---------- hække ----------
VN=24; TH=np.arange(VN)*math.pi/VN; vin=lambda a,b:abs((a-b+math.pi/2)%math.pi-math.pi/2)
def groent(x0,y0,x1,y1): a=hent(x0,y0,x1,y1).astype(np.float32); R,N=gf(a[...,0],.7),gf(a[...,3],.7); v=np.clip((N-R)/(N+R+8),-.05,.3); v[a[...,3]==0]=-.05; return v
def baand(v):   # bånd på 1-2 meter, der er grønnere end begge sider, i 24 retninger
    n=len(v); c=(n-1)/2; m=int(n*1.42)+2; h=(m-1)/2; q=np.arange(m)-h; O=np.zeros((VN,n,n),np.float32); jj,ii=np.mgrid[:n,:n]-c
    for k,t in enumerate(TH):
        cs,sn=math.cos(t),math.sin(t); U,W=np.meshgrid(q,q); l=u1(mc(v,[c+U*sn+W*cs,c+U*cs-W*sn],order=1,mode='constant',cval=-.05),13,axis=1); r=lambda o:np.roll(l,o,0); mid=(r(1)+2*l+r(-1))/4; e=-np.ones_like(l)
        for m_,o1,o2 in((mid,4,5),((mid*2+r(2)+r(-2))/4,6,7)): f=[np.maximum(r(s*o1),(r(s*o2)+r(s*o1))/2) for s in(-1,1)]; z=m_-.62*np.maximum(*f)-.38*np.minimum(*f); z[m_<.09]=-1; e=np.maximum(e,z)
        O[k]=mc(e,[h-ii*sn+jj*cs,h+ii*cs+jj*sn],order=1,mode='nearest')
    return O
def streger(ij):   # fra det stærkeste punkt og nedad: den bedste rette linje igennem punktet
    M,D=20.,.4; x0,y0=X0+ij[0]*FL-M,Y0+ij[1]*FL-M; W=FL+2*M; h=husraster(x0,y0,W,D); n=len(h)
    if not h.any(): return []
    v=groent(x0,y0,x0+W,y0+W).reshape(n,2,n,2).mean((1,3)); O=baand(np.where(h,-.05,v)); O[:,h]=0; ret=O.argmax(0); R=O.max(0); ud=[]; s=np.arange(-45,45.01,.5); c0=len(s)//2; dt=np.deg2rad(np.arange(-7,7.1,1.)); of=np.arange(-.8,.81,.2); k_=(abs(AKS[:,0]-x0-W/2)<W*.75)&(abs(AKS[:,1]-y0-W/2)<W*.75); AK=AKS[k_]; top=np.argsort(-R,axis=None)
    def ende(g): i=np.maximum.accumulate(np.where(g,np.arange(g.shape[-1]),0),-1); brud=(np.arange(g.shape[-1])-i)>5; e=np.where(brud.any(-1),brud.argmax(-1),g.shape[-1]-1); return np.take_along_axis(i,e[...,None],-1)[...,0]
    for k in top[R.ravel()[top]>.06]:
        a,b=divmod(int(k),n)
        if R[a,b]<=.06: continue
        px,py=(b+.5)*D,(a+.5)*D; A,F=np.meshgrid(TH[ret[a,b]]+dt,of,indexing='ij'); cs,sn=np.cos(A)[...,None],np.sin(A)[...,None]; X=px+cs*s-sn*F[...,None]; Y=py+sn*s+cs*F[...,None]; K=np.round((A%math.pi)/math.pi*VN).astype(int)%VN; r=O[np.broadcast_to(K[...,None],X.shape),np.clip(np.round(Y/D-.5).astype(int),0,n-1),np.clip(np.round(X/D-.5).astype(int),0,n-1)]; g=r>.03
        hi,lo=ende(g[...,c0:]),ende(g[...,c0::-1]); cu=np.cumsum(np.clip(r,-.02,.09)-.012,-1); sc=np.take_along_axis(cu,(c0+hi)[...,None],-1)[...,0]-np.take_along_axis(cu,(c0-lo)[...,None],-1)[...,0]; q=np.unravel_index(sc.argmax(),sc.shape); T,o=A[q],F[q]; l0,l1=s[c0-lo[q]],s[c0+hi[q]]
        cs,sn=math.cos(T),math.sin(T); cx,cy=px-sn*o,py+cs*o; e=np.array([cx+cs*l0,cy+sn*l0,cx+cs*l1,cy+sn*l1]); le=l1-l0
        u0,u9,w0,w9=[int(np.clip(z,0,n)) for z in(min(e[0],e[2])/D-4,max(e[0],e[2])/D+5,min(e[1],e[3])/D-4,max(e[1],e[3])/D+5)]; yy,xx=np.mgrid[w0:w9,u0:u9]; xx,yy=(xx+.5)*D-cx,(yy+.5)*D-cy; al,tv=xx*cs+yy*sn,np.abs(-xx*sn+yy*cs); R[w0:w9,u0:u9][(al>l0-.8)&(al<l1+.8)&(tv<1.1)&((vin(TH[ret[w0:w9,u0:u9]],T)<.5)|(tv<.45))]=0; R[a,b]=0
        if le<5: continue
        rr=r[q][c0-lo[q]:c0+hi[q]+1]; kv=float(np.clip(rr,0,.12).mean()); w=e+np.array([x0,y0,x0,y0]); mx,my=(w[0]+w[2])/2,(w[1]+w[3])/2; nr=np.hypot(AK[:,0]-mx,AK[:,1]-my)<32; af=float(np.abs(drej(AK[nr,2]-T)).min()) if nr.any() else 9.
        if (af>math.radians(9) and not(le>14 and kv>.075)) or kv<.05+.02*(le<9) or (rr>.03).mean()<.8 or not(0<=mx-x0-M<FL and 0<=my-y0-M<FL): continue
        ud.append((*w,kv))
    return ud
class Streg:
    def __init__(s,a,b,kv,w=1.2): s.a,s.b,s.kv,s.w,s.til=np.array(a,float),np.array(b,float),kv,w,[0,0]
    L=property(lambda s:float(np.hypot(*(s.b-s.a)))); u=property(lambda s:(s.b-s.a)/max(s.L,1e-6)); t=property(lambda s:math.atan2(*(s.b-s.a)[::-1])); n=property(lambda s:np.array([-s.u[1],s.u[0]]))
    def lok(s,p): d=np.asarray(p)-s.a; return d@s.u,d@s.n   # langs og på tværs
class Net:   # finder naboer hurtigt
    def __init__(s,G=()): s.d={}; [s.ind(k,g) for k,g in enumerate(G)]
    def ce(s,g,m): a,b=np.minimum(g.a,g.b)-m,np.maximum(g.a,g.b)+m; return [(i,j) for i in range(int(a[0]//20),int(b[0]//20)+1) for j in range(int(a[1]//20),int(b[1]//20)+1)]
    def ind(s,k,g): [s.d.setdefault(q,set()).add(k) for q in s.ce(g,0)]
    def her(s,g,m): return set().union(*(s.d.get(q,()) for q in s.ce(g,m)))
def uden_dobbelte(G):   # de bedste først; det, der løber oven i en bedre streg, skæres væk
    ud=[]; N=Net()
    for g in sorted(G,key=lambda g:-g.L**1.15*g.kv):
        s=np.arange(0,g.L+.01,.5); p=g.a+s[:,None]*g.u; fri=np.ones(len(s),bool)
        for k in N.her(g,2):
            if vin(ud[k].t,g.t)<=math.radians(17): l,t=ud[k].lok(p); fri&=~((np.abs(t)<2.)&(l>-1)&(l<ud[k].L+1))
        i=np.flatnonzero(np.diff(np.r_[0,fri.astype(int),0]))
        for a,b in zip(i[::2],i[1::2]-1):
            if s[b]-s[a]>=4.5 or fri.all(): ud.append(Streg(p[a],p[b],g.kv,g.w)); N.ind(len(ud)-1,ud[-1])
    return ud
def saml(G,m=3.):   # stykker på samme linje bliver til én hæk, når hullet er lille
    igen=True
    while igen:
        igen=False; N=Net(G); vaek=set()
        for k,g in sorted(enumerate(G),key=lambda v:-v[1].L):
            for j in N.her(g,m+1):
                h=G[j]
                if k in vaek or j==k or j in vaek or h.L>g.L or vin(h.t,g.t)>math.radians(6 if h.L<9 else 3.5): continue
                (l0,t0),(l1,t1)=g.lok(h.a),g.lok(h.b)
                if max(abs(t0),abs(t1))>.75 or min(l0,l1)>g.L+m or max(l0,l1)<-m: continue
                P=np.array([g.a,g.b,h.a,h.b]); w=np.array([g.L*g.kv]*2+[h.L*h.kv]*2); c=(P*w[:,None]).sum(0)/w.sum(); u=np.linalg.svd((P-c)*np.sqrt(w)[:,None])[2][0]; q=(P-c)@u; G[k]=g=Streg(c+u*q.min(),c+u*q.max(),(g.kv*g.L+h.kv*h.L)/(g.L+h.L)); vaek.add(j); igen=True
        G=[g for k,g in enumerate(G) if k not in vaek]
    return G
def maal(a):   # midte, bredde og ender målt i 0,2 m; None, hvis det kun er en græskant
    g=Streg(*a); kv=g.kv; x0,y0=np.floor(np.minimum(g.a,g.b)-6); x1,y1=np.ceil(np.maximum(g.a,g.b)+6); v=groent(x0,y0,x1,y1); pk=lambda im,p:mc(im,[(p[...,1]-y0)/ST-.5,(p[...,0]-x0)/ST-.5],order=1,mode='nearest'); o=np.arange(-2.6,2.61,.1); s=np.arange(.4,g.L-.3,.5)
    for _ in range(2):
        q=pk(v,g.a+s[:,None,None]*g.u+o[None,:,None]*g.n); ce,we=[],[]
        for d in(slice(None),slice(0,max(3,len(s)//2)),slice(len(s)//2,None)):
            r=np.median(q[d],0); i=np.flatnonzero(np.abs(o)<=.9); m=z0=z1=i[r[i].argmax()]; h0,h1=max(.07,(r[m]+r[max(0,m-18):m+1].min())/2),max(.07,(r[m]+r[m:m+19].min())/2)
            while z0>0 and r[z0]>h0: z0-=1
            while z1<len(o)-1 and r[z1]>h1: z1+=1
            ce.append((o[z0]+o[z1])/2); we.append(o[z1]-o[z0])
        c,c0,c1=np.clip(ce,-.8,.8); e=c1-c0 if g.L>10 and abs(c1-c0)<.8 else 0; g=Streg(g.a+g.n*(c-e),g.b+g.n*(c+e),kv)
    s=np.arange(-3,g.L+3.01,.25); p=g.a+s[:,None]*g.u; r=np.convolve(np.pad(np.max([pk(v,p+g.n*k) for k in(-.2,0,.2)],0),2,mode='edge'),np.ones(5)/5,'valid'); mid=np.flatnonzero((s>0)&(s<g.L)); ok=r>max(.085,.55*np.median(r[mid]))
    if ok[mid].mean()<.6: return None
    lo=hi=mid[len(mid)//2]; k0=lo
    while lo>0 and ok[max(0,lo-7):lo].any(): lo-=1
    while hi<len(s)-1 and ok[hi+1:hi+8].any(): hi+=1
    while lo<k0 and not ok[lo]: lo+=1
    while hi>k0 and not ok[hi]: hi-=1
    lo=max(lo,np.searchsorted(s,-1.5)); hi=min(hi,np.searchsorted(s,g.L+1.5)); g=Streg(g.a+g.u*s[lo],g.a+g.u*s[hi],kv,float(np.clip(we[0]-.45,.8,1.7)))
    if g.L<3: return None
    # en hæk er grøn og kaster skygge mod nord; en græskant gør ikke. Hække langs solens retning kaster næsten ingen skygge
    n=g.n if g.n[1]>=0 else -g.n; s=np.arange(.5,max(g.L-.4,1.),.4); o=np.arange(-3,3.01,.2); im=hent(x0,y0,x1,y1).astype(np.float32); q=np.stack([pk(gf(im[...,c],.5),g.a+s[:,None,None]*g.u+o[None,:,None]*n) for c in range(4)]); nd=(q[3]-q[0])/(q[3]+q[0]+8); l=q[:3].mean(0); inde=np.abs(o)<.45; sd=lambda a,b:(o>a)&(o<b)
    N,L_=float(np.median(nd[:,inde])),float(np.median(l[:,inde])); uro=float(np.median(np.std(l[:,inde],0))); fald=L_-float(np.median(l[:,sd(.4,2.2)].min(1))); nn,ns=float(np.median(nd[:,sd(1.4,2.6)])),float(np.median(nd[:,sd(-2.6,-1.4)])); hd=min(np.hypot(HC[:,0]-x,HC[:,1]-y).min() for x,y in g.a+np.linspace(0,1,5)[:,None]*(g.b-g.a))
    if hd>(24 if max(nn,ns)>.17 else 34) or min(nn,ns)>.17 or not(N>=.155 and (fald>=14 or N>=.24 or (vin(g.t,math.radians(68))<math.radians(24) and N>=.165 and uro>=6.5 and fald>-3))): return None
    return (*g.a,*g.b,kv,g.w)
def hjoerner(G):   # enderne mødes præcist
    N=Net(G)
    for k,g in enumerate(G):
        for e in(0,1):
            if g.til[e]: continue
            p=(g.a,g.b)[e]; bedst=None
            for j in N.her(g,4):
                h=G[j]
                if j==k or h.L<1 or g.L<1: continue
                l,_=h.lok(p)
                if vin(h.t,g.t)<math.radians(24):
                    for f in(0,1):
                        q=(h.a,h.b)[f]; d=float(np.hypot(*(q-p)))
                        if d<2.2 and not h.til[f] and (bedst is None or d<bedst[0]): bedst=(d,h,f,(p+q)/2)
                elif -2.8<l<h.L+2.8:
                    a,b=np.linalg.solve(np.array([g.u,-h.u]).T,h.a-g.a); X=g.a+a*g.u; d=float(np.hypot(*(X-p)))
                    if d<2.8 and -2.8<b<h.L+2.8 and (bedst is None or d<bedst[0]): f=0 if abs(b)<2.8 else 1 if abs(b-h.L)<2.8 else None; bedst=(d,h,None if f is not None and h.til[f] else f,X)
            if bedst:
                _,h,f,X=bedst; setattr(g,'ab'[e],X.copy()); g.til[e]=1
                if f is not None: setattr(h,'ab'[f],X.copy()); h.til[f]=1
def uden_skaeve(G):   # korte stumper, der krydser eller stikker skævt ud fra en bedre hæk, er buske
    N=Net(G); ud=[]
    for k,g in enumerate(G):
        ok=g.L>=1
        for j in N.her(g,.5) if ok else ():
            h=G[j]
            if j==k or h.L<1 or h.L*h.kv<=g.L*g.kv or not math.radians(6)<vin(g.t,h.t)<math.radians(42): continue
            (l0,t0),(l1,t1)=h.lok(g.a),h.lok(g.b)
            if max(l0,l1)<-.5 or min(l0,l1)>h.L+.5: continue
            if (t0*t1<0 and min(abs(t0),abs(t1))>.6) or (min(abs(t0),abs(t1))<1.2 and g.L<11 and 1<(l0 if abs(t0)<abs(t1) else l1)<h.L-1): ok=False
        if ok: ud.append(g)
    return ud
def uden_kryds(G):   # to haver mødes i et hjørne, ikke i et skævt kryds: den hæk, der følger huse og veje dårligst, er buske
    def af(g): m=(g.a+g.b)/2; k=np.hypot(AKS[:,0]-m[0],AKS[:,1]-m[1])<32; return float(np.abs(drej(AKS[k,2]-g.t)).min()) if k.any() else .8
    A=[af(g) for g in G]; N=Net(G); vaek={k for k,g in enumerate(G) if A[k]>math.radians(8) and g.L<(12 if all(g.til) else 18)}
    for k,g in enumerate(G):
        for j in N.her(g,.5):
            h=G[j]
            if j<=k or k in vaek or j in vaek or not math.radians(5)<vin(g.t,h.t)<math.radians(82): continue
            x,y=np.linalg.solve(np.array([g.u,-h.u]).T,h.a-g.a)
            if min(x,g.L-x)>.8 and min(y,h.L-y)>.8: vaek.add(k if (A[k]-A[j] if abs(A[k]-A[j])>math.radians(3) else h.L*h.kv-g.L*g.kv)>0 else j)
    return [g for k,g in enumerate(G) if k not in vaek]
def rette(L,vinkel=4):   # et skel deles, hvor det knækker; små knæk rettes ud
    ud=[]
    for l in L:
        p=np.array(l.coords); i=0; t=lambda a,b:math.atan2(*(p[b]-p[a])[::-1])
        while i<len(p)-1:
            j=i+1
            while j<len(p)-1 and vin(t(j,j+1),t(i,j))<math.radians(vinkel) and LineString(p[i:j+2]).hausdorff_distance(LineString([p[i],p[j+1]]))<.25: j+=1
            ud.append((*p[i],*p[j])); i=j
    return list(dict.fromkeys(ud))
def i_skel(a):   # står der en hæk langs dette skel? Den må stå op til 1,3 m ved siden af, for den hører tit til den ene grund
    g=Streg(a[:2],a[2:],1)
    if g.L<1.2 or min(np.hypot(HC[:,0]-x,HC[:,1]-y).min() for x,y in g.a+np.linspace(0,1,max(3,int(g.L/12)))[:,None]*(g.b-g.a))>38: return []
    x0,y0=np.floor(np.minimum(g.a,g.b)-6); x1,y1=np.ceil(np.maximum(g.a,g.b)+6); im=hent(x0,y0,x1,y1).astype(np.float32); R,N=gf(im[...,0],.6),gf(im[...,3],.6); s=np.arange(.125,g.L,.25); o=np.arange(-2.6,2.61,.1); X=g.a+s[:,None,None]*g.u+o[None,:,None]*g.n
    pk=lambda m,n:u1(mc(m,[(X[...,1]-y0)/ST-.5,(X[...,0]-x0)/ST-.5],order=1,mode='nearest'),min(n,len(s)),axis=0,mode='nearest'); q,l=pk(np.clip((N-R)/(N+R+8),-.05,.4),9),pk(gf(im[...,:3].mean(-1),.6),5); k=np.arange(len(s)); m=np.abs(o)<=1.35; c=np.flatnonzero(m)[0]+q[:,m].argmax(1); v=lambda Q,d:Q[k,np.clip(c+d,0,len(o)-1)]
    midt=q[k,c]; side=[np.min([v(q,d*z) for z in range(6,17,2)],0) for d in(-1,1)]; hoej,lav=midt-np.minimum(*side),midt-np.maximum(*side); fald=l[k,c]-np.min([v(l,d*z) for d in(-1,1) for z in range(5,20,2)],0); haek=(midt>.125)&(hoej>.035)&(lav>.008); krone=(midt>.15)&~haek; i=np.flatnonzero(np.diff(np.r_[0,haek.astype(int),0])); D=[list(r) for r in zip(i[::2],i[1::2])]; j=0; ud=[]
    while j<len(D)-1:   # huller lukkes, når de er små, eller når der hænger et træ hen over
        p,r=D[j][1],D[j+1][0]
        if r-p<=8 or (r-p<=32 and krone[p:r].mean()>.8): D[j][1]=D.pop(j+1)[1]
        else: j+=1
    for p,r in D:
        h=haek[p:r]; le=(r-p)*.25; md=lambda z:float(np.median(z[p:r][h])); f=md(o[c]); jaevn=float((np.abs(o[c][p:r][h]-f)<.45).mean()); M,LV,F=md(midt),md(lav),md(fald)
        if (le<3 and r-p<.7*len(s)) or not((jaevn>=.3 and LV>=.06 and (M>=.17 or F>=6)) or (jaevn>=.45 and LV>=.03 and M>=.17 and F>=8)) or (le<4 and (jaevn<.6 or LV<.05)): continue   # en græskant er ikke så grøn og kaster ingen skygge
        w=np.median(q[p:r][h],0); z0=z1=z=int(np.abs(o-f).argmin()); hv=(w[z]+w[max(0,z-16):z+17].min())/2
        while z0>0 and w[z0]>hv: z0-=1
        while z1<len(o)-1 and w[z1]>hv: z1+=1
        f=0 if abs(f)<.35 else f; a_,b_=0 if p<=8 else s[p]-.1,g.L if r>=len(s)-8 else s[r-1]+.1; ud.append((*(g.a+g.u*a_+g.n*f),*(g.a+g.u*b_+g.n*f),f,float(np.clip(o[z1]-o[z0]-.4,.8,1.7))))
    return ud
def haekke(ex):
    SK=[l for l in rette(geo('skel','vejskel')) if X0<(l[0]+l[2])/2<X0+BR and Y0<(l[1]+l[3])/2<Y0+BR]; S=[Streg(l[:2],l[2:],1) for l in SK if math.dist(l[:2],l[2:])>1]; NS=Net(S)
    A=[Streg(r[:2],r[2:4],3,r[5]) for v in ex.map(i_skel,SK,chunksize=40) for r in v]; G=saml(uden_dobbelte([Streg(l[:2],l[2:4],l[4]) for v in ex.map(streger,FELTER) for l in v])); H=[]
    for r in ex.map(maal,[(g.a,g.b,g.kv) for g in G],chunksize=20):   # hække inde i haverne: de følger huset eller skellet og går aldrig hen over et skel
        if not r: continue
        g=Streg(r[:2],r[2:4],*r[4:]); m=(g.a+g.b)/2; ret=min((float(np.abs(drej(t-g.t))) for t in [AKS[np.hypot(AKS[:,0]-m[0],AKS[:,1]-m[1]).argmin(),2],*(S[k].t for k in NS.her(g,6))]),default=9); sn=[0,g.L]
        if ret>math.radians(7): continue
        for k in NS.her(g,.5):
            h=S[k]
            if vin(h.t,g.t)<math.radians(8): continue
            x,y=np.linalg.solve(np.array([g.u,-h.u]).T,h.a-g.a)
            if 0<x<g.L and -.2<y<h.L+.2: sn.append(float(x))
        sn.sort(); a,b=max(zip(sn,sn[1:]),key=lambda q:q[1]-q[0]); H.append(Streg(g.a+g.u*a,g.a+g.u*b,g.kv,g.w)) if b-a>=5 else None
    n=len(A); H=uden_dobbelte([*A,*H]); hjoerner(H); H=[g for g in H if g.L>=(1.2 if g.kv==3 else 4 if all(g.til) else 6 if any(g.til) else 9)]; ud=uden_kryds(uden_skaeve(H)); ud+=[g for g in H if g.kv==3 and g not in ud]
    print('hække',len(ud),round(sum(g.L for g in ud)/1000,1),'km; i skel',round(sum(g.L for g in ud if g.kv==3)/1000,1),'km',flush=True); return ud
def fra_vejen(H,net):   # mellem en have og en vej eller sti står hækken på havens side af skellet
    P=[e for k in VEJ for e in dele(net[k])]; T=STRtree(P); p=np.array([[(g.a+g.b)/2+d*g.n*(g.w/2+.5) for d in(1,-1)] for g in H]); paa=np.zeros(p.shape[:2],bool); i,_=T.query([Point(*q) for q in p.reshape(-1,2)],predicate='within'); paa.reshape(-1)[i]=True
    for g,(v,h),q in zip(H,paa,p):
        if v==h: continue
        l=LineString([(g.a+g.b)/2-g.n*(2 if v else -2),q[0] if v else q[1]]); d=min((l.project(x) for k in T.query(l) for x in [l.intersection(P[k])] if not x.is_empty for x in [Point(x.coords[0]) if x.geom_type=='LineString' else x.representative_point()]),default=9)-2; skub=g.w/2+.05-d
        if 0<skub<1.2: g.a,g.b=g.a-g.n*(skub if v else -skub),g.b-g.n*(skub if v else -skub)

# ---------- græssets farve på marker og enge ----------
def groen_flise(ij):   # 1 punkt pr. meter. Træer, skygger, tage og belægning tages ud, og hullerne fyldes med farven ved siden af
    x0,y0=X0+ij[0]*500-50,Y0+ij[1]*500-50; n=600; a=hent(x0,y0,x0+n,y0+n)[...,:3].astype(np.float32); m=klas(x0,y0,n); blok=lambda q:q.reshape(n,5,n,5,-1).sum((1,3)); ud=np.zeros((n,n,3),np.float32); mgl=np.ones((n,n,1),np.float32); L=a.mean(-1); frit=((m&(FAST|HUS))==0)&(L>98)
    for ok,s in((frit&((m&(SKYGGE|PLANTE))==0),1.2),(frit&((m&(SKYGGE|PLANTE))==0),5),(frit,8),(frit,40),(L>0,60)):
        w=ok[...,None].astype(np.float32); f=lambda q:gf(q,(s,s,0)); v,c=f(blok(w)/25),f(blok(a*w)/25); g=mgl*np.clip(v*3,0,1); ud+=g*c/np.maximum(v,1e-4); mgl-=g
    ud/=np.maximum(1-mgl,1e-3); Image.fromarray(np.clip(skaerm.bag(ud),0,255).astype(np.uint8)[50:-50,50:-50][::-1]).save(f'{HER}/../side/jord/{OMR}-{ij[0]}-{ij[1]}.webp',quality=70,method=6)

def oversigt():   # hele området i ét billede til det fjerne kort: 2 meter pr. punkt, gennemsigtigt hvor der ingen flise er
    n=int(JO['felt'][2]//2); ud=np.zeros((n,n,4),np.uint8)
    for i,j in JO['fliser']: ud[j*250:(j+1)*250,i*250:(i+1)*250,:3]=np.asarray(Image.open(f'{HER}/../side/jord/{OMR}-{i}-{j}.webp').convert('RGB').resize((250,250),Image.BOX))[::-1]; ud[j*250:(j+1)*250,i*250:(i+1)*250,3]=255
    Image.fromarray(ud[::-1]).save(f'{HER}/../side/jord/{OMR}.webp',quality=70,method=6)

# ---------- det hele ----------
def start(k=None,s=None): global KOER,STI; KOER,STI=k,s
def main():
    t0=time.time(); P=lambda *a:print(f'{time.time()-t0:5.1f}s',*a,flush=True)
    if 'farver' in sys.argv:   # kun jordens farver om igen (python tegn.py <by> <område> farver)
        with ProcessPoolExecutor(5) as ex: list(ex.map(groen_flise,[tuple(f) for f in JO['fliser']]))
        oversigt(); P('jordens farver',len(JO['fliser']),'fliser'); return
    if 'vejnet' in sys.argv:   # kun vejene om igen (python tegn.py <by> <område> vejnet): veje, der mangler, hentes ind, og midterlinjer, der lå skævt, rettes. Hække, træer og belægninger bliver, som de er
        ny=nye_veje(VD['veje']); gl={v['id']:v for v in VD['veje']}; foer=unary_union([flade(r) for k in('asfalt','vejgrus') for r in JO['vejnet'][k]]); a0={k:round(sum(flade(r).area for r in JO['vejnet'][k])) for k in VEJ}; VD['veje']+=ny; P('veje, der manglede',len(ny)); n0=vejnet(VD['veje']); P('flader')
        nyt=[e for e in dele(unary_union([n0['asfalt'],n0['vejgrus']]).difference(foer),1)]; T=STRtree(nyt); fr={v['id'] for v in ny}|{i for i,v in gl.items() if 'asfalt' in v and sum(nyt[j].intersection(l).length for l in [LineString(v['linje'])] for j in T.query(l))>20}
        V=[v if v['id'] in fr else gl[v['id']] for v in ret_veje(n0)]; net=vejnet(V); F=STRtree(fo:=dele(net['fortov'],0))
        for v in V:   # har den nye vej fortov, og på hvilken side
            if v['id'] in gl or 'asfalt' not in v: continue
            s,q,n,_=vejflader.langs(v['linje'],4); r=max(vejflader.aendre(v['asfalt']))/2+1; h=[float(np.mean([F.query(Point(*p),predicate='within').size>0 for p in q+n*sg*r])) for sg in(1,-1)]
            if max(h)>.4: v['fortov']=[2. if x>.4 else 0 for x in h]
        P('veje rettet ind',len(fr),{k:(a0[k],round(net[k].area)) for k in VEJ}); JO['vejnet']={k:[[[round(c*20)/20 for p in r.coords[:-1] for c in p] for r in(e.exterior,*e.interiors)] for e in dele(net[k],1)] for k in VEJ}
        with gzip.GzipFile(JORD,'wb',9,mtime=0) as f: f.write(json.dumps(JO,ensure_ascii=False,separators=(',',':')).encode())
        VD['veje']=V; json.dump(VD,open(VEJE,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':')); P('gemt'); return
    if 'belaegning' in sys.argv: V=VD['veje']; HK=JO['haekke']; M=np.load(MASK); net={k:unary_union([flade(r) for r in JO['vejnet'][k]]) for k in VEJ}   # kun trin 3 om igen; hække og veje bliver, som de er
    else:
        with ProcessPoolExecutor(5) as ex:
            M=np.zeros((NF*PX,)*2,np.uint8)
            for (i,j),u in ex.map(klasser,FELTER): M[j*PX:(j+1)*PX,i*PX:(i+1)*PX]=u
            np.save(MASK,M); VD['veje']+=nye_veje(VD['veje']); P('fast og grønt delt'); f=ex.submit(vejnet,VD['veje']); fh=haekke(ex); P('hække'); net=f.result(); fra_vejen(fh,net); V=ret_veje(net); P('veje',{k:round(e.area) for k,e in net.items()})
        # højde og farve på hækken kommer fra den nærmeste måling, der er i forvejen
        gl=[(np.array(h[3:]).reshape(-1,2),h) for h in JO['haekke']]; gm=np.array([p for l,_ in gl for p in l]); gi=np.array([k for k,(l,_) in enumerate(gl) for _ in l]); HK=[]
        for h in fh: q=gl[gi[np.hypot(*(gm-(h.a+h.b)/2).T).argmin()]][1]; HK.append([q[0],round(h.w,2),q[2],*(round(float(c),2) for c in(*h.a,*h.b))])
    with ProcessPoolExecutor(5,initializer=start,initargs=(unary_union([net[k] for k in('asfalt','vejgrus','fortov')]),unary_union([net[k] for k in('sti','stigrus')]))) as ex: gr=ex.map(groen_flise,[tuple(f) for f in JO['fliser']]); pr=samlet([e for u in ex.map(private,FELTER) for e in u]); list(gr)
    oversigt()
    P('belægninger',len(pr)); afr=lambda g:[[round(c*20)/20 for p in r.coords[:-1] for c in p] for r in(g.exterior,*g.interiors)]
    # træer og buske: stammen skal stå i noget grønt og ikke midt i en hæk eller på belægningen
    t=np.array(JO['traeer'],float); n=len(M); hl=STRtree([LineString([h[3:5],h[5:7]]).buffer(h[1]/2+.35) for h in HK]); pt=[Point(*p) for p in t[:,:2]]; ih=np.zeros(len(t),bool); ih[hl.query(pt,predicate='within')[0]]=True; ok=np.zeros(len(t),bool); pl=(M&PLANTE)>0
    for k,(x,y,h,r) in enumerate(t[:,:4]):
        i,j=int((x-X0)/ST),int((y-Y0)/ST); q=max(1,int(min(r,2.)*.7/ST)); s=(slice(max(0,j-q),j+q+1),slice(max(0,i-q),i+q+1)); ok[k]=0<=i<n and 0<=j<n and pl[s].mean()>(.5 if h<3.4 else .3)
    ok&=~(ih&(t[:,2]<5)); P('træer og buske',len(t),'->',int(ok.sum()))
    ud={k:JO[k] for k in('kilde','felt','fliser','daekning','farver')}; ud.update(traeer=[JO['traeer'][k] for k in np.flatnonzero(ok)],haekke=HK,vejnet={k:[afr(e) for e in dele(net[k],1)] for k in VEJ},belaegning=[[k,*afr(e)] for k,g_ in pr for e in dele(g_,3)])
    with gzip.GzipFile(JORD,'wb',9,mtime=0) as f: f.write(json.dumps(ud,ensure_ascii=False,separators=(',',':')).encode())
    VD['veje']=V; json.dump(VD,open(VEJE,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':')); P('gemt',os.path.getsize(JORD)//1024,'KB')
if __name__=='__main__': main()
