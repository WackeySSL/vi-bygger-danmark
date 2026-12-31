# Lægger Skråfotos lodrette billeder fladt ned på terrænet, så man får et skarpt luftfoto af et område. Kør: python orto.py horsens stensballe [fil med nøgle]
# Skråfoto er CC BY 4.0 (DMI, Kort og Grunddata). Billedet ligger i data/raa/ og er kun til at måle på; det kommer ikke med i projektet.
# Henter kun de udsnit, der skal bruges, i 0,2 m pr. punkt. Lagene er rød, grøn, blå og nærinfrarød (grønne planter lyser kraftigt i det sidste).
import sys,os,io,json,math,struct,time,threading,urllib.request,urllib.parse
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
HER=os.path.dirname(os.path.abspath(__file__)); BY,OMR=sys.argv[1:3]; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); RAA=f'{HER}/raa/{BY}/'; UD=RAA+'orto/'; ST=.2; NIV=1; AAR=2025; FL=250
sys.argv=[sys.argv[0],BY,*sys.argv[3:]]; from hent_geo import utm,fra,noegle as find_noegle
KX=111320*math.cos(math.radians(C['midte'][0]))*1.0023; KY=111340; tilbyd=lambda x,y:utm(C['midte'][0]+y/KY,C['midte'][1]+x/KX)
def aabn(url,noegle,r=None):
    h={'token':noegle,'User-Agent':'vi-bygger-danmark'}; h.update({'Range':f'bytes={r[0]}-{r[1]}'} if r else {})
    for n in range(5):
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=60) as s: return s.read()
        except Exception as e:
            if getattr(e,'code',0) in(401,403): sys.exit('Dataforsyningen siger nej til nøglen')
            time.sleep(1.5*(n+1))
    raise RuntimeError('intet svar')
class Foto:   # læser enkelte felter af et stort billede (cloud optimized GeoTIFF med JPEG-felter)
    def __init__(s,f,noegle):
        p=f['properties']; s.url=f['assets']['data']['href']; s.k=noegle; b=aabn(s.url,noegle,(0,65535)); o=struct.unpack('<I',b[4:8])[0]; s.laas=threading.Lock(); s.felt={}
        for _ in range(NIV+1):
            n=struct.unpack('<H',b[o:o+2])[0]; t={struct.unpack('<H',b[o+2+12*i:o+4+12*i])[0]:struct.unpack('<HII',b[o+4+12*i:o+14+12*i]) for i in range(n)}; o=struct.unpack('<I',b[o+2+12*n:o+6+12*n])[0]
        tal=lambda k:t[k][2]&65535 if t[k][0]==3 else t[k][2]; arr=lambda k:struct.unpack(f'<{t[k][1]}I',(b[t[k][2]:t[k][2]+4*t[k][1]] if t[k][2]+4*t[k][1]<=len(b) else aabn(s.url,noegle,(t[k][2],t[k][2]+4*t[k][1]-1)))) if t[k][1]>1 else (t[k][2],)
        s.B,s.H,s.tb=tal(256),tal(257),tal(322); s.o,s.n=arr(324),arr(325); s.tab=b[t[347][2]:t[347][2]+t[347][1]]; s.nx=math.ceil(s.B/s.tb)
        i=p['pers:interior_orientation']; s.C=np.array(p['pers:perspective_center']); s.R=np.array(p['pers:rotation_matrix']).reshape(3,3); s.f=i['focal_length']; s.pp=i['principal_point_offset']; s.px=i['pixel_spacing'][0]*i['sensor_array_dimensions'][0]/s.B
    def ret(s,E,N,Z):   # punkt i landet -> plads i billedet
        q=np.stack([E-s.C[0],N-s.C[1],Z-s.C[2]]).reshape(3,-1); q=s.R@q; x,y=-s.f*q[0]/q[2]+s.pp[0],-s.f*q[1]/q[2]+s.pp[1]; return (s.B/2+x/s.px-.5).reshape(E.shape),(s.H/2-y/s.px-.5).reshape(E.shape)
    def hent(s,k):
        with s.laas:
            if k in s.felt: return s.felt[k]
        d=aabn(s.url,s.k,(s.o[k],s.o[k]+s.n[k]-1)); a=255-np.asarray(Image.open(io.BytesIO(s.tab[:-2]+d[2:])))   # de fire lag ligger omvendt, når PIL læser dem
        with s.laas: s.felt[k]=a
        return a
    def smp(s,u,v,m):
        u0,u1,v0,v1=[int(q) for q in(u[m].min(),u[m].max()+2,v[m].min(),v[m].max()+2)]; t=s.tb; i0,i1,j0,j1=max(0,u0//t),min(s.nx-1,u1//t),max(0,v0//t),min((s.H-1)//t,v1//t); a=None
        for j in range(j0,j1+1):
            for i in range(i0,i1+1):
                q=s.hent(j*s.nx+i); a=np.zeros(((j1-j0+1)*t,(i1-i0+1)*t,q.shape[2]),np.uint8) if a is None else a; a[(j-j0)*t:(j-j0+1)*t,(i-i0)*t:(i-i0+1)*t][:q.shape[0],:q.shape[1]]=q
        return np.stack([map_coordinates(a[...,c],[v[m]-j0*t,u[m]-i0*t],order=1,output=np.float32) for c in range(a.shape[2])],-1)
def main():
    noegle=find_noegle(sys.argv[2] if len(sys.argv)>2 else None,'https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections'); T=time.time(); os.makedirs(UD,exist_ok=True)
    q=np.load(RAA+'terraen_'+OMR+'.npz'); G,gx,gy,gs=q['G'],float(q['x0']),float(q['y0']),float(q['st']); br=int(os.environ.get('BR',round((G.shape[0]-1)*gs))); n=int(FL/ST)
    la0,lo0=C['midte']; bb=[lo0+(gx-300)/KX,la0+(gy-300)/KY,lo0+(gx+br+300)/KX,la0+(gy+br+300)/KY]
    d=json.loads(aabn(f'https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections/skraafotos{AAR}/items?limit=500&bbox='+','.join(f'{v:.5f}' for v in bb),noegle)); F=[f for f in d['features'] if f['properties']['direction']=='nadir']; P=np.array([f['properties']['pers:perspective_center'][:2] for f in F]); print(len(F),'lodrette billeder',flush=True); json.dump(np.c_[fra(P),[f['properties']['pers:perspective_center'][2] for f in F]].round(1).tolist(),open(RAA+'orto_kamera.json','w'))   # hvor flyet hang
    fotos={}; laas=threading.Lock(); valgt=[tuple(map(int,a.split(','))) for a in os.environ.get('FELTER','').split()] or [(i,j) for j in range(int(br//FL)) for i in range(int(br//FL))]
    def foto(i):
        with laas:
            if i not in fotos: fotos[i]=Foto(F[i],noegle)
            return fotos[i]
    def felt(ij):
        i,j=ij; f=UD+f'{OMR}_{i}_{j}.npy'
        if os.path.exists(f): return ij,1.
        x=gx+i*FL+(np.arange(n)+.5)*ST; y=gy+j*FL+(np.arange(n)+.5)*ST; X,Y=np.meshgrid(x,y); Z=map_coordinates(G,[(Y-gy)/gs,(X-gx)/gs],order=1,mode='nearest'); h=np.array([tilbyd(a,b) for a,b in((x[0],y[0]),(x[-1],y[0]),(x[0],y[-1]))]); a,b=(X-x[0])/(x[-1]-x[0]),(Y-y[0])/(y[-1]-y[0]); E=h[0,0]+a*(h[1,0]-h[0,0])+b*(h[2,0]-h[0,0]); N=h[0,1]+a*(h[1,1]-h[0,1])+b*(h[2,1]-h[0,1])
        ud=np.zeros((n,n,4),np.uint8); D=np.stack([np.hypot(E-p[0],N-p[1]) if np.hypot(E.mean()-p[0],N.mean()-p[1])<900 else np.full(E.shape,1e9,np.float32) for p in P]); v=D.argmin(0); ok=np.zeros((n,n),bool)
        for k in np.unique(v):   # hvert punkt tages fra det billede, der hænger mest lodret over det
            s=foto(k); m=v==k; u_,v_=s.ret(E,N,Z); m&=(u_>1)&(v_>1)&(u_<s.B-2)&(v_<s.H-2)
            if m.any(): ud[m]=s.smp(u_,v_,m)[...,:4].clip(0,255); ok|=m
        np.save(f+'.tmp.npy',ud); os.replace(f+'.tmp.npy',f)
        return ij,ok.mean()
    with ThreadPoolExecutor(6) as ex:
        for k,(ij,o) in enumerate(ex.map(felt,valgt)): print(*ij,round(float(o),3),round(time.time()-T),'s',flush=True) if k%12==0 or len(valgt)<9 else 0
if __name__=='__main__': main()
