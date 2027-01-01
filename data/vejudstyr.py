# Gadelygter og vejskilte i et målt område. Kør: python vejudstyr.py <by> <område>     (efter vejting.py og striber.py; få sekunder, kræver ingen nøgle)
# Lygterne står, hvor de rigtigt står: masterne er målt i statens kort (GeoDanmark), og OpenStreetMap fortæller, hvilke der er lygter. Armen vender ind over den nærmeste vej, eller over stien, hvis der ikke er en vej.
# Skiltenes plads findes ikke i nogen af de åbne kort. De sættes efter reglerne for dansk afmærkning ud fra det, der er målt på vejen:
#   vigepligt ved hajtænder, fodgængerfelt på begge sider af stribefeltet, pil på enderne af en helle, busstop og byskilt fra OpenStreetMap, fart hvor grænsen skifter, og vejnavn på hjørnet, hvor en vej begynder.
# Resultat: data/veje/<område>_udstyr.json {"lygter": [[x, y, grader, slags]], "skilte": [[slags, x, y, grader, tekst]]}. grader er retningen mod uret fra øst: den vej, armen peger, eller den vej, skiltets forside vender.
# lygtens slags: 0 stor vej, 1 villavej, 2 sti, 3 to arme (på en midterhelle)
import sys,os,json,gzip,math,time,urllib.request,urllib.parse,collections
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Polygon,LineString,Point
from shapely.ops import unary_union
from shapely import STRtree,prepare
HER=os.path.dirname(os.path.abspath(__file__)); BY,OMR=sys.argv[1:3]; A_=sys.argv; sys.argv=['hent_geo.py',BY]; import hent_geo as hg; sys.argv=A_; import vejhoejde as vh
STORE={'motorway','trunk','primary','secondary','tertiary'}
def osm(x0,y0,b):
    p=f'{HER}/raa/{BY}/udstyr_{OMR}.json'
    if os.path.exists(p): return json.load(open(p))['elements']
    C=hg.C['midte']; f=lambda x,y:(C[0]+y/hg.KY,C[1]+x/hg.KX); a,c=f(x0-50,y0-50),f(x0+b+50,y0+b+50); bb=f'{a[0]:.5f},{a[1]:.5f},{c[0]:.5f},{c[1]:.5f}'
    q=f'[out:json][timeout:50];(node["highway"~"^(bus_stop|give_way|stop|street_lamp)$"]({bb});node["traffic_sign"]({bb});way["highway"]["maxspeed"]({bb}););out body geom;'
    for n in range(4):
        try: r=urllib.request.urlopen(urllib.request.Request(('https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter')[n%2],urllib.parse.urlencode({'data':q}).encode(),{'User-Agent':'vi-bygger-danmark'}),timeout=60).read(); E=json.loads(r)['elements']; open(p,'wb').write(r); return E
        except Exception as e: fejl=e; time.sleep(4)
    sys.exit(f'Kunne ikke hente fra OpenStreetMap: {fejl}')
def main():
    J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); x0,y0,b=J['felt']; E=osm(x0,y0,b); C=hg.C['midte']; xy=lambda e:np.array([(e['lon']-C[1])*hg.KX,(e['lat']-C[0])*hg.KY]); ind=lambda p:x0<p[0]<x0+b and y0<p[1]<y0+b
    fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); net={k:unary_union([fl(r) for r in J['vejnet'].get(k,[])]) for k in('asfalt','sti')}; AS=net['asfalt']; prepare(AS); T=json.load(open(f'{HER}/veje/{OMR}_ting.json')); ST=json.load(open(f'{HER}/veje/{OMR}_striber.json')); HE=[Polygon(np.array(h).reshape(-1,2)).buffer(0) for h in T['heller']]; HEU=unary_union(HE)
    HU=[Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0) for h in json.load(open(f'{HER}/huse/{OMR}.json',encoding='utf8'))['huse'].values() for d in h['dele'] if len(d.get('p',[]))>5]; HT=STRtree(HU)
    V=[v for v in json.load(open(f'{HER}/veje/{OMR}.json',encoding='utf8'))['veje'] if vh.slags(v)]; LV=[LineString(v['linje']) for v in V]; VT=STRtree(LV); kb=lambda v:vh.halv(v)-max(v.get('fortov') or [0]); gr=lambda d:int(round(math.degrees(math.atan2(d[1],d[0]))))%360
    def naer(p,r,slags=('vej','ind','sti')):   # den nærmeste vej, målt fra kørebanens kant: (afstand til kanten, vejens nummer, punktet på midterlinjen)
        q=Point(p); k=[(LV[i].distance(q)-kb(V[i]),i) for i in VT.query(q.buffer(r+8)) if vh.slags(V[i]) in slags]; k=min(k,default=None)
        return None if k is None or k[0]>r else (*k,np.array(LV[k[1]].interpolate(LV[k[1]].project(q)).coords[0]))
    def retning(i,p): s=LV[i].project(Point(p)); a,c=[np.array(LV[i].interpolate(s+d).coords[0]) for d in(-1.5,1.5)]; d=c-a; return d/max(1e-6,np.hypot(*d))
    def fri(p,n,g=.5):   # flyttes udad, til stedet er fri af kørebanen og ikke står i et hus
        for t in np.arange(0,12,.2):
            q=Point(np.asarray(p)+np.asarray(n)*t)
            if AS.distance(q)>=g and net['sti'].distance(q)>.05 and not len(HT.query(q.buffer(.35),predicate='intersects')): return np.array(q.coords[0])
        return None
    # ---------- lygter ----------
    M=np.array(T['master']); O=np.array([xy(e) for e in E if e['tags'].get('highway')=='street_lamp']); ly=[]; tal=collections.Counter()
    dm,_=cKDTree(O).query(M) if len(O) else (np.full(len(M),99),0); do,_=cKDTree(M).query(O); KA=[*[(p,d<3) for p,d in zip(M,dm)],*[(p,True) for p,d in zip(O,do) if d>=3]]
    sikre=cKDTree([p for p,ok in KA if ok])
    for p,ok in KA:
        if not ind(p): continue
        v=naer(p,9,('vej',)); s=naer(p,4,('sti','ind')); k=v if v and (not s or v[0]<4.5 or v[0]<s[0]+1) else s or v
        if not ok and (k is None or k[0]>3.5 or sikre.query(p)[0]<14): tal['mast, der ikke er en lygte']+=1; continue
        if k is None: k=naer(p,30)
        if k is None: tal['for langt fra en vej']+=1; continue
        d=k[2]-p; l=np.hypot(*d); d=d/l if l>.3 else np.array([1,0]); ty=2 if vh.slags(V[k[1]])=='sti' else 0 if V[k[1]]['type'] in STORE else 1
        if HEU.distance(Point(p))<.5 and ty<2: ty=3
        elif AS.distance(Point(p))<.4:   # få centimeter inde på kørebanen: ud på den anden side af kantstenen
            q=fri(p,-d,.4)
            if q is None: tal['står midt på vejen']+=1; continue
            p=q; tal['flyttet fri af kørebanen']+=1
        ly.append([round(float(p[0]),1),round(float(p[1]),1),gr(d),ty])
    tal.update({f'slags {i}':sum(l[3]==i for l in ly) for i in range(4)})
    # ---------- skilte ----------
    sk=[]; P=[]
    def skilt(slags,p,d,tekst=''):
        if p is None or not ind(p): return
        for q,s,t in P:
            if np.hypot(*(q-p))<(18 if s==slags and tekst==t and slags=='navn' else 2 if s==slags else 0) : return
        for _ in range(4):   # to skilte på samme sted får hver sin stander
            if all(np.hypot(*(q-p))>=.9 for q,_,_ in P): break
            p=p-np.array(d)*1.
        P.append((p,slags,tekst)); sk.append([slags,round(float(p[0]),2),round(float(p[1]),2),gr(d),*([tekst] if tekst else [])])
    tand=[]
    for m in ST['maerker']:
        if m['slags']=='tand':   # spidserne peger mod den, der skal holde tilbage. Skiltet står til højre for ham
            sp=np.array(m['spids'],float); koer=-sp; hj=np.array([koer[1],-koer[0]]); q=np.array(m['linje'],float); e=q[np.argmax(q@hj)]; tand.append(q.mean(0)); skilt('vige',fri(e+sp*.6,hj),sp)
        if m['slags']=='gang':
            c=np.array(m['midte'],float); k=naer(c,9,('vej','ind'))
            if k:
                u=retning(k[1],c)
                for t in(u,-u): hj=np.array([t[1],-t[0]]); skilt('gang',fri(c-t*2.1+hj*1.5,hj),-t)
    tt=cKDTree(tand) if tand else None
    for e in E:
        t=e.get('tags',{})
        if e['type']!='node': continue
        p=xy(e); h=t.get('highway')
        if h in('give_way','stop') and not(tt and tt.query(p)[0]<14):
            k=naer(p,3,('vej','ind'))
            if k: u=retning(k[1],p)*(-1 if t.get('direction')=='backward' else 1); hj=np.array([u[1],-u[0]]); skilt('vige' if h=='give_way' else 'stop',fri(p+hj*1.5,hj),-u)
        if h=='bus_stop' or t.get('traffic_sign')=='city_limit':
            k=naer(p,12,('vej',))
            if not k: continue
            u=retning(k[1],p)
            if h=='bus_stop':
                d=p-k[2]; l=np.hypot(*d)
                if l<.5: continue
                u=u if u[1]*d[0]-u[0]*d[1]>0 else -u; hj=d/l; skilt('bus',fri(p,hj),-u)
            else: u=u*(-1 if t.get('traffic_sign:direction')=='backward' else 1); hj=np.array([u[1],-u[0]]); skilt('by',fri(k[2]+hj*2,hj,1.2),-u,t.get('name',''))
    for h in HE:   # pilen "kør til højre" på begge ender af en helle midt på vejen
        r=np.array(h.minimum_rotated_rectangle.exterior.coords); a,c=r[1]-r[0],r[2]-r[1]; a,c=(a,c) if np.hypot(*a)>np.hypot(*c) else (c,a); L,W=np.hypot(*a),np.hypot(*c)
        if L<4 or W>4.5 or W<.8: continue
        u=a/L; m=np.array(h.centroid.coords[0]); k=naer(m,2,('vej',))
        if not k or abs(retning(k[1],m)@u)<.9: continue
        for t in(u,-u):
            s=next((m+t*d for d in np.arange(L/2-.7,0,-.3) if h.buffer(-.25).contains(Point(m+t*d))),None); skilt('pil',s,t)
    FA=[(e,int(e['tags']['maxspeed'])) for e in E if e['type']=='way' and e['tags'].get('maxspeed','').isdigit() and len(e.get('geometry',[]))>1 and e['tags']['highway'] in STORE|{'residential','unclassified'}]; EN=collections.defaultdict(list)
    for e,f in FA:
        G=[xy(q) for q in e['geometry']]
        for q,n in((G[0],G[1]),(G[-1],G[-2])): EN[tuple(np.round(q,1))].append((f,(n-q)/max(1e-6,np.hypot(*(n-q))),np.array(q)))
    for l in EN.values():   # farten skifter, hvor to stykker af den samme vej mødes
        if len(l)!=2 or l[0][0]==l[1][0] or l[0][1]@l[1][1]>-.8: continue
        for f,u,q in l: hj=np.array([u[1],-u[0]]); skilt('fart',fri(q+u*3+hj*2,hj),-u,str(f))
    KN=collections.defaultdict(set)
    for i,v in enumerate(V):
        if v.get('navn') and vh.slags(v) in('vej','ind'):
            for p in v['linje']: KN[tuple(np.round(p,1))].add(i)
    rang=lambda v:(0 if v['type'] in STORE else 1,-kb(v))
    for p,S in KN.items():   # vejnavnet står på hjørnet, hvor vejen går ud fra en anden
        N=collections.defaultdict(list)
        for i in S: N[V[i]['navn']].append(i)
        if len(N)<2: continue
        p=np.array(p); stor=min(N,key=lambda n:min(rang(V[i]) for i in N[n]))
        for n,I in N.items():
            if n==stor: continue
            for i in I:
                l=LV[i]; s=l.project(Point(p))
                for g in(1,-1):
                    w=kb(V[N[stor][0]])+2.2
                    if not 0<=s+g*(w+6)<=l.length: continue
                    a=np.array(l.interpolate(s+g*w).coords[0]); u=retning(i,a)*g; hj=np.array([-u[1],u[0]]); skilt('navn',fri(a+hj*kb(V[i]),hj,.9),hj,n); break
    json.dump(dict(kilde='Lygternes plads: GeoDanmark (CC BY 4.0) og OpenStreetMap (ODbL). Skiltene er sat efter reglerne og er ikke målt.',lygter=ly,skilte=sk),open(f'{HER}/veje/{OMR}_udstyr.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':')); print('lygter',len(ly),dict(tal)); print('skilte',len(sk),dict(collections.Counter(s[0] for s in sk)),'vejnavne',len({s[4] for s in sk if s[0]=='navn'}))
if __name__=='__main__': main()
