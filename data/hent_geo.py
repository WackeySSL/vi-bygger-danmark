# Henter de opmålte streger til en by: skel fra Matriklen og bygninger, vejkanter, hegn og træer fra GeoDanmark (begge CC BY 4.0).
# Kør: python hent_geo.py horsens [fil med nøgle] [slags ...]     Nævnes der slags (fx bygning), hentes kun de. Uden fil spørger scriptet efter nøglen. Den bliver aldrig gemt.
# Nøglen er gratis: auth.dataforsyningen.dk/manage/keys, med adgang til Matrikelkortet. Ligger der flere nøgler i filen, bruges den første, der virker.
# Dataforsyningens kort kan tegnes som streger (SVG) i stedet for et billede, så hver streg kommer med på centimeter.
# Resultatet er data/raa/<by>/geo.json.gz: for hver slags en liste med streger som øst og nord i meter fra byens midte. Filen er ikke med i projektet.
import sys,os,re,json,gzip,math,time,getpass,urllib.request,urllib.parse,urllib.error
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from scipy.spatial import cKDTree
from shapely import Polygon,STRtree,box,clip_by_rect,line_merge,multilinestrings,linestrings,simplify,get_parts,unary_union
HER=os.path.dirname(os.path.abspath(__file__)); BY=sys.argv[1] if len(sys.argv)>1 else 'horsens'; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); UD=f'{HER}/raa/{BY}/geo.json.gz'
KX=111320*math.cos(math.radians(C['midte'][0]))*1.0023; KY=111340; W='https://api.dataforsyningen.dk/wms/forvaltning2'
LAG=dict(skel='Matrikelskel',vejskel='OptagetVej',vejkant='Vejkant_Adresse-byggessag',hegn='Hegn_natur',traadhegn='Traadhegn',trae='Trae',bygning='Bygning_Teknik'); FELT,PX,KANT=1000,8000,200   # felternes størrelse i meter, og hvor fint de tegnes. Bygninger hentes med en kant, så de kommer hele med
def utm(la,lo):   # bredde og længde til EPSG:25832 (UTM zone 32)
    a,f,k=6378137.,1/298.257222101,.9996; e2=f*(2-f); ep=e2/(1-e2); p=np.radians(la); l=np.radians(np.asarray(lo)-9); s,c,t=np.sin(p),np.cos(p),np.tan(p); N=a/np.sqrt(1-e2*s*s); T,Cc,A=t*t,ep*c*c,l*c
    M=a*((1-e2/4-3*e2**2/64-5*e2**3/256)*p-(3*e2/8+3*e2**2/32+45*e2**3/1024)*np.sin(2*p)+(15*e2**2/256+45*e2**3/1024)*np.sin(4*p)-35*e2**3/3072*np.sin(6*p))
    return 5e5+k*N*(A+(1-T+Cc)*A**3/6+(5-18*T+T*T+72*Cc-58*ep)*A**5/120),k*(M+N*t*(A*A/2+(5-T+9*Cc+4*Cc*Cc)*A**4/24+(61-58*T+T*T+600*Cc-330*ep)*A**6/720))
til=lambda q:np.stack(utm(C['midte'][0]+q[:,1]/KY,C['midte'][1]+q[:,0]/KX),1)   # meter fra byens midte til UTM
def fra(p):   # og tilbage igen: et godt gæt, som rettes, til det passer på millimeter
    J=np.linalg.inv((til(np.array([[500.,0],[0,500.]]))-til(np.zeros((1,2))))/500); q=(p-til(np.zeros((1,2))))@J
    for _ in range(3): q=q+(p-til(q))@J
    return q
def kortfil(omr,lag,felter=()):   # et lag fra statens kortfil (bygninger.py henter den): [(geometri i meter fra byens midte, {felt: værdi})]. Lagene hedder fx vejkant, vejmidte, helle, chikane, parkering, mast og nedloebsrist
    import sqlite3,shapely
    c=sqlite3.connect(f'file:{HER}/raa/{BY}/geodanmark_{omr}.gpkg?mode=ro',uri=True); ud=[]
    for b,*r in c.execute(f'select geometri{"".join(","+f for f in felter)} from "{lag}"'):
        if b: ud.append((shapely.transform(shapely.force_2d(shapely.from_wkb(b[8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]:])),fra),dict(zip(felter,r))))
    return ud
def noegle(fil,adresse):   # den første nøgle i filen, der har adgang til adressen
    for k in (open(fil).read() if fil else getpass.getpass('Sæt nøglen ind og tryk Enter (den vises ikke): ')).split():
        try: urllib.request.urlopen(urllib.request.Request(adresse,headers={'token':k,'User-Agent':'vi-bygger-danmark'}),timeout=60).close(); return k
        except urllib.error.HTTPError as e:
            if e.code not in(401,403): raise
    sys.exit('Ingen af nøglerne har adgang. En ny laves gratis på auth.dataforsyningen.dk/manage/keys.')
def felt(a):
    k,navn,x,y=a; o=KANT if navn=='bygning' else 0; F=FELT+2*o; x-=o; y-=o; n_=PX*F//FELT; q=dict(service='WMS',version='1.3.0',request='GetMap',layers=LAG[navn],styles='',crs='EPSG:25832',bbox=f'{x},{y},{x+F},{y+F}',width=n_,height=n_,format='image/svg+xml',transparent='TRUE')
    for n in range(4):
        try: t=urllib.request.urlopen(urllib.request.Request(W+'?'+urllib.parse.urlencode(q),headers={'token':k,'User-Agent':'vi-bygger-danmark'}),timeout=90).read().decode(); break
        except (urllib.error.URLError,TimeoutError) as e:
            if n==3 or getattr(e,'code',500) in(401,403): raise
            time.sleep(3*(n+1))
    if '<svg' not in t: raise RuntimeError(t[:200])
    ud=[]; hele=[]
    for d in re.findall(r'<path[^>]* d="([^"]+)"',t):
        if navn=='trae': p=np.array(re.findall(r'-?[\d.]+',d),float).reshape(-1,2); ud.append(p.mean(0)[None]); continue
        if o: hele.append([q for q in(np.array(re.findall(r'-?[\d.]+',s),float).reshape(-1,2) for s in d.split('M')[1:]) if len(q)>2]); continue
        for s in d.split('M')[1:]: p=np.array(re.findall(r'-?[\d.]+',s),float).reshape(-1,2); ud+=[np.r_[p,p[:1]] if 'Z' in s else p]
    m=lambda p:np.c_[x+p[:,0]*FELT/PX,y+F-p[:,1]*FELT/PX]; return navn,[m(p) for p in ud] if not o else [[m(p) for p in h] for h in hele],(x+o,y+o,x+o+FELT,y+o+FELT)
def saml(L):   # stykkerne fra felterne sættes sammen til hele streger
    g=[e for l,r in L for p in l if len(p)>1 for e in get_parts(clip_by_rect(linestrings(p),*r)) if e.geom_type=='LineString' and e.length>.02]
    if not g: return []
    P=[np.array(e.coords) for e in g]; A=np.concatenate(P); par=np.arange(len(A)); T=cKDTree(A).query_pairs(.04,output_type='ndarray')
    for i,j in T[np.lexsort((T[:,1],T[:,0]))]: par[j]=min(par[j],par[i])   # punkter, der ligger oven i hinanden, bliver til ét
    A=A[par[par]]; S=set(); n=0
    for p in P: q=[tuple(v) for v in A[n:n+len(p)]]; n+=len(p); S|={(min(a,b),max(a,b)) for a,b in zip(q,q[1:]) if a!=b}
    return [np.array(e.coords) for e in get_parts(simplify(line_merge(multilinestrings([list(s) for s in S])),.03))]
def bygninger(L):   # hele omrids med gårdrum. Hver bygning tages fra det felt, dens midte ligger i; de få, der rammer kanten, sættes sammen
    ud=[]; halve=[]
    for l,r in L:
        k=box(r[0]-KANT,r[1]-KANT,r[2]+KANT,r[3]+KANT).buffer(-.3)
        for h in l:
            if not h: continue
            g=Polygon(h[0],h[1:]).buffer(0)
            if g.area<1: continue
            if not k.contains(g): halve.append(g); continue
            c=g.centroid; ud+=[g] if r[0]<=c.x<r[2] and r[1]<=c.y<r[3] else []
    T=STRtree(ud)
    for g in get_parts(unary_union(halve)) if halve else []:   # kun dem, der ikke allerede er kommet hele med
        if g.area>3 and sum(g.intersection(ud[i]).area for i in T.query(g))<.3*g.area: ud.append(g)
    return [p for g in ud for p in get_parts(simplify(g,.03)) if p.geom_type=='Polygon' and p.area>1]
def main():
    T=time.time(); kun=sys.argv[3:]; k=noegle(sys.argv[2] if len(sys.argv)>2 else None,W+'?service=WMS&request=GetCapabilities'); hx,hy=C['halv']; h=til(np.array([[a*hx,b*hy] for a in(-1,1) for b in(-1,1)],float)); x0,y0=np.floor(h.min(0)/FELT).astype(int)*FELT; x1,y1=h.max(0)
    A=[(k,n,int(x),int(y)) for n in kun or LAG for x in np.arange(x0,x1,FELT) for y in np.arange(y0,y1,FELT)]; R={n:[] for n in kun or LAG}; print(len(A),'felter',flush=True)
    with ThreadPoolExecutor(6) as ex:
        for i,(n,l,r) in enumerate(ex.map(felt,A),1):
            R[n].append((l,r))
            if not i%200: print(f'{time.time()-T:5.0f}s',i,flush=True)
    ud=json.load(gzip.open(UD,'rt',encoding='utf8')) if kun and os.path.exists(UD) else {}
    for n,L in R.items():
        if n=='bygning': S=bygninger(L); ud[n]=[[np.round(fra(np.array(q.coords)),2).ravel().tolist() for q in(p.exterior,*p.interiors)] for p in S]; print(f'{time.time()-T:5.0f}s',n,len(S),flush=True); continue
        S=[p for l,r in L for p in l if r[0]<=p[0,0]<r[2] and r[1]<=p[0,1]<r[3]] if n=='trae' else saml(L); ud[n]=[np.round(fra(p),2).ravel().tolist() for p in S]; print(f'{time.time()-T:5.0f}s',n,len(S),flush=True)
    os.makedirs(os.path.dirname(UD),exist_ok=True); gzip.open(UD,'wt',encoding='utf8').write(json.dumps({**ud,'kilde':'Matriklen og GeoDanmark, CC BY 4.0'},separators=(',',':'))); print('Færdig:',os.path.getsize(UD)//1024,'KB. Nøglen er ikke gemt.')
if __name__=='__main__': main()
