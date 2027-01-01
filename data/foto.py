# Fælles for hoejder.py, maerker.py og ark.py: skråfotos i fuld skarphed (10 cm pr. punkt) og jordens højde i et målt område.
# Alle tre køres som: python <script>.py <by> <område> ... --noegle <fil med nøgle>     Uden --noegle spørges der efter nøglen.
# Skråfoto er CC BY 4.0 (DMI, Kort og Grunddata). Udsnittene gemmes i data/raa/<by>/fotolager/, så de kun hentes én gang. Mappen må slettes.
import sys,os,io,json,math,threading,time,urllib.request
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
NFIL=None
if '--noegle' in sys.argv: i=sys.argv.index('--noegle'); NFIL=sys.argv[i+1]; del sys.argv[i:i+2]
HER=os.path.dirname(os.path.abspath(__file__)); BY,OMR=sys.argv[1:3]; ARG=sys.argv[3:]; RAA=f'{HER}/raa/{BY}/'; FELT=250
_a=sys.argv; sys.argv=['orto.py',BY,OMR]; import orto,hent_geo as hg; sys.argv=_a
_K=None
def noegle():   # hentes først, når der er brug for den
    global _K
    if _K is None: _K=hg.noegle(NFIL,'https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections')
    return _K
t_=np.load(RAA+f'terraen_{OMR}.npz'); G0,GX,GY,GS=t_['G'],float(t_['x0']),float(t_['y0']),float(t_['st']); BRED=(G0.shape[0]-1)*GS
def jord(X,Y): return map_coordinates(G0,[(np.asarray(Y,float)-GY)/GS,(np.asarray(X,float)-GX)/GS],order=1,mode='nearest')
def felt(navn): i,j=map(int,navn.split('_')); return GX+i*FELT,GY+j*FELT   # feltets sydvestlige hjørne. "7_2" er nummer 7 mod øst og 2 mod nord, talt fra 0
def liste():   # alle fotos, der dækker området: lodrette og fra fire sider
    p=RAA+f'fotos_{OMR}.json'
    if os.path.exists(p): return json.load(open(p))
    q=hg.C['midte']; bb=[q[1]+(GX-300)/hg.KX,q[0]+(GY-300)/hg.KY,q[1]+(GX+BRED+300)/hg.KX,q[0]+(GY+BRED+300)/hg.KY]; u=f'https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections/skraafotos{orto.AAR}/items?limit=500&bbox='+','.join(f'{v:.5f}' for v in bb); ud=[]
    while u: d=json.loads(orto.aabn(u,noegle())); ud+=d['features']; u=next((l['href'] for l in d.get('links',[]) if l['rel']=='next'),None) if d['features'] else None
    ud=[dict(id=f['id'],properties={k:v for k,v in f['properties'].items() if k in('direction','datetime') or k.startswith('pers:')},assets=dict(data=dict(href=f['assets']['data']['href']))) for f in ud]; json.dump(ud,open(p,'w')); return ud
class Foto(orto.Foto):
    def __init__(s,f,niv=0):   # niv 0 er fuld skarphed, 1 er halv
        orto.NIV=niv; super().__init__(f,noegle()); s.id=f['id']; s.niv=niv
    def hent(s,k):
        p=f'{RAA}fotolager/{s.niv}_{s.id}_{k}'   # .jpg er bidden, som den blev hentet. .webp er ældre bidder, pakket uden tab
        for e in('.jpg','.webp'):
            try: b=open(p+e,'rb').read(); a=s.pak_ud(b); os.utime(p+e); return a   # os.utime: det, der er brugt for nylig, bliver liggende
            except (FileNotFoundError,OSError): pass
        try: return np.load(p+'.npy')
        except (FileNotFoundError,ValueError,EOFError): pass
        d=orto.aabn(s.url,s.k,(s.o[k],s.o[k]+s.n[k]-1)); b=s.tab[:-2]+d[2:]; a=s.pak_ud(b); t=f'{p}.{os.getpid()}_{__import__("threading").get_ident()}.tmp'; open(t,'wb').write(b); os.replace(t,p+'.jpg'); return a
    @staticmethod
    def pak_ud(b): im=Image.open(io.BytesIO(b)); a=np.asarray(im); return 255-a if im.mode=='CMYK' else a
    def klip(s,u0,v0,u1,v1,lag=3):   # et rent udsnit af fotoet
        u0,v0,u1,v1=[int(round(q)) for q in(u0,v0,u1,v1)]; t=s.tb; ud=np.zeros((v1-v0,u1-u0,lag),np.uint8)
        for j in range(max(0,v0//t),min((s.H-1)//t,v1//t)+1):
            for i in range(max(0,u0//t),min(s.nx-1,u1//t)+1):
                q=s.hent(j*s.nx+i); a0,b0=max(u0,i*t),max(v0,j*t); a1,b1=min(u1,i*t+q.shape[1]),min(v1,j*t+q.shape[0])
                if a1>a0 and b1>b0: ud[b0-v0:b1-v0,a0-u0:a1-u0]=q[b0-j*t:b1-j*t,a0-i*t:a1-i*t,:lag]
        return ud
def sol(f):   # hvor solen stod, da fotoet blev taget: enhedsvektor (øst, nord, op). Bruges til at se, hvilke vægge der var i sol
    import datetime; t=datetime.datetime.fromisoformat(f['properties']['datetime'].replace('Z','+00:00')); d=t.timetuple().tm_yday; h=t.hour+t.minute/60+t.second/3600; g=2*math.pi/365*(d-1+(h-12)/24)
    eq=229.18*(.000075+.001868*math.cos(g)-.032077*math.sin(g)-.014615*math.cos(2*g)-.040849*math.sin(2*g)); de=.006918-.399912*math.cos(g)+.070257*math.sin(g)-.006758*math.cos(2*g)+.000907*math.sin(2*g)-.002697*math.cos(3*g)+.00148*math.sin(3*g)
    la,lo=math.radians(hg.C['midte'][0]),hg.C['midte'][1]; w=math.radians((h*60+eq+4*lo)/4-180); return np.array([-math.cos(de)*math.sin(w),math.cos(la)*math.sin(de)-math.sin(la)*math.cos(de)*math.cos(w),math.sin(la)*math.sin(de)+math.cos(la)*math.cos(de)*math.cos(w)])
_F={}
def foto(f,niv=0):
    k=(f['id'],niv)
    if k not in _F: _F[k]=Foto(f,niv)
    return _F[k]
def ser(f,E,N,Z,kant=60):   # hvor et punkt ligger på fotoet, uden at hente noget. Er det uden for, er svaret None
    p=f['properties']; i=p['pers:interior_orientation']; R=np.array(p['pers:rotation_matrix']).reshape(3,3); c=p['pers:perspective_center']; q=R@np.array([E-c[0],N-c[1],Z-c[2]])
    if q[2]>=0: return None
    x,y=-i['focal_length']*q[0]/q[2]+i['principal_point_offset'][0],-i['focal_length']*q[1]/q[2]+i['principal_point_offset'][1]; w,h=[a*b/2 for a,b in zip(i['pixel_spacing'],i['sensor_array_dimensions'])]; m=kant*i['pixel_spacing'][0]
    return (x,y) if abs(x)<w-m and abs(y)<h-m else None
def til(X,Y): q=hg.til(np.c_[np.ravel(X),np.ravel(Y)]); return q[:,0].reshape(np.shape(X)),q[:,1].reshape(np.shape(X))
def lodrette(E,N,Z,kant,antal):   # de lodrette fotos, der hænger tættest på og ser hele firkanten
    hj=[(0,0),(0,-1),(-1,0),(-1,-1)]; return [f for *_,f in sorted([(np.hypot(E.mean()-c[0],N.mean()-c[1]),f['id'],f) for f in liste() if f['properties']['direction']=='nadir' for c in[f['properties']['pers:perspective_center']] if all(ser(f,E[h],N[h],Z[h],kant) for h in hj)],key=lambda t:t[:2])[:antal]]
os.makedirs(RAA+'fotolager',exist_ok=True); os.makedirs(RAA+'felter',exist_ok=True)
