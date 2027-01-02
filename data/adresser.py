# Laver listen over adresser til siden ud fra OpenStreetMap (ODbL). Kør: python adresser.py horsens     (--igen henter den forfra)
# Resultatet er side/<by>-adresser.json, og siden kan så skrive adressen på et hus, man trykker på. Der er kun vej, nummer, postnummer og sted, ingen navne på mennesker.
# veje: [vej, postnummer, by, kommune, numre, øst, nord]. Øst og nord er milliontedele af en grad fra byens midte, som i filen med skel.
import sys,os,json,gzip,re,time,urllib.request,urllib.parse
HER=os.path.dirname(os.path.abspath(__file__)); BY=sys.argv[1]; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); la0,lo0=C['midte']; HX,HY=C['halv']; RAA=f'{HER}/raa/{BY}/adr.json.gz'
import math
KX=111320*math.cos(math.radians(la0))*1.0023; KY=111340
if not os.path.exists(RAA) or '--igen' in sys.argv:
    q=f'[out:json][timeout:150];node["addr:street"]["addr:housenumber"]({la0-HY/KY:.5f},{lo0-HX/KX:.5f},{la0+HY/KY:.5f},{lo0+HX/KX:.5f});out body qt;'
    for n,u in enumerate(['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter']*2):
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,data=urllib.parse.urlencode({'data':q}).encode(),headers={'User-Agent':'vi-bygger-danmark/1.0'}),timeout=170).read(); d=json.loads(b)
            if 'error' in d.get('remark','') or not d['elements']: raise RuntimeError(d.get('remark','tomt svar')[:120])
            break
        except Exception as e: print('prøver igen:',repr(e)[:140]); time.sleep(8)
    else: sys.exit('Kunne ikke hente adresser fra OpenStreetMap. Prøv igen om lidt.')
    os.makedirs(os.path.dirname(RAA),exist_ok=True)
    with gzip.open(RAA,'wb') as f: f.write(b)
V={}; nr=lambda s:(int((re.match(r'\d+',s) or ['0'])[0]),s)
for e in json.load(gzip.open(RAA,'rt',encoding='utf8'))['elements']:
    t=e['tags']; x,y=round((e['lon']-lo0)*1e6),round((e['lat']-la0)*1e6)
    if 'addr:street' not in t or 'addr:housenumber' not in t or abs(x*KX/1e6)>HX or abs(y*KY/1e6)>HY: continue
    V.setdefault((t['addr:street'],t.get('addr:postcode',''),t.get('addr:city',''),t.get('addr:municipality','')),{})[t['addr:housenumber'].upper()]=(x,y)
if not V: sys.exit('Ingen adresser på byens kort')
ud=f'{HER}/../side/{BY}-adresser.json'; L=[]
for k in sorted(V): n=sorted(V[k],key=nr); L.append([*k,n,[V[k][i][0] for i in n],[V[k][i][1] for i in n]])
json.dump(dict(midte=[la0,lo0],kilde='OpenStreetMaps bidragydere, ODbL',veje=L),open(ud,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print(sum(len(v[4]) for v in L),'adresser på',len(L),'veje,',os.path.getsize(ud)//1024,'KB')
