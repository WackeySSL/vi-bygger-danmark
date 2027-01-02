# Bygger en by til siden: terræn, vand, huse, veje, arealer, træer og navne. Kør: python byg.py horsens   (hent først rådata med hent.py)
# Kilder: OpenStreetMap (ODbL), Danmarks Højdemodel via Mapterhorn, trækroner fra Meta/WRI (CC BY 4.0). Rådata i raa/<by>/, byens egne regler i byer/<by>.json.
import json,gzip,math,base64,zlib,hashlib,os,sys,time,collections,re
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import polygonize,unary_union,nearest_points
from PIL import Image,ImageDraw
from shapely import make_valid,affinity,STRtree,contains_xy
from scipy.ndimage import map_coordinates,gaussian_filter,maximum_filter,label
HER=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HER); import vejflader,vejhoejde,former,broer; BY=sys.argv[1] if len(sys.argv)>1 else 'horsens'; CF=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); RAA=f'{HER}/raa/{BY}/'; UD=f'{HER}/../side/{BY}.json'; T0=time.time(); P0=lambda *a:print(f'{time.time()-T0:5.1f}s',*a,flush=True)
LA0,LO0=CF['midte']; HX,HY=CF['halv']; KX=111320*math.cos(math.radians(LA0))*1.0023; KY=111340; X0,X1,Y0,Y1=-HX,HX,-HY,HY; Q=min(5,int(65535/(2*max(HX,HY))*4)/4)   # meter fra byens midte, op til 5 enheder pr. meter
if Q<3: sys.exit('Byen er for stor: højst 10 km til hver side')
xy=lambda la,lo:((lo-LO0)*KX,(la-LA0)*KY); ll=lambda x,y:(LA0+y/KY,LO0+x/KX)
laes=lambda n:json.load(gzip.open(RAA+n+'.json.gz'))['elements']; enc=lambda a:base64.b64encode(zlib.compress(np.asarray(a).tobytes(),9)).decode()
VIS=box(X0,Y0,X1,Y1); ud={}
def pts(g): return [xy(q['lat'],q['lon']) for q in g if q]
def ringe(ms): ls=[LineString(p) for p in (pts(m) for m in ms) if len(p)>1]; return list(polygonize(unary_union(ls))) if ls else []
def flade(e):
    if 'omrids' in e: return e['omrids']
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
# Statens opmålte omrids (GeoDanmark, hentet med hent_geo.py) er grundlaget for alle huse. Fra OpenStreetMap kommer kun brug, navn og antal etager.
# Er omridsene ikke hentet, bruges OpenStreetMaps egne. De mangler tit garager og tilbygninger.
OSMB=B; OT=OP=None
def osm_tags(p):   # hvad OpenStreetMap ved om huset på stedet
    o=[(p.intersection(OP[i]).area,i) for i in OT.query(p)]; a,i=max(o,default=(0,0)); return (i,OSMB[i]) if a>.3*p.area or a>4 and a>.5*OP[i].area else (None,None)
if os.path.exists(RAA+'geo.json.gz') and (GD:=json.load(gzip.open(RAA+'geo.json.gz','rt',encoding='utf8')).get('bygning')):
    OP=[f if f is not None else Point(0,0) for f in map(flade,B)]; OT=STRtree(OP); B=[]; stor={}
    for r_ in GD:
        p=Polygon(*(lambda q:(q[0],q[1:]))([list(zip(v[::2],v[1::2])) for v in r_])).buffer(0)
        if p.area<5 or not VIS.contains(p): continue
        i,o=osm_tags(p); e=dict(type='way',id=f'{p.centroid.x:.0f},{p.centroid.y:.0f}',omrids=p,tags=dict(o['tags']) if o else dict(building='yes')); B.append(e)
        if i is not None and (i not in stor or p.area>stor[i]['omrids'].area): stor[i],e=e,stor.get(i)
        if i is not None and e: e['tags'].pop('name',None); e['tags'].update(building='garage' if e['omrids'].area<90 else 'yes') if e['omrids'].area<90 or e['tags'].get('building') in('church','chapel') else None   # tårn og navn kun på den største del; små dele er garager og udhuse
def uden_gaard(f):   # et hus med gårdhave deles i fløje, så gården bliver fri. f er drejet, så væggene følger x og y
    h=max((q for q in f.interiors if Polygon(q).area>40),key=lambda q:Polygon(q).area,default=None)
    if h is None: return [f]
    x0,y0,x1,y1=h.bounds; a,b,c,d=f.bounds; ud=[]
    for q in(box(a-1,b-1,x0,d+1),box(x1,b-1,c+1,d+1),box(x0,b-1,x1,(y0+y1)/2),box(x0,(y0+y1)/2,x1,d+1)): ud+=[k for g in dele(f.intersection(q)) if g.area>3 for k in uden_gaard(g)]
    return ud
for e in [e for e in B if 'omrids' in e and any(Polygon(q).area>40 for q in e['omrids'].interiors)]:
    p=e['omrids']; v=former.retning(np.array(p.exterior.coords)); B.remove(e); B+=[dict(e,id=f"{e['id']},{k}",areal=p.area,omrids=affinity.rotate(q,v,origin=(0,0),use_radians=True)) for k,q in enumerate(uden_gaard(affinity.rotate(p,-v,origin=(0,0),use_radians=True)))]
P0('læst',len(L),len(V),len(OSMB),'huse fra OpenStreetMap,',len(B),'omrids')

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
MB=[r for fn in CF.get('maalt_jord',[]) if os.path.exists(f'{HER}/veje/{fn}_broer.json') for r in json.load(open(f'{HER}/veje/{fn}_broer.json',encoding='utf8'))['broer']]; MBI={r['id'] for r in MB}   # broerne i de målte områder (broer.py): vandet går hele vejen under dem
bro=unary_union([LineString(pts(e['geometry'])).buffer(VEJ[tag(e,'highway')][1]/2+2.5) for e in V if e['id'] not in MBI and tag(e,'bridge') and tag(e,'highway') in VEJ and 'geometry' in e and VEJ[tag(e,'highway')][0]<8])
VP=[]
for r in [r for r in MB if r['under']=='vand']: k=min(range(len(vand)),key=lambda k:vand[k][0].distance(broer.flade(r,.1))); vand[k]=(make_valid(vand[k][0].union(broer.flade(r,.1))),vand[k][1])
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
FT=int(os.environ.get('FT',8)); FIN=[]; FG=[]; BROER=[]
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
    A=uden_huse(np.load(RAA+'fint.npz')[f'G{k_}'],a,b)
    for n_ in CF.get('maalt_jord',[])[k_:k_+1]:   # området med samme plads i listen får terrænet at måle ud fra
        if not os.path.exists(RAA+f'terraen_{n_}.npz'): np.savez_compressed(RAA+f'terraen_{n_}.npz',G=A.astype(np.float32),x0=float(a),y0=float(b),st=1.)
    st=ST/FT; X,Y=np.meshgrid(np.arange(a,c+.01,st),np.arange(b,d+.01,st)); g=np.maximum(map_coordinates(A,[Y-b,X-a],order=1,mode='nearest'),.55); lav=np.zeros(g.shape,bool)
    for p,lv in VP:
        x0,y0,x1,y1=p.bounds
        if x1<a or x0>c or y1<b or y0>d: continue
        i=contains_xy(p,X,Y); g=np.where(i,np.minimum(g,lv-2.2),g); lav|=i
    for n_ in CF.get('maalt_jord',[])[k_:k_+1]:   # vejene bliver jævne og flade på tværs
        if os.path.exists(f'{HER}/veje/{n_}.json'): g=vejhoejde.jaevn(json.load(open(f'{HER}/veje/{n_}.json',encoding='utf8'))['veje'],lambda x,y:map_coordinates(A,[np.asarray(y)-b,np.asarray(x)-a],order=1,mode='nearest'),X,Y,g,(a,b,c,d),MB,[f for f in map(flade,B) if f is not None and f.intersects(box(a,b,c,d))],P0); BROER+=broer.hul([r for r in MB if a<r['p'][0]<c and b<r['p'][1]<d],X,Y,g,VP); P0('broer',len(BROER),[(r['stil'],r['under'],r['z'],r['bund']) for r in BROER])
    i0,j0=round((a-X0)/ST),round((b-Y0)/ST); s=(slice(j0,j0+(g.shape[0]-1)//FT+1),slice(i0,i0+(g.shape[1]-1)//FT+1)); gl=map_coordinates(G,[(Y-Y0)/ST,(X-X0)/ST],order=1,mode='nearest'); v=np.clip(np.minimum.reduce([X-a,c-X,Y-b,d-Y])/75,0,1); g=gl*(1-v)+g*v; G[s]=g[::FT,::FT]
    FG.append((a,b,st,g)); q=np.round((g+20)*50).astype('<i4'); q=np.diff(np.diff(q,axis=1,prepend=0),axis=0,prepend=0); FIN.append(dict(x=a,y=b,st=st,w=g.shape[1],h=g.shape[0],z=enc(q.astype('<i2')))); P0('fint terræn',g.shape,len(FIN[-1]['z'])//1024,'KB')
ud['FIN']=FIN; ud['BROER']=BROER; US=[json.load(open(f'{HER}/veje/{fn}_udstyr.json',encoding='utf8')) for fn in CF.get('maalt_jord',[]) if os.path.exists(f'{HER}/veje/{fn}_udstyr.json')]; ud['LYGTER']=[q for u in US for q in u['lygter']]; ud['SKILTE']=[q for u in US for q in u['skilte']]   # gadelygter og vejskilte (vejudstyr.py)
ud['BAASE']=[q for fn in CF.get('maalt_jord',[]) if os.path.exists(f'{HER}/veje/{fn}_pbaase.json') for q in json.load(open(f'{HER}/veje/{fn}_pbaase.json',encoding='utf8')).get('baase',[])]   # her kan en bil holde (pbaase.py)
H=np.round((G+20)*20).astype('<i4'); ud['HOJDE']=dict(w=len(gx),h=len(gy),z=enc(np.diff(H,axis=1,prepend=0).astype('<i2'))); P0('terræn',G.shape,len(ud['HOJDE']['z'])//1024,'KB',G.min(),G.max())
def Hn(x,y): return map_coordinates(G,[(np.asarray(y)-Y0)/ST,(np.asarray(x)-X0)/ST],order=1,mode='nearest')
def Hj(x,y):   # jordens højde, som siden tegner den: det fine net, hvor det findes
    for a,b,st,g in FG:
        if a<=min(x) and max(x)<=a+(g.shape[1]-1)*st and b<=min(y) and max(y)<=b+(g.shape[0]-1)*st: return map_coordinates(g,[(np.asarray(y)-b)/st,(np.asarray(x)-a)/st],order=1,mode='nearest')
    return Hn(x,y)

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
CF['maalt_jord']=[n for n in CF.get('maalt_jord',[]) if os.path.exists(f'{HER}/jord/{n}.json.gz')]; CF['maalte_huse']=[n for n in CF.get('maalte_huse',[]) if os.path.exists(f'{HER}/huse/{n}.json')]   # et nyt område er ikke målt endnu
MVF={fn:json.load(open(f'{HER}/veje/{fn}.json',encoding='utf8'))['veje'] for fn in CF.get('maalt_jord',[]) if os.path.exists(f'{HER}/veje/{fn}.json')}; MV={v['id']:v for l in MVF.values() for v in l}; MO=unary_union([box(x,y,x+b,y+b) for x,y,b in(json.load(gzip.open(f'{HER}/jord/{fn}.json.gz'))['felt'] for fn in MVF)]) if MVF else Polygon()   # MO: de målte områder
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
        ude=(w,fl_)
        if mv and 'asfalt' in mv: w=float(np.mean(mv['asfalt'])); fl_=fl_&~4|(4 if mv.get('fortov') else 0)|128   # 128: tegnes som målte flader
        elif mv and 'bredde' in mv: w=mv['bredde']
        ms=t.get('maxspeed',''); sp=int(ms) if ms.isdigit() else {1:80,2:50,3:50,4:60,5:40,6:15,7:20}.get(k,0)
    elif t.get('railway')=='rail': k,w,fl_,sp=12,3,0,0
    elif t.get('waterway') in('river','stream','ditch','canal') and not t.get('tunnel'): k,w,fl_,sp=13,{'river':7,'canal':5,'stream':2.2}.get(t['waterway'],1.2),0,0
    else: continue
    dl=[(w,fl_,s) for s in stykker(c)]
    if fl_&128 and not (l_:=LineString(c)).within(MO): dl=[(w_,f_,s) for (w_,f_),g_ in(((w,fl_),l_.intersection(MO)),(ude,l_.difference(MO))) for e_ in getattr(g_,'geoms',[g_]) if e_.geom_type=='LineString' and e_.length>.5 for s in stykker(list(e_.coords))]   # uden for det målte område tegnes vejen som alle andre veje
    for w,fl_,s in dl:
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
for fn in CF.get('maalt_jord',[]):   # belægning, nogen har set på fotoet (data/veje/<område>_ret.json). Her gælder den uden for det målte felt; inden for lægges den sammen med den målte belægning længere nede
    if os.path.exists(f'{HER}/veje/{fn}_ret.json'): A+=[(19,Polygon(r['omrids'],r.get('huller',[])).buffer(0)) for r in json.load(open(f'{HER}/veje/{fn}_ret.json',encoding='utf8')).get('belaegning',[])]
A.sort(key=lambda a:-a[1].area); ah,ac=[],[]
for kl,f in A:
    f=f.simplify(.5 if f.area<3000 else 1.2)
    for p in dele(f):
        if p.area<30: continue
        rs=[p.exterior,*[r for r in p.interiors if Polygon(r).area>(10 if kl==19 else 40)]]; ah+=[kl,len(rs)]+[len(r.coords)-1 for r in rs]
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
    L_=former.storste(M,xs,ys) if M.any() else []; F_=lambda r:(xs[r[2]]-xs[r[0]])*(ys[r[3]]-ys[r[1]])
    if len(L_)>1:   # huset består af hovedhus og fløje: hovedhuset er den firkant, der efterlader færrest stykker, så fløjen ikke skærer det over
        def rest(r): m=M.copy(); m[r[1]:r[3],r[0]:r[2]]=False; return label(m)[1]
        i0,j0,i1,j1=min((r for r in L_ if F_(r)>.5*F_(L_[0])),key=lambda r:(rest(r),-F_(r))); out.append((xs[i0],ys[j0],xs[i1],ys[j1])); M[j0:j1,i0:i1]=False
    for _ in range(6-len(out)):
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
def del_(p,stil,tg,ev,rej,mur,tf,tk=0):   # tk: hvad taget er lagt med (tagslags.py), ligger i de øverste fire bit sammen med tagformen
    n=len(p); a=sum(p[i][0]*p[(i+1)%n][1]-p[(i+1)%n][0]*p[i][1] for i in range(n))
    if a<0: p=p[::-1]; p=p[-1:]+p[:-1] if tg==1 else p; p=p[1:]+p[:1] if tg==1 and math.dist(p[0],p[1])<math.dist(p[1],p[2]) else p
    ev=round(min(ev,51)*50); bh.append((stil,tg+16*tk,ev//10,min(255,round(rej*10)),mur,tf,n,ev%10)); bs.extend((round((p[0][0]-X0)*Q),round((p[0][1]-Y0)*Q))); q=[(round(x*10),round(y*10)) for x,y in p]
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
MAALT={}; PAL=[]; solc=[]; FORM={}; BLIND={}; DET={}; import detaljer,felter; DETALJER=detaljer.alle(HER,CF.get('maalte_huse',[])); TAGE={'flad':0,'saddel':1,'valm':4,'ensidig':5,'form':6}  # mål i filen er i decimeter
for fn in CF.get('maalte_huse',[]): MAALT.update(json.load(open(f'{HER}/huse/{fn}.json',encoding='utf8'))['huse'])
RGB=lambda h:[int(h[i:i+2],16) for i in(1,3,5)]
def farve(h,PAL=PAL): # der er plads til 224 farver; næsten ens farver deles om én plads
    if h not in PAL:
        k=min(PAL,key=lambda q:math.dist(RGB(q),RGB(h)),default=None)
        if k and (len(PAL)>=224 or math.dist(RGB(k),RGB(h))<5): h=k
        else: PAL.append(h)
    return 32+PAL.index(h)
# væggenes farve, målt på skråfoto (data/mure/*.json, lavet af mure.py), regnet om til den farve, væggen skal have i kortet. Væggene har deres egen farveliste
import skaerm; PALM=[]; MURE={}; FACADER={}; TAGK={}; SOLC={}; SOLSET=set()   # SOLC: solceller fundet på fotoet (solceller.py); SOLSET: huse i områder, hvor det er gjort, så huse.py's ældre gæt ikke bruges dér
for fn in CF.get('maalte_huse',[]):
    if os.path.exists(f'{HER}/tagslags/{fn}.json'): TAGK.update(json.load(open(f'{HER}/tagslags/{fn}.json')))
    if os.path.exists(f'{HER}/solceller/{fn}.json'): SOLC.update(json.load(open(f'{HER}/solceller/{fn}.json'))); SOLSET|=set(json.load(open(f'{HER}/huse/{fn}.json',encoding='utf8'))['huse'])
    if os.path.exists(f'{HER}/facader/{fn}.json'): FACADER.update(json.load(open(f'{HER}/facader/{fn}.json')))
    if os.path.exists(f'{HER}/mure/{fn}.json'):
        m_,n_=detaljer.kuloer(json.load(open(f'{HER}/mure/{fn}.json')),DETALJER); print(f'murfarver rettet efter læsningen: {n_}')
        MURE.update({k:{d:skaerm.hx(skaerm.bag(RGB(c),skaerm.LYS['vaeg'])) for d,c in v.items()} for k,v in m_.items()})
KVIST={}; VALM={}; TFELT={}
for fn in CF.get('maalte_huse',[]):   # kviste (kviste.py) og åbne carporte (carporte.py)
    if os.path.exists(f'{HER}/kviste/{fn}.json'): KVIST.update(json.load(open(f'{HER}/kviste/{fn}.json')))
    if os.path.exists(f'{HER}/udhaeng/{fn}.json'): detaljer.udhaeng(DETALJER,MAALT,json.load(open(f'{HER}/udhaeng/{fn}.json')))
    if os.path.exists(f'{HER}/tagfarver/{fn}.json'):
        for k_,v_ in json.load(open(f'{HER}/tagfarver/{fn}.json')).items():
            for j_,c_ in v_.items():
                if k_ in MAALT and int(j_)<len(MAALT[k_]['dele']): MAALT[k_]['dele'][int(j_)]['f']=c_
        for k_,v_ in json.load(open(f'{HER}/tagfarver/{fn}_haetter.json')).items():
            for j_,i_ in v_.items():
                t_=DETALJER.get(k_,{}).get('dele',{}).get(j_,{}).get('paa_taget',[])
                for n_ in i_:
                    if n_<len(t_) and t_[n_][0]=='haette': t_[n_][0]='lys_haette'
    if os.path.exists(f'{HER}/tagfelter/{fn}.json'): TFELT.update(json.load(open(f'{HER}/tagfelter/{fn}.json')))
    if os.path.exists(f'{HER}/valme/{fn}.json'): VALM.update(json.load(open(f'{HER}/valme/{fn}.json')))
    if os.path.exists(f'{HER}/carporte/{fn}.json'): detaljer.carporte(DETALJER,MAALT,json.load(open(f'{HER}/carporte/{fn}.json')))
GLASHUS={(a,b) for fn in CF.get('maalte_huse',[]) if os.path.exists(f'{HER}/smaating/{fn}_drivhuse.json') for a,b in json.load(open(f'{HER}/smaating/{fn}_drivhuse.json'))}   # drivhuse tegnes i glas af side/smaating.js
def maalte(m,stil,nr=None):
    laest=DETALJER.get(nr)
    usete=bool(laest) and not any(q.get('aabninger') or q.get('stolper') for q in laest['dele'].values()) and sum(Polygon(list(zip(q['p'][::2],q['p'][1::2]))).area for q in m['dele'])/100>=100   # et stort hus, hvor ingen vægge kunne læses (skygge, udhæng, træer): væggene får skønnede vinduer
    TG=detaljer.tegltage(m['dele'],laest['dele']) if laest else {}
    for j,d in enumerate(m['dele']):
        lx=laest and laest['dele'].get(str(j))
        if lx and lx.get('udgaar') or (nr,j) in GLASHUS: continue
        if lx: d={**d,'mur':lx.get('farve') or detaljer.MUR.get(lx.get('mur'),d.get('mur',m['mur']))}
        if j in TG: d={**d,'f':TG[j]}
        if str(j) in MURE.get(nr,{}): d={**d,'mur':MURE[nr][str(j)]}
        p=[(x/10,y/10) for x,y in zip(d['p'][::2],d['p'][1::2])]; t=TAGE[d['t']]; ev=d['e']/10 if 'e' in d else max(1.7,d['z']/10-float(np.mean(Hj(*zip(*p))))); del_(p,d['stil'] if 'stil' in d else stil if Polygon(p).area>=30 or stil!=0 else 5,t,ev,d.get('r',0)/10,farve(d.get('mur',m['mur']),PALM),farve(d['f']),0 if lx else TAGK.get(nr,{}).get(str(j),0))
        if lx: DET[len(bh)-1]={**detaljer.kort(laest,lx),**({'u':1} if usete else {})}   # vinduer, døre og tag, som er læst på skråfoto
        if lx and not lx.get('stolper') and str(j) in FACADER.get(nr,{}):   # facaden står inde under taget
            fa=detaljer.facade(FACADER[nr][str(j)],lx,lambda c:skaerm.hx(skaerm.bag(c,skaerm.LYS['vaeg'])))
            if fa: DET[len(bh)-1]['f']=fa; detaljer.flyt(FACADER[nr][str(j)],DET[len(bh)-1]['v']); DET[len(bh)-1].pop('u',None)
        if str(j) in KVIST.get(nr,{}): DET.setdefault(len(bh)-1,{**detaljer.kort({},{}),'u':1})['q']=[[*q[:7],skaerm.hx(skaerm.bag(q[9],1.04)) if q[9] else 0] for q in KVIST[nr][str(j)]]   # u: væggene får skønnede vinduer, når huset ikke er læst
        if str(j) in VALM.get(nr,{}): DET.setdefault(len(bh)-1,{**detaljer.kort({},{}),'u':1})['e']=VALM[nr][str(j)]
        if str(j) in KVIST.get(nr,{}) and DET[len(bh)-1].get('t'):   # et tagvindue, hvor der står en kvist, er kvisten
            W_=math.dist(p[0],p[3]); DET[len(bh)-1]['t']=[q for q in DET[len(bh)-1]['t'] if q[0]!=2 or not any(k[1]-.4<q[1]<k[2]+.4 and k[3]-.5<(W_-q[2] if k[0] else q[2])<k[3]+3.2 for k in KVIST[nr][str(j)])]
        if str(j) in TFELT.get(nr,{}) and t==0: DET.setdefault(len(bh)-1,{**detaljer.kort({},{}),'u':1})['h']=[[*q[:4],skaerm.hx(skaerm.bag(q[4],1.04))] for q in TFELT[nr][str(j)]]
        if d.get('ryg'): DET.setdefault(len(bh)-1,{**detaljer.kort({},{}),'u':1})['y']=1   # tagryggen deles med husets andet tag: intet udhæng dér
        if 'blind' in d: BLIND[len(bh)-1]=sum(1<<i for i in d['blind']) # sider uden vinduer
        if 'flader' in d: FORM[len(bh)-1]=d['flader'] # egne tagflader: [farve, x,y,z, x,y,z ...], z er over jorden
        for q in SOLC.get(nr,{}).get(str(j),[]) if nr in SOLSET else d.get('s',[]): solc.append((len(bh)-1,*q))
SPV=np.stack([np.cos(np.arange(0,3.1,.1)),np.sin(np.arange(0,3.1,.1))])
def skoen(e,f):   # hustype, højder, tag og farver ud fra størrelse, brug og sted
    a=e.get('areal',f.area); c=f.centroid; dm=math.hypot(c.x,c.y); ty=tag(e,'building'); nm=tag(e,'name') or ''; lv=tag(e,'building:levels'); lv=float(lv) if lv and lv.replace('.','').isdigit() else 0
    h=int(hashlib.md5(str(e['id']).encode()).hexdigest()[:8],16); r=lambda k:((h>>(k*5))&31)/31; by=dm<KR or (KF[0]<c.x<KF[2] and KF[1]<c.y<KF[3])
    mur,tf=int(r(5)*7.99),1+int(r(4)*6.99); sp=float(np.ptp(np.array(f.minimum_rotated_rectangle.exterior.coords)@SPV,axis=0).min())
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
    return stil,ev,rej,tg,mur,tf,nm
MF=[box(*q) for q in CF.get('fint_terraen',[])] if any(k[0]=='g' for k in MAALT) else []   # her er alle huse målt
MT=STRtree(MP:=[Polygon([(x/10,y/10) for x,y in zip(d['p'][::2],d['p'][1::2])]).buffer(0) for m in MAALT.values() for d in m['dele']]) if MF else None; dobbelt=0
for nøgle,m in MAALT.items(): # målte huse står først i listen
    if MF:
        f=unary_union([Polygon(list(zip(d['p'][::2],d['p'][1::2]))).buffer(.5) for d in m['dele']]); f=affinity.scale(f,.1,.1,origin=(0,0)); o=osm_tags(f)[1]; maalte(m,skoen(dict(id=nøgle,tags=o['tags'] if o else dict(building='yes')),f)[0],nøgle)
    elif nøgle.startswith('ny'): maalte(m,0,nøgle)
for e in B:
    f=flade(e)
    if f is None or f.area<9: continue
    f=max(dele(f),key=lambda g:g.area,default=None)
    if f is None or not VIS.buffer(-25).contains(f): continue
    if any(q.contains(f.centroid) for q in MF): continue
    if MT and sum(MP[i].intersection(f).area for i in MT.query(f))>.4*f.area: dobbelt+=1; continue   # i kanten af området: huset er allerede målt
    f=f.simplify(.25)
    if f.geom_type!='Polygon': continue
    a=f.area; stil,ev,rej,tg,mur,tf,nm=skoen(e,f)
    nøgle=('r' if e['type']=='relation' else '')+str(e['id'])
    if nøgle in MAALT and nm not in EGNE: maalte(MAALT[nøgle],stil,nøgle); continue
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
assert len(PAL)<=224 and len(PALM)<=224,'for mange farver'
ud['HUSE']=dict(pal=PAL,palm=PALM,form=FORM,blind=BLIND,det=DET,sol=enc(np.array(solc,'<u2')) if solc else 0,n=len(bh),h=enc(np.array(bh,'u1').T),s=enc(np.array(bs,'<u2')),c=enc(np.array(bc,'<i2').reshape(-1,2).T)); P0('huse',len(bh),dict(st_),{k:len(v)//1024 for k,v in ud['HUSE'].items() if isinstance(v,str)})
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
# målt jord (data/jord/*.json.gz, lavet af tegn.py): træer, hække, veje, belægning og haver efter luftfoto afløser skønnene inden for dækningen
MJ=[felter.laeg(json.load(gzip.open(f'{HER}/jord/{fn}.json.gz')),HER,fn) for fn in CF.get('maalt_jord',[])]; HV=STRtree([p for p,_ in VP])
TR=np.c_[TR,np.full((len(TR),2),255.)]; HSP={}; LAG={}; STI={}; LOV=[]; from shapely import points   # felt 5 og 6: farve og art efter luftfotoet, 255 = ikke målt
for fn,m in zip(CF.get('maalt_jord',[]),MJ):
    if os.path.exists(f'{HER}/veje/{fn}_ret.json'):   # steder, hvor nogen har set efter på fotoet, og det ikke er belægning
        for r in json.load(open(f'{HER}/veje/{fn}_ret.json',encoding='utf8')).get('ikke_belaegning',[]):
            om=Polygon(r['omrids']); ny=[]
            for k,*q in m.get('belaegning',[]):
                e=make_valid(Polygon(np.array(q[0]).reshape(-1,2),[np.array(h).reshape(-1,2) for h in q[1:]]))
                if not e.intersects(om): ny.append([k,*q]); continue
                ny+=[[k,*[np.round(np.array(c.coords)[:-1],2).ravel().tolist() for c in(p.exterior,*p.interiors)]] for p in vejflader.poly(e.difference(om)) if p.area>2]
            m['belaegning']=ny
        for r in json.load(open(f'{HER}/veje/{fn}_ret.json',encoding='utf8')).get('belaegning',[]):   # belægning, luftfotoet ikke viste, fx i en skygget gård. huller: bede
            m['belaegning'].append([r['slags'],[v for p in r['omrids'] for v in p],*[[v for p in h for v in p] for h in r.get('huller',[])]])
    x0,y0,br=m['felt']; rm=box(x0-40,y0-40,x0+br+40,y0+br+40); bt=STRtree([Polygon(np.array(b[1]).reshape(-1,2)).buffer(0) for b in m.get('belaegning',[])]) if m.get('belaegning') else None
    ap=f'{HER}/felter/{fn}_asfalt.json'   # store flader med mørk asfalt (asfalt.py) får deres egen klasse
    if bt is not None and os.path.exists(ap):
        for x,y,*_ in json.load(open(ap))['punkter']:
            for k in bt.query(Point(x,y),predicate='within'):
                b=m['belaegning'][k]
                if b[0]=='graa' and Polygon(np.array(b[1]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in b[2:]]).buffer(0).contains(Point(x,y)): b[0]='moerk'
    for nr,lx in DETALJER.items():   # under et tag på stolper (tankstation, åben carport) ligger den samme belægning som ved siden af
        for j,d in lx['dele'].items():
            if d.get('inde') or not(d.get('stolper') or any(a[5]=='aaben' and a[3]>2 for a in d.get('aabninger',[]))) or nr not in MAALT or int(j)>=len(MAALT[nr]['dele']): continue
            q=Polygon(np.array(MAALT[nr]['dele'][int(j)]['p']).reshape(-1,2)/10).buffer(0)
            if not rm.contains(q.centroid): continue
            k=int(bt.nearest(q)) if bt is not None else -1; kl=m['belaegning'][k][0] if k>=0 and bt.geometries[k].distance(q)<4 else 'graa'; m['belaegning'].append([kl,[round(c,2) for pt in q.buffer(.3,join_style='mitre').exterior.coords[:-1] for c in pt]])
    vfil=lambda n:json.load(open(f'{HER}/veje/{fn}_{n}.json',encoding='utf8')) if os.path.exists(f'{HER}/veje/{fn}_{n}.json') else None   # vejens ting (vejting.py), de genkendte striber (striber.py) og rettelser lavet i hånden (<område>_ret.json)
    m['lag'],g,m['kant']=vejflader.flader(MVF.get(fn,[]),m,[BT.geometries[k] for k in BT.query(rm)],*([f.intersection(rm) for kl,f in A if kl in q and f.intersects(rm)] for q in((2,3),(1,4,6,7,8,9),(13,))),P0,vfil('ting'),vfil('striber'),vfil('ret'),vfil('skraa'),vfil('kant'),vfil('pbaase'),vfil('broer')); LAG[fn]=unary_union([g['fortov'].buffer(-.15),g['fortova'].buffer(-.15),g['helle'],g['asfalt'].buffer(.3),g['vejgrus']]); HSP[fn]=unary_union([g['asfalt'].buffer(-.25),g['vejgrus'].buffer(-.25)]); STI[fn]=unary_union([g['sti'],g['stigrus']])   # hække, der er målt på fotoet, må stå op ad fortovet, men ikke på kørebanen
    # traktorspor og græstotter ligner buske fra luften: på marker og langt fra huse tæller kun det, der er stort nok
    mk=make_valid(unary_union([f for kl,f in A if kl==1])).buffer(-6); t=np.array(m['traeer'],float).reshape(-1,6); lv=~np.isin(np.arange(len(t)),BT.query(points(t[:,0],t[:,1]),predicate='dwithin',distance=38)[0]); t=t[~((contains_xy(mk,t[:,0],t[:,1])|lv)&((t[:,2]<3.4)|(t[:,3]<1.6)))]; P0('buske uden for haverne fjernet',len(m['traeer'])-len(t))
    dk=make_valid(unary_union([Polygon(p) for p in m['daekning']])); t[:,4]+=len(LOV); TR=np.concatenate([TR[~contains_xy(dk,TR[:,0],TR[:,1])],t]); m['lov0']=len(LOV); LOV+=m.get('farver',[])
# ingen stammer på stierne. En krone, der hænger ind over stien, får stammen flyttet ud til stiens kant. Står træet midt på stien, fjernes det.
# I de målte områder er stierne flader. I resten af byen er de linjer fra OpenStreetMap med en bredde
maalt=unary_union([make_valid(unary_union([Polygon(p) for p in m['daekning']])) for m in MJ]) if MJ else Polygon()
stier=[e for e in dele(unary_union([*STI.values(),*(l.buffer(w/2) for k,w,f,l in VL if 9<=k<=11 and not maalt.contains(l))]).buffer(.45))]
if stier:
    a_,b_=STRtree(stier).query(points(TR[:,0],TR[:,1]),predicate='within'); vaek=[]
    for n,j in zip(a_,b_):
        p=Point(TR[n,0],TR[n,1]); q=nearest_points(stier[j].boundary,p)[0]; d=p.distance(q)
        if d>max(1.2,.5*TR[n,3]): vaek.append(n)
        else: TR[n,:2]=(q.x+(q.x-p.x)/max(d,1e-6)*.05,q.y+(q.y-p.y)/max(d,1e-6)*.05)
    TR=np.delete(TR,vaek,0); igen=np.unique(STRtree(stier).query(points(TR[:,0],TR[:,1]),predicate='within')[0]); TR=np.delete(TR,igen,0)   # en flyttet stamme kan lande på en anden sti: den fjernes
    P0('stammer på stier: flyttet til kanten',len(a_)-len(vaek)-len(igen),'fjernet',len(vaek)+len(igen),'tilbage på en sti',int(len(STRtree(stier).query(points(TR[:,0],TR[:,1]),predicate='within')[0])))
for g in LAG.values(): TR=TR[~contains_xy(g,TR[:,0],TR[:,1])]   # ingen stammer på kørebane og fortov
PT=[Point(*p) for p in TR[:,:2]]; ud_=np.zeros(len(TR),bool)
for T in(KT,BT,STRtree([p for p,_ in VP])): a_,_=T.query(PT,predicate='within'); ud_[a_]=True
TR=TR[~ud_]
sp=f'{HER}/../side/{BY}-smaating.json'   # små ting, der er set på fotoet (smaating.py): en busk oven i en trampolin er trampolinen. Et træ får stammen flyttet ud til tingens kant
if os.path.exists(sp):
    q=json.load(open(sp,encoding='utf8')); tg=[]
    for s_,x,y,g,l,b,*_ in q['ting']:
        if q['slags'][s_] in('flagstang','badebro','parasol'): continue
        c,s2=math.cos(math.radians(g)),math.sin(math.radians(g)); tg.append(Polygon([(x+u*l/2*c-v*b/2*s2,y+u*l/2*s2+v*b/2*c) for u,v in((1,1),(-1,1),(-1,-1),(1,-1))]).buffer(.15))
    a_,b_=STRtree(tg).query(points(TR[:,0],TR[:,1]),predicate='within'); lav=TR[a_,2]<3.4
    for n,j in zip(a_[~lav],b_[~lav]): p=nearest_points(tg[j].exterior,Point(TR[n,:2]))[0]; TR[n,:2]=(p.x,p.y)
    TR=np.delete(TR,a_[lav],0); P0('små ting: buske fjernet',int(lav.sum()),'stammer flyttet',int((~lav).sum()))
TR=TR[np.lexsort((TR[:,1]//250,TR[:,0]//250))]
ud['TRAE']=dict(n=len(TR),d=enc(np.concatenate([np.round((TR[:,0]-X0)*Q).astype('<u2').view('u1'),np.round((TR[:,1]-Y0)*Q).astype('<u2').view('u1'),np.clip(np.round(TR[:,2]*6),0,255).astype('u1'),np.clip(np.round(TR[:,3]*10),0,255).astype('u1'),TR[:,5].astype('u1'),TR[:,4].astype('u1')])))
LF={}
for fn in CF.get('maalt_jord',[]):   # farven på fotoet for hver af områdets plantefarver (loev.py)
    if os.path.exists(f'{HER}/felter/{fn}_loev.json'): q=json.load(open(f'{HER}/felter/{fn}_loev.json')); [LF.setdefault((s_,f),v) for s_ in('trae','haek') for f,v in q[s_].items()]
lov=lambda f,s_:skaerm.hx(skaerm.bag([int(LF[s_,f][i:i+2],16) for i in(1,3,5)],skaerm.LYS[s_])) if (s_,f) in LF else f
ud['LOV']=[lov(f,'trae') for f in LOV]; ud['LOVH']=[lov(f,'haek') for f in LOV]; P0('træer',len(TR),len(ud['TRAE']['d'])//1024,'KB')

JO=[]
for fn,m in zip(CF.get('maalt_jord',[]),MJ):
    x0,y0,br=m['felt']; HK=[]; ram=box(x0+.1,y0+.1,x0+br-.1,y0+br-.1); vj=dele(HSP[fn]); vt=STRtree(vj); spaer=[*BT.geometries,*HV.geometries,*(vj[k].intersection(q) for i in range(br//125) for j in range(br//125) for q in[box(x0+i*125,y0+j*125,x0+i*125+125,y0+j*125+125)] for k in vt.query(q))]; ST_=STRtree(spaer); nb=len(BT.geometries)+len(HV.geometries)
    for c,b,hh,*p in m['haekke']:   # hække stopper ved huse, veje og vand; ellers står de, som de er tegnet
        l=LineString(np.array(p,float).reshape(-1,2)).intersection(ram); n=ST_.query(l,predicate='intersects'); l=l.difference(unary_union([spaer[k].buffer(b/2+.05) if k<nb else spaer[k] for k in n])) if len(n) else l
        HK+=[(c+m.get('lov0',0),b,hh,np.array(e.coords)) for e in getattr(l,'geoms',[l]) if e.geom_type=='LineString' and e.length>1.5]
    def pak(kanter):   # ringe pr. felt på 125 m: felter, antal punkter og punkter som forskelle i 1/20 m
        ce,ln,ko=[],[],[]
        for k,lo in kanter.items():
            i,j=map(int,k.split('_')); ce+=[i,j,len(lo)]
            for l in lo: q=np.round((np.array(l)-(x0+i*125,y0+j*125))*20).astype(int); ln.append(len(q)); ko.append(np.diff(q,axis=0,prepend=0))
        return dict(ce=enc(np.array(ce,'<u2')),ln=enc(np.array(ln,'<u2')),ko=enc((np.concatenate(ko) if ko else np.zeros((0,2))).T.astype('<i2')))
    def pak_kant(K):   # kantsten pr. felt på 125 m: felter, punkter pr. linje, slags, punkter som forskelle i 1/20 m, fortovets bredde i 1/20 m og kantstenens højde i cm
        ce,ln,ty,ko,bw,hj=[],[],[],[],[],[]
        for k,lo in K.items():
            i,j=map(int,k.split('_')); ce+=[i,j,len(lo)]
            for s_,p,w,h in lo: q=np.round((np.array(p)-(x0+i*125,y0+j*125))*20).astype(int); ln.append(len(q)); ty.append(s_); ko.append(np.diff(q,axis=0,prepend=0)); bw.append(np.round(np.array(w)*20).clip(0,255)); hj.append(np.array(h))
        kat=lambda l:np.concatenate(l) if l else np.zeros(0); return dict(ce=enc(np.array(ce,'<u2')),ln=enc(np.array(ln,'<u2')),ty=enc(np.array(ty,'u1')),ko=enc((np.concatenate(ko) if ko else np.zeros((0,2))).T.astype('<i2')),br=enc(kat(bw).astype('u1')),hj=enc(kat(hj).astype('u1')))
    # et punkt lige uden for feltet løber rundt til den modsatte side og giver en hæk på flere kilometer
    hq=np.round((np.concatenate([v for *_,v in HK])-(x0,y0))*20); assert hq.min()>=0 and hq.max()<65536,'en hæk ligger uden for det målte felt'
    JO.append(dict(navn=fn,felt=m['felt'],fliser=m['fliser'],daek=m['daekning'],lag={k:pak(v) for k,v in m['lag'].items()},kant=pak_kant(m.get('kant',{})),hn=enc(np.array([[len(v),c,round(b*100),round(hh*80)] for c,b,hh,v in HK],float).clip(0,255).astype('u1').T),
        hp=enc(np.diff(np.round((np.concatenate([v for *_,v in HK])-(x0,y0))*20).astype('i4'),axis=0,prepend=0).astype('<i2').T))); P0('målt jord',fn,'hække',len(HK),round(sum(LineString(v).length for *_,v in HK)/1000,1),'km',{k:sum(len(x) for x in v.values())//1024 for k,v in JO[-1]['lag'].items()},'KB')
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
for e in OSMB+L+V:
    n=tag(e,'name')
    if not n or tag(e,'highway','waterway','railway') or SKIP.search(n) or 'geometry' not in e and e['type']!='relation': continue
    f=flade(e)
    if f is None or f.is_empty or not VIS.contains(f.centroid) or n in sted: continue
    c=f.representative_point(); sted[n]=(n,round(c.x),round(c.y),0 if tag(e,'building') else 1 if tag(e,'natural')=='water' else 2,round(math.sqrt(f.area)))
ud['STED']=sorted(sted.values(),key=lambda s:-s[4]); ud['NAVNE']=navne; ud['RAMME']=[X0,X1,Y0,Y1,ST,Q]; ud['MIDTE']=CF['midte']; ud['NAVN']=CF['navn']; ud['SKEL']=int(os.path.exists(f'{HER}/../side/{BY}-skel.json')); P0('steder',len(sted),'vejnavne',len(navne))
json.dump(ud,open(UD,'w'),ensure_ascii=False,separators=(',',':')); P0('i alt KB',os.path.getsize(UD)//1024); print('største steder:',', '.join(s[0] for s in ud['STED'][:40]))
