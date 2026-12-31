# Måler højden på alt i et felt ud fra syv-otte lodrette fotos: et punkt ligger i den højde, hvor fotos taget fra forskellige steder viser det samme.
# Kør: python hoejder.py <by> <område> <felt> --noegle <fil>     Resultat: data/raa/<by>/felter/<område>_<felt>.npz med højde over jorden og et luftfoto uden biler
import sys,time,subprocess
from concurrent.futures import ThreadPoolExecutor
from foto import *
from scipy.ndimage import uniform_filter
KANT,ANT,STYK,TRIN=12,3,100,87; ST=.25   # feltet måles i ni stykker med en kant udenom, så de passer sammen
def kort(x0,y0,bx,by,Z0=-.6,Z1=11.,DZ=.15,W=5):
    x=x0+(np.arange(int(bx/ST))+.5)*ST; y=y0+(np.arange(int(by/ST))+.5)*ST; X,Y=np.meshgrid(x,y); Zg=jord(X,Y).astype(np.float32); E,N=til(X,Y); B=[]
    for f in lodrette(E,N,Zg,30,8):
        s=foto(f,1); u0,v0=s.ret(E,N,Zg+Z0); u1,v1=s.ret(E,N,Zg+Z1); a0,a1,b0,b1=[int(c) for c in(min(u0.min(),u1.min())-2,max(u0.max(),u1.max())+3,min(v0.min(),v1.min())-2,max(v0.max(),v1.max())+3)]; ir=s.klip(a0,b0,a1,b1,4)
        B.append((ir[...,:3].astype(np.float32).mean(-1),u0-a0,u1-a0,v0-b0,v1-b0,np.array(f['properties']['pers:perspective_center'][:2]),ir))
    if len(B)<3: raise SystemExit('For få lodrette fotos her')
    PA=[(i,j) for i in range(len(B)) for j in range(i+1,len(B)) if np.hypot(*(B[i][5]-B[j][5]))>250]; nz=int(round((Z1-Z0)/DZ))+1; C=np.zeros((nz,*X.shape),np.float32)
    for k in range(nz):
        w=k/(nz-1); g=[map_coordinates(b[0],[b[3]+w*(b[4]-b[3]),b[1]+w*(b[2]-b[1])],order=1,mode='nearest') for b in B]; m=[uniform_filter(h,W) for h in g]; d=[np.sqrt(np.maximum(uniform_filter(h*h,W)-n*n,0)+4.) for h,n in zip(g,m)]; R=np.stack([(uniform_filter(g[i]*g[j],W)-m[i]*m[j])/(d[i]*d[j]) for i,j in PA]); R.sort(0); C[k]=R[len(PA)//3:].mean(0)   # fotos, hvor stedet er skjult, tæller ikke med
    return x,y,Zg,C,Z0+np.arange(nz)*DZ,B
def udjaevn(C,p1=.05,p2=.25):   # glatter højderne langs fire retninger: kanter bliver stående, og støj forsvinder
    c=1-C; S_=np.zeros_like(c)
    def lang(c):
        L=np.empty_like(c); L[:,0]=c[:,0]
        for i in range(1,c.shape[1]): p=L[:,i-1]; mn=p.min(0); u=np.minimum(p,mn+p2); u[1:]=np.minimum(u[1:],p[:-1]+p1); u[:-1]=np.minimum(u[:-1],p[1:]+p1); L[:,i]=c[:,i]+u-mn
        return L
    S_+=lang(c); S_+=lang(c[:,::-1])[:,::-1]; t=c.transpose(0,2,1); S_+=lang(t).transpose(0,2,1); S_+=lang(t[:,::-1])[:,::-1].transpose(0,2,1); return S_
def stykke(x0,y0,ud):
    x,y,Zg,C,Z,B=kort(x0,y0,STYK,STYK); H=Z[udjaevn(C).argmin(0)]; w=(H-Z[0])/(Z[-1]-Z[0])
    V=np.stack([np.stack([map_coordinates(b[6][...,c].astype(np.float32),[b[3]+w*(b[4]-b[3]),b[1]+w*(b[2]-b[1])],order=1,mode='nearest') for c in range(4)],-1) for b in B])
    np.savez(ud,H=H.astype(np.float32),O=np.median(V,0).clip(0,255).astype(np.uint8),x=x,y=y)
def main(navn):
    x0,y0=felt(navn); ud=RAA+f'felter/{OMR}_{navn}'
    if os.path.exists(ud+'.npz'): print('højdekortet findes allerede'); return
    T=time.time(); liste(); noegle(); D=[(x0-KANT+i*TRIN,y0-KANT+j*TRIN,f'{ud}_{i}{j}.del.npz') for j in range(ANT) for i in range(ANT)]
    def koer(a): r=subprocess.run([sys.executable,__file__,BY,OMR,'stykke',*map(str,a),*(['--noegle',NFIL] if NFIL else [])],capture_output=True,text=True); return r.returncode and r.stderr[-600:]
    with ThreadPoolExecutor(max(1,min(6,(os.cpu_count() or 4)//2))) as ex: fejl=[f for f in (ex.map(koer,D) if NFIL else map(lambda a:stykke(*a),D)) if f]
    if fejl: raise SystemExit(fejl[0])
    n=int((FELT+2*KANT)/ST); H=np.zeros((n,n),np.float32); O=np.zeros((n,n,4),np.uint8); v=np.full((n,n),-1.)   # hvert punkt tages fra det stykke, hvor det ligger længst fra kanten
    for a,b,p in D:
        r=np.load(p); i,j=round((a-x0+KANT)/ST),round((b-y0+KANT)/ST); k=np.arange(r['H'].shape[0]); k=np.minimum(k,len(k)-1-k); k=np.minimum(*np.meshgrid(k,k)); s=(slice(j,min(n,j+len(k))),slice(i,min(n,i+len(k)))); q=(slice(0,s[0].stop-j),slice(0,s[1].stop-i)); m=k[q]>v[s]; v[s]=np.where(m,k[q],v[s]); H[s]=np.where(m,r['H'][q],H[s]); O[s]=np.where(m[...,None],r['O'][q],O[s]); r.close(); os.remove(p)
    np.savez_compressed(ud+'.npz',H=H,O=O,x=x0-KANT+(np.arange(n)+.5)*ST,y=y0-KANT+(np.arange(n)+.5)*ST); print('højdekort',navn,round(time.time()-T),'s')
if __name__=='__main__':
    if ARG[0]=='stykke': stykke(float(ARG[1]),float(ARG[2]),ARG[3])
    else: main(ARG[0])
