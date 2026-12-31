# Laver skel til siden ud fra de streger, hent_geo.py har hentet fra Matriklen (CC BY 4.0). Kør: python skel.py horsens
# Resultatet er side/<by>-skel.json, og siden viser så valget "Vis skel". Tallene er milliontedele af en grad fra byens midte.
import sys,os,json,gzip,math
HER=os.path.dirname(os.path.abspath(__file__)); BY=sys.argv[1]; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); la0,lo0=C['midte']; HX,HY=C['halv']; KX=111320*math.cos(math.radians(la0))*1.0023; KY=111340; streger=[]
for r in json.load(gzip.open(f'{HER}/raa/{BY}/geo.json.gz','rt'))['skel']:
    p=list(zip(r[::2],r[1::2]))
    if any(abs(x)<HX and abs(y)<HY for x,y in p): streger.append([v for x,y in p for v in(round(x/KX*1e6),round(y/KY*1e6))])
if not streger: sys.exit('Ingen skel på byens kort')
ud=f'{HER}/../side/{BY}-skel.json'; json.dump(dict(midte=[la0,lo0],kilde='Matriklen, CC BY 4.0',streger=streger,numre=[]),open(ud,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
by=f'{HER}/../side/{BY}.json'
if os.path.exists(by): b=json.load(open(by,encoding='utf8')); b['SKEL']=1; json.dump(b,open(by,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
print(len(streger),'streger,',os.path.getsize(ud)//1024,'KB')
