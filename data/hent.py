# Henter rådata til en by. Kør: python hent.py horsens     (byen beskrives i byer/horsens.json)
# Kilder: OpenStreetMap via Overpass (ODbL), Danmarks Højdemodel via Mapterhorn, trækroner fra Meta/WRI (CC BY 4.0).
# Rådata lægges i raa/<by>/ og skal ikke med i projektet. Kør derefter: python byg.py horsens
import sys,os,json,math,gzip,io,time,struct,zlib,http.client,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
HER=os.path.dirname(os.path.abspath(__file__)); BY=sys.argv[1]; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); UD=f'{HER}/raa/{BY}/'; os.makedirs(UD,exist_ok=True)
LA0,LO0=C['midte']; HX,HY=C['halv']; KX=111320*math.cos(math.radians(LA0))*1.0023; KY=111340; UA={'User-Agent':'vi-bygger-danmark/1.0'}; T0=time.time(); hentet=[0]
sig=lambda *a:print(f'{time.time()-T0:5.1f}s',*a,flush=True)
def boks(m): return LA0-(HY+m)/KY,LO0-(HX+m)/KX,LA0+(HY+m)/KY,LO0+(HX+m)/KX   # syd, vest, nord, øst med m meter ekstra
def ny(navn): # hent kun det, der mangler. Slet filen for at hente den igen
    if os.path.exists(UD+navn) and '--igen' not in sys.argv: sig(navn,'findes allerede'); return False
    return True

# ---------- OpenStreetMap ----------
OP=['https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter']
def osm(navn,q):
    if not ny(navn): return
    for n in range(4):
        u=OP[n%2]
        try:
            b=urllib.request.urlopen(urllib.request.Request(u,data=urllib.parse.urlencode({'data':q}).encode(),headers={**UA,'Accept-Encoding':'gzip'}),timeout=170); g=b.read(); hentet[0]+=len(g)
            r=gzip.decompress(g) if b.headers.get('Content-Encoding')=='gzip' else g; d=json.loads(r)
            if 'error' in d.get('remark',''): raise RuntimeError(d['remark'][:120])
            if not d['elements']: raise RuntimeError('tomt svar')
            with gzip.open(UD+navn,'wb') as f: f.write(r)
            sig(navn,len(d['elements']),'stk.',round(len(g)/1e6,1),'MB'); return
        except Exception as e: sig(navn,'prøver igen:',repr(e)[:140]); time.sleep(8)
    raise SystemExit(f'Kunne ikke hente {navn} fra OpenStreetMap. Prøv igen om lidt.')
def kort():
    b=lambda m:','.join(f'{v:.4f}' for v in boks(m)); a,k=b(60),b(900)
    osm('byg.json.gz',f'[out:json][timeout:150];way["building"]({a});out tags geom qt;')
    osm('land.json.gz',f'[out:json][timeout:150];(way["highway"]({a});way["railway"="rail"]({a});way["waterway"]({a});way["landuse"]({a});way["natural"]({a});way["leisure"]({a});way["amenity"]({a});way["natural"="coastline"]({k}););out tags geom qt;')
    osm('rel.json.gz',f'[out:json][timeout:150];(relation["building"]({a});relation["landuse"]({a});relation["natural"~"^(water|wood|scrub|wetland|grassland|beach|sand)$"]({a});relation["leisure"]({a});relation["amenity"~"^(school|parking)$"]({a}););out body geom qt;') # sammensatte former: skal hentes med "body", ellers mangler omridset

# ---------- terræn: ét punkt pr. 6,25 m ----------
def terraen():
    if not ny('terraen.npz'): return
    z=13; n=2**z*512; px=lambda lo:(lo+180)/360*n; py=lambda la:(1-np.arcsinh(np.tan(np.radians(la)))/np.pi)/2*n; s,v,o,e=boks(700); x0,x1,y0,y1=int(px(v))//512,int(px(e))//512,int(py(o))//512,int(py(s))//512
    A=np.zeros(((y1-y0+1)*512,(x1-x0+1)*512),np.float32)
    def g(t):
        for i in range(4):
            try: b=urllib.request.urlopen(urllib.request.Request(f'https://tiles.mapterhorn.com/{z}/{t[0]}/{t[1]}.webp',headers=UA),timeout=30).read(); hentet[0]+=len(b); return t,np.array(Image.open(io.BytesIO(b)).convert('RGB')).astype(np.float32)
            except Exception as ex: fejl=ex; time.sleep(1+i)
        raise SystemExit(f'Kunne ikke hente terræn {t}: {fejl}')
    with ThreadPoolExecutor(6) as ex:
        for (x,y),a in ex.map(g,[(x,y) for x in range(x0,x1+1) for y in range(y0,y1+1)]): A[(y-y0)*512:(y-y0+1)*512,(x-x0)*512:(x-x0+1)*512]=a[...,0]*256+a[...,1]+a[...,2]/256-32768
    from scipy.ndimage import map_coordinates
    xs=np.arange(-HX-600,HX+601,6.25); ys=np.arange(-HY-600,HY+601,6.25); I,J=np.meshgrid(px(LO0+xs/KX)-x0*512-.5,py(LA0+ys/KY)-y0*512-.5); G=map_coordinates(A,[J,I],order=1)
    np.savez_compressed(UD+'terraen.npz',G=np.round(G,2),x0=xs[0],y0=ys[0],st=6.25); sig('terræn',(x1-x0+1)*(y1-y0+1),'fliser, fra',round(float(G.min()),1),'til',round(float(G.max()),1),'m')

# ---------- fint terræn: ét punkt pr. meter i de områder, der er målt efter foto ----------
def fint():
    omr=C.get('fint_terraen')
    if not omr or not ny('fint.npz'): return
    from scipy.ndimage import map_coordinates
    z=16; n=2**z*512; px=lambda x:(LO0+np.asarray(x)/KX+180)/360*n; py=lambda y:(1-np.arcsinh(np.tan(np.radians(LA0+np.asarray(y)/KY)))/np.pi)/2*n; ud={}
    def g(t):
        for i in range(4):
            try: b=urllib.request.urlopen(urllib.request.Request(f'https://tiles.mapterhorn.com/{z}/{t[0]}/{t[1]}.webp',headers=UA),timeout=30).read(); hentet[0]+=len(b); return t,np.array(Image.open(io.BytesIO(b)).convert('RGB')).astype(np.float32)
            except Exception as ex: fejl=ex; time.sleep(1+i)
        raise SystemExit(f'Kunne ikke hente fint terræn {t}: {fejl}')
    for k,(x0,y0,x1,y1) in enumerate(omr):
        a,b,c,d=int(px(x0-20))//512,int(px(x1+20))//512,int(py(y1+20))//512,int(py(y0-20))//512; A=np.zeros(((d-c+1)*512,(b-a+1)*512),np.float32)
        with ThreadPoolExecutor(6) as ex:
            for (x,y),q in ex.map(g,[(x,y) for x in range(a,b+1) for y in range(c,d+1)]): A[(y-c)*512:(y-c+1)*512,(x-a)*512:(x-a+1)*512]=q[...,0]*256+q[...,1]+q[...,2]/256-32768
        I,J=np.meshgrid(px(np.arange(x0,x1+.5))-a*512-.5,py(np.arange(y0,y1+.5))-c*512-.5); ud[f'G{k}']=map_coordinates(A,[J,I],order=1).astype(np.float32)
    np.savez_compressed(UD+'fint.npz',**ud); sig('fint terræn',[v.shape for v in ud.values()])

# ---------- trækroner: filen har én stribe pr. række (0,67 m), så vi nøjes med hver fjerde ----------
VAERT='dataforgood-fb-data.s3.amazonaws.com'; STI='/forests/v1/alsgedi_global_v6_float/chm/'; N=65536; SPRING=4
class Linje: # én forbindelse, der genbruges
    c=None
    def __call__(s,p,a,b):
        for i in range(5):
            try:
                if not s.c: s.c=http.client.HTTPSConnection(VAERT,timeout=30)
                s.c.request('GET',p,headers={**UA,'Range':f'bytes={a}-{b}'}); r=s.c.getresponse(); d=r.read()
                if r.status==404: return None
                if r.status not in(200,206): raise OSError(r.status)
                hentet[0]+=len(d); return d
            except Exception as ex: fejl=ex; s.c=None; time.sleep(.5+i)
        raise SystemExit(f'Kunne ikke hente trækroner: {fejl!r}')
def kroner():
    if not ny('kroner.npz'): return
    fx=lambda lo:(lo+180)/360*512; fy=lambda la:(1-math.asinh(math.tan(math.radians(la)))/math.pi)/2*512; s,v,o,e=boks(20); X0,X1,Y0,Y1=int(fx(v)*N),int(fx(e)*N),int(fy(o)*N),int(fy(s)*N); raek=np.arange(Y0,Y1+1,SPRING); A=np.zeros((len(raek),X1-X0+1),np.uint8)
    for tx in range(X0//N,X1//N+1):
        for ty in range(Y0//N,Y1//N+1):
            p=STI+''.join(str(((tx>>i)&1)+2*((ty>>i)&1)) for i in range(8,-1,-1))+'.tif'; l=Linje(); h=l(p,0,65535)
            if h is None: sig('ingen trækort for flise',tx,ty); continue
            le='<' if h[:2]==b'II' else '>'; big=struct.unpack(le+'H',h[2:4])[0]==43; off=struct.unpack(le+('Q' if big else 'I'),h[8:16] if big else h[4:8])[0]; k,m=(8,20) if big else (2,12); q=h[off:] if off<60000 else l(p,off,off+8191); T={}
            for i in range(struct.unpack(le+('Q' if big else 'H'),q[:k])[0]): u=q[k+i*m:k+(i+1)*m]; T[struct.unpack(le+'H',u[:2])[0]]=(struct.unpack(le+'H',u[2:4])[0],struct.unpack(le+('Q' if big else 'I'),u[-8:] if big else u[-4:])[0])
            j=np.nonzero(raek//N==ty)[0]; r=raek[j]-ty*N; xa,xb=max(X0-tx*N,0),min(X1-tx*N,N-1)
            def tabel(t): w={3:2,4:4,16:8}[T[t][0]]; return np.frombuffer(l(p,T[t][1]+w*int(r[0]),T[t][1]+w*(int(r[-1])+1)-1),{2:'u2',4:'u4',8:'u8'}[w])
            of,an=tabel(273),tabel(279)
            def tag_(g):
                li=Linje(); ud=[]
                for i in g:
                    a,n_=int(of[r[i]-r[0]]),int(an[r[i]-r[0]]); d=zlib.decompressobj(); f=1 if xb>N*.6 else min(1,xb/N*1.6+.05); n1=max(200,int(n_*f)); b=d.decompress(li(p,a,a+n1-1))
                    if len(b)<=xb and n1<n_: b+=d.decompress(li(p,a+n1,a+n_-1))
                    ud.append((i,np.cumsum(np.frombuffer(b[:xb+1],np.uint8),dtype=np.uint8)[xa:]))
                return ud
            with ThreadPoolExecutor(16) as ex:
                for ud in ex.map(tag_,[range(i,min(i+40,len(r))) for i in range(0,len(r),40)]):
                    for i,b in ud: A[j[i],xa+tx*N-X0:xa+tx*N-X0+len(b)]=b
            sig('trækroner, flise',tx,ty,len(r),'rækker')
    np.savez_compressed(UD+'kroner.npz',A=A,x0=X0,y0=Y0,spring=SPRING); sig('trækroner',A.shape,'træer på',round(float((A>2).mean()*100),1),'% af arealet')

if __name__=='__main__':
    with ThreadPoolExecutor(4) as ex:
        for f in [ex.submit(g) for g in(kort,terraen,fint,kroner)]: f.result()
    sig('Færdig. Hentet',round(hentet[0]/1e6,1),'MB til',os.path.relpath(UD))
