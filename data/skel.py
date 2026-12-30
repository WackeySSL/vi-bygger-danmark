# Laver skel til en by ud fra en GeoJSON-fil med jordstykker. Kør: python skel.py horsens jordstykker.geojson
# Jordstykkerne kommer fra Matriklen (CC BY 4.0) på datafordeler.dk, som kræver en gratis nøgle. Nøglen må aldrig ligge i projektet.
# Koordinaterne skal være bredde- og længdegrad (EPSG:4326).
import sys,json,os,math
from shapely.geometry import shape,box,LineString
from shapely.ops import linemerge,unary_union
HER=os.path.dirname(os.path.abspath(__file__)); BY,FIL=sys.argv[1:3]; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); la0,lo0=C['midte']; HX,HY=C['halv']; KX=111320*math.cos(math.radians(la0))*1.0023; KY=111340
ramme=box(lo0-HX/KX,la0-HY/KY,lo0+HX/KX,la0+HY/KY); kant=set(); numre=[]; tag=lambda p,*k:next((p[x] for x in k if p.get(x) not in(None,'')),None)
r6=lambda c:(round((c[0]-lo0)*1e6),round((c[1]-la0)*1e6))
for f in json.load(open(FIL,encoding='utf8'))['features']:
    g=shape(f['geometry']); x0,y0,x1,y1=g.bounds
    if abs(x1)>180 or abs(y1)>90: sys.exit('Koordinaterne er ikke bredde- og længdegrad. Hent filen i EPSG:4326.')
    if not g.intersects(ramme): continue
    for p in (g.geoms if hasattr(g,'geoms') else [g]):
        for ring in [p.exterior,*p.interiors]:
            q=[r6(c) for c in ring.coords]; kant|={(min(a,b),max(a,b)) for a,b in zip(q,q[1:]) if a!=b}   # et skel mellem to grunde tegnes kun én gang
    p=f.get('properties',{}); nr=tag(p,'matrikelnummer','matrikelnr','Matrikelnummer'); ar=tag(p,'registreretAreal','registreretareal','RegistreretAreal'); c=g.representative_point()
    if nr: numre.append([*r6((c.x,c.y)),str(nr),round(float(ar)) if ar else 0])
if not kant: sys.exit('Ingen af jordstykkerne ligger på byens kort')
m=linemerge([LineString(k) for k in kant]); streger=[[round(v) for c in l.coords for v in c] for l in (m.geoms if hasattr(m,'geoms') else [m])]
ud=f'{HER}/../side/{BY}-skel.json'; json.dump(dict(midte=[la0,lo0],kilde='Matriklen, CC BY 4.0',streger=streger,numre=numre),open(ud,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
by=f'{HER}/../side/{BY}.json'
if os.path.exists(by): b=json.load(open(by,encoding='utf8')); b['SKEL']=1; json.dump(b,open(by,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))   # siden viser nu valget "Vis skel"
print(len(numre),'jordstykker,',len(kant),'stykker skel,',os.path.getsize(ud)//1024,'KB')
