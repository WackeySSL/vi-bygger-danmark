# Måler husene i et område: omrids fra GeoDanmark, tage fra Skråfotos lodrette billeder.
# Kør: python tage.py horsens stensballe [fil med nøgle] [x,y,radius]     Uden sted måles hele området. Kør hent_geo.py og bygninger.py først.
# Sådan virker det: hvert hus er fotograferet ovenfra fra op til otte steder. Et punkt på taget ligger i den højde, hvor alle fotos viser det samme.
# Scriptet deler omridset i firkanter, prøver mange tagformer på dem og vælger den, som fotoene er mest enige om. Statens højde på tagkanten er med som støtte.
# Resultatet er data/raa/<by>/tage_<område>.json, som huse.py gør til data/huse/<område>.json.
import sys,os,json,gzip,math,time,hashlib,itertools
from concurrent.futures import ThreadPoolExecutor,ProcessPoolExecutor
import numpy as np
from scipy.ndimage import map_coordinates,uniform_filter,label
from shapely import contains_xy
from shapely.geometry import Polygon,box
from shapely.ops import unary_union
ARG=sys.argv[:]; sys.argv=[ARG[0],*(ARG[1:3] if len(ARG)>2 else ('horsens','stensballe'))]
import orto,hent_geo as hg
from former import drej,retning,net,storste
sys.argv=ARG; BY,OMR=(ARG[1:3] if len(ARG)>2 else ('horsens','stensballe')); RAA=orto.RAA; LAGER=os.environ.get('LAGER',RAA+'fotos/')   # felterne gemmes, så de kun hentes én gang
ST,DZ,ANTAL=.25,.12,8   # punkter for hver 25 cm, højder for hver 12 cm, højst otte fotos
t_=np.load(RAA+'terraen_'+OMR+'.npz'); G,gx,gy,gs=t_['G'],float(t_['x0']),float(t_['y0']),float(t_['st'])
jord=lambda x,y:map_coordinates(G,[(np.asarray(y,float)-gy)/gs,(np.asarray(x,float)-gx)/gs],order=1,mode='nearest')

# ---------- fotos ----------
class Foto(orto.Foto):
    def hent(s,k):
        if k in s.felt: return s.felt[k]
        f=f'{LAGER}{s.id}/{orto.NIV}_{k}.npy'
        if os.path.exists(f): a=np.load(f).astype(np.float32)
        else: a=super().hent(k)[...,:3].astype(np.float32).mean(-1); os.makedirs(os.path.dirname(f),exist_ok=True); np.save(f+f'.{os.getpid()}.npy',np.rint(a).astype(np.uint8)); os.replace(f+f'.{os.getpid()}.npy',f)
        s.felt[k]=a
        if len(s.felt)>90: s.felt.pop(next(iter(s.felt)))
        return a
FO={}; ALLE=[]; KEY=''
def start(noegle,fotos): global KEY,ALLE; KEY=noegle; ALLE=fotos
def foto(f):
    if f['id'] not in FO:
        for n in range(4):
            try: s=Foto(f,KEY); break
            except Exception:
                if n==3: raise
                time.sleep(2*(n+1))
        s.id=f['id']; FO[f['id']]=s
    return FO[f['id']]
def inden(f,E,N,Z):   # ligger hele huset på billedet?
    p=f['properties']; i=p['pers:interior_orientation']; c=np.array(p['pers:perspective_center']); q=np.array(p['pers:rotation_matrix']).reshape(3,3)@np.stack([E-c[0],N-c[1],np.full(E.shape,Z)-c[2]]); s=np.array(i['pixel_spacing'])*np.array(i['sensor_array_dimensions'])/2-.15; return (abs(i['focal_length']*q[0]/q[2])<s[0]).all() and (abs(i['focal_length']*q[1]/q[2])<s[1]).all()
def enighed(X,Y,z0,nz,w=5):   # (højde,y,x): hvor ens fotoene er, hvis taget ligger i den højde. 1 er helt ens
    q=hg.til(np.c_[X.ravel(),Y.ravel()]); E,N=q[:,0].reshape(X.shape),q[:,1].reshape(X.shape); hj=np.s_[[0,0,-1,-1],[0,-1,0,-1]]; L=[(np.hypot(E.mean()-c[0],N.mean()-c[1]),f) for f in ALLE for c in[f['properties']['pers:perspective_center']] if inden(f,E[hj],N[hj],z0)]
    L=[f for _,f in sorted(L,key=lambda t:t[0])[:ANTAL]]; z1=z0+(nz-1)*DZ; B=[]
    for f in L:
        s=foto(f); u0,v0=s.ret(E,N,np.full(E.shape,z0)); u1,v1=s.ret(E,N,np.full(E.shape,z1)); t=s.tb; a0,a1,b0,b1=min(u0.min(),u1.min()),max(u0.max(),u1.max())+2,min(v0.min(),v1.min()),max(v0.max(),v1.max())+2; i0,i1,j0,j1=int(max(0,a0//t)),int(min(s.nx-1,a1//t)),int(max(0,b0//t)),int(min((s.H-1)//t,b1//t)); a=np.zeros(((j1-j0+1)*t,(i1-i0+1)*t),np.float32)
        for j in range(j0,j1+1):
            for i in range(i0,i1+1): p=s.hent(j*s.nx+i); a[(j-j0)*t:(j-j0)*t+p.shape[0],(i-i0)*t:(i-i0)*t+p.shape[1]]=p
        c0,c1=int(max(0,a0-i0*t-2)),int(a1-i0*t+3); r0,r1=int(max(0,b0-j0*t-2)),int(b1-j0*t+3); B.append((a[r0:r1,c0:c1],u0-i0*t-c0,u1-i0*t-c0,v0-j0*t-r0,v1-j0*t-r0,np.array(f['properties']['pers:perspective_center'][:2])))
    P=[(i,j) for i,j in itertools.combinations(range(len(B)),2) if np.hypot(*(B[i][5]-B[j][5]))>300]; ud=np.zeros((nz,*X.shape),np.float32); F=[uniform_filter]
    for k in range(nz):
        q=k/(nz-1); g=[map_coordinates(a,[v0+q*(v1-v0),u0+q*(u1-u0)],order=1,mode='nearest') for a,u0,u1,v0,v1,_ in B]; m=[uniform_filter(h,w) for h in g]; d=[np.sqrt(np.maximum(uniform_filter(h*h,w)-n*n,0)+7.) for h,n in zip(g,m)]
        for i,j in P: ud[k]+=(uniform_filter(g[i]*g[j],w)-m[i]*m[j])/(d[i]*d[j])
    return ud/max(1,len(P)),len(B)

# ---------- former ----------
def profil(t,r,x,y):   # tagformens højde fra 0 til 1 i punkterne. r er firkanten x0,y0,x1,y1
    x0,y0,x1,y1=r; a,b=(x-x0)/(x1-x0),(y-y0)/(y1-y0)
    if t=='x': return 1-abs(2*b-1)   # ryg langs x
    if t=='y': return 1-abs(2*a-1)
    if t=='valm': m=min(x1-x0,y1-y0)/2; return np.minimum(np.minimum(x-x0,x1-x),np.minimum(y-y0,y1-y))/m
    return {'flad':lambda:np.zeros_like(a),'e0':lambda:a,'e1':lambda:1-a,'e2':lambda:b,'e3':lambda:1-b}[t]()
class Hus:
    def __init__(s,ringe,z):
        s.z=z; s.v=retning(ringe[0]); s.q=Polygon(drej(ringe[0],-s.v),[drej(h,-s.v) for h in ringe[1:]]).buffer(0)
        if s.q.geom_type!='Polygon': s.q=max(s.q.geoms,key=lambda g:g.area)
        s.g=float(np.median(jord(*np.asarray(ringe[0]).T))); s.net=net(s.q); s.ez=np.median(z[z<np.percentile(z,70)+.1]) if len(z) else s.g+2.7; s.ez=float(np.clip(s.ez,s.g+1.7,s.g+25)); s.hz=drej(ringe[0],-s.v)
    def maal(s):
        x0,y0,x1,y1=s.q.bounds; x=np.arange(x0-.75+ST/2,x1+.75,ST); y=np.arange(y0-.75+ST/2,y1+.75,ST); X,Y=np.meshgrid(x,y); q=drej(np.stack([X,Y],-1),s.v); s.b0=s.g+1.4; top=max(s.ez,float(s.z.max()) if len(s.z) else 0)+max(3.,min(6.5,.62*min(x1-x0,y1-y0)))+.5; nz=int((top-s.b0)/DZ)+2; C,s.n=enighed(q[...,0],q[...,1],s.b0,nz)
        C=(C+.5*np.pad(C[1:],((0,1),(0,0),(0,0)),'edge')+.5*np.pad(C[:-1],((1,0),(0,0),(0,0)),'edge'))/2; k=contains_xy(s.q.buffer(-.3) if s.q.area>30 else s.q,X,Y); s.x,s.y,s.C=X[k],Y[k],C[:,k]; s.nz=nz; s.max=float(s.C.max(0).mean()) if k.any() else 0; s.a=ST*ST
    def ezr(s,r):   # statens højde på tagkanten langs firkanten (det lave af den)
        d=np.maximum(np.maximum(r[0]-s.hz[:,0],s.hz[:,0]-r[2]),np.maximum(r[1]-s.hz[:,1],s.hz[:,1]-r[3])); z=s.z[d<.6]; return float(np.clip(np.percentile(z,35),s.g+1.6,s.g+25)) if len(z) else s.ez
    def slaa(s,H,k): i=(H-s.b0)/DZ; j=np.clip(np.rint(i).astype(int),0,s.nz-1); return s.C[j,k]
    def proev(s,r,k,typer=('flad','x','y','valm','e0','e1','e2','e3'),ezr=None):   # bedste højder for hver tagform. k: de punkter, der tæller
        if len(k)<8: return []
        k_=k[::max(1,len(k)//500)]; x,y=s.x[k_],s.y[k_]; ez=s.ezr(r) if ezr is None else ezr; ud=[]; W=dict(x=r[3]-r[1],y=r[2]-r[0],valm=min(r[2]-r[0],r[3]-r[1]))
        for t in typer:
            f=profil(t,r,x,y); w=W.get(t,0)/2 or (r[2]-r[0] if t in('e0','e1') else r[3]-r[1])
            R=np.zeros(1) if t=='flad' else np.arange(.18*w,1.25*w,max(.12,.04*w)) if t in W else np.arange(.05*w,.55*w,max(.12,.03*w)); R=R[R<=7.5]; e=np.arange(max(s.g+1.5,ez-1.1),ez+(1.3 if t!='flad' else 1.7),.12)
            if not len(R): continue
            straf=lambda e,R:.04*np.minimum(abs(e-ez),1.5)+.12*np.clip(abs(e-ez)-.35,0,1)+(0 if t=='flad' else .03+.12*np.maximum(0,R/w-1)+(.05*np.maximum(0,.3-R/w) if t in W else .03)+(.02 if t=='valm' else 0))
            EE,RR=np.meshgrid(e,R,indexing='ij'); S=s.slaa(EE[...,None]+RR[...,None]*f,np.broadcast_to(k_,(*EE.shape,len(k_)))).mean(-1)-straf(EE,RR); i,j=np.unravel_index(S.argmax(),S.shape); b=(float(S[i,j]),float(e[i]),float(R[j]))
            for de,dr in((.06,.08),(.03,.04)):   # finere
                c=[(b[1]+a*de,max(0,b[2]+q*dr)) for a in(-1,0,1) for q in((-1,0,1) if t!='flad' else (0,))]; v=[(float(s.slaa(e_+r_*f,k_).mean()-straf(e_,np.float64(r_))),e_,r_) for e_,r_ in c]; b=max([b]+v)
            ud.append(dict(t=t,r=list(map(float,r)),e=b[1],h=b[2],s=b[0]))
        return sorted(ud,key=lambda d:-d['s'])
    def i_(s,r): return np.where((s.x>=r[0])&(s.x<=r[2])&(s.y>=r[1])&(s.y<=r[3]))[0]
    def samlet(s,D):   # hvor enige fotoene er om hele taget: i hvert punkt tæller den del, der ligger øverst
        H=np.full(len(s.x),-1e3)
        for d in D: m=s.i_(d['r']) if 'poly' not in d else np.where(contains_xy(d['poly'],s.x,s.y))[0]; H[m]=np.maximum(H[m],d['e']+d['h']*profil(d['t'],d['r'],s.x[m],s.y[m]))
        v=np.where(H>-100,s.slaa(H,np.arange(len(H))),0.); return float(v.sum()*s.a)-1.3*len(D)-sum(d.get('straf',0) for d in D)
    def forlaeng(s,r,D):   # en fløj fortsætter ind under det tag, den støder op til
        r=list(r); fri=[1]*4
        for d in D:
            q=d['r']; o=lambda a:min(r[a+2],q[a+2])-max(r[a],q[a])
            for i,(af,ov) in enumerate(((abs(q[2]-r[0]),o(1)),(abs(q[3]-r[1]),o(0)),(abs(q[0]-r[2]),o(1)),(abs(q[1]-r[3]),o(0)))):
                if af<.5 and ov>.5*min(r[(i+1)%2+2]-r[(i+1)%2],q[(i+1)%2+2]-q[(i+1)%2]): fri[i]=0; d_=(q[2]-q[0]) if i%2==0 else (q[3]-q[1]); ryg_på_tværs=d['t'] in(('y','valm') if i%2==0 else ('x','valm')); r[i]+=(-1 if i<2 else 1)*(d_/2 if ryg_på_tværs else .3)
        return r,fri
    def loes(s,M,D,dybde=0):   # del felterne i M op i tage. Giver de bedste forslag som (score, dele)
        xs,ys,_=s.net; lab,n=label(M); ud=[(s.samlet(D) if D else 0,D)]
        if not n or dybde>5: return ud
        ar=np.outer(np.diff(ys),np.diff(xs)); j=1+int(np.argmax([ar[lab==i].sum() for i in range(1,n+1)])); K=lab==j; rest=M&~K; A=ar[K].sum()
        if A<2.2: return s.loes(rest,D,dybde)
        L=storste(K,xs,ys); f=lambda r:(xs[r[0]],ys[r[1]],xs[r[2]],ys[r[3]]); F=lambda r:(xs[r[2]]-xs[r[0]])*(ys[r[3]]-ys[r[1]]); L=[r for r in L if F(r)>.4*F(L[0])][:3 if dybde<2 else 1]; forslag=[]
        if len(storste(K,xs,ys))>1:   # hele stykket som ét fladt tag
            P=unary_union([box(xs[i],ys[a],xs[i+1],ys[a+1]) for a,i in zip(*np.where(K))]).buffer(0)
            if P.geom_type=='Polygon' and not P.interiors:
                k=np.where(contains_xy(P,s.x,s.y))[0]; q=s.proev(P.bounds,k,('flad',))
                if q: forslag.append(([dict(q[0],poly=P)],rest))
        for r in L:
            R=f(r); k=s.i_(R); R2,fri=s.forlaeng(R,D) if D else (R,None); q=s.proev(R2,k); Mr=M.copy(); Mr[r[1]:r[3],r[0]:r[2]]=False
            if not q: continue
            valg=[q[0]]+[p for p in q[1:4] if p['s']>q[0]['s']-.035][:1 if dybde==0 else 0]
            for p in valg: forslag.append(([p],Mr))
            if q[0]['s']<.8*s.C[:,k].max(0).mean()-.05 or not dybde:   # to forskellige tage i samme firkant?
                bedst=None
                for ax in(0,1):
                    l=R[ax+2]-R[ax]
                    if l<5.2 or R[(1-ax)+2]-R[1-ax]<2.2: continue
                    for c in np.arange(R[ax]+2.4,R[ax+2]-2.3,max(.5,l/16)):
                        r1,r2=list(R),list(R); r1[ax+2]=c; r2[ax]=c; ty=('flad','x','y'); a=s.proev(r1,s.i_(r1)[::3],ty); b=s.proev(r2,s.i_(r2)[::3],ty)
                        if a and b: v=(a[0]['s']*(c-R[ax])+b[0]['s']*(R[ax+2]-c))/l; bedst=max(bedst or (-9,),(v,ax,float(c)))
                if bedst and bedst[0]>q[0]['s']+.03:
                    _,ax,c=bedst; r1,r2=list(R),list(R); r1[ax+2]=c; r2[ax]=c; a=s.proev(r1,s.i_(r1)); b=s.proev(r2,s.i_(r2))
                    if a and b:
                        if a[0]['e']+a[0]['h']<b[0]['e']+b[0]['h']: a,b=b,a; r1,r2=r2,r1
                        r3,_=s.forlaeng(r2,[a[0]]); b=s.proev(r3,s.i_(r2)) or b; forslag.append(([a[0],b[0]],Mr))
        T=[]
        for N,m in forslag: T+=s.loes(m,D+N,dybde+1)[:2]
        return sorted(T or ud,key=lambda t:-t[0])
    def find(s):
        s.maal(); skaev=s.net is None or min(s.net[2].shape)>14
        if not skaev: xs,ys,M=s.net; P=unary_union([box(xs[i],ys[a],xs[i+1],ys[a+1]) for a,i in zip(*np.where(M))]); skaev=P.area<4 or P.symmetric_difference(s.q).area>.13*s.q.area
        if skaev:   # skæve og runde huse: ét fladt tag i husets egen form, eller en firkant hvis den passer
            k=np.arange(len(s.x)); b=s.q.bounds; q=s.proev(b,k,('flad',)); D=[dict(q[0],poly=s.q.simplify(.15))] if q else [dict(t='flad',r=list(b),e=s.ez,h=0.,s=0.,poly=s.q.simplify(.15))]; sc=s.samlet(D)
            if s.q.area>.8*(b[2]-b[0])*(b[3]-b[1]):
                q=s.proev(b,k)
                if q and s.samlet([q[0]])>sc: D=[q[0]]; sc=s.samlet(D)
        else: sc,D=s.loes(M,[])[0]
        if not D: D=[dict(t='flad',r=list(s.q.bounds),e=s.ez,h=0.,s=0.,poly=s.q)]
        return dict(v=s.v,g=s.g,n=s.n,a=s.q.area,sc=sc/max(s.q.area,1),mx=s.max,dele=[{**{k:(round(v,3) if isinstance(v,float) else [round(q,3) for q in v] if k=='r' else v) for k,v in d.items() if k!='poly'},**(dict(poly=np.round(np.array(d['poly'].exterior.coords)[:-1],3).tolist()) if 'poly' in d else {})} for d in D])
def flok(L):
    ud=[]
    for i,ringe,z in L:
        try: ud.append((i,Hus([np.array(r) for r in ringe],np.array(z)).find()))
        except Exception as e: ud.append((i,dict(fejl=repr(e)[:200])))
    return ud
def main():
    T=time.time(); n=hg.noegle(ARG[3] if len(ARG)>3 else None,'https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections'); B=json.load(open(RAA+f'bygninger_{OMR}.json'))['huse']; la0,lo0=orto.C['midte']; c=np.array([b['r'][0][0] for b in B])
    if len(ARG)>4: x,y,r=map(float,ARG[4].split(',')); valgt=[i for i in range(len(B)) if abs(c[i,0]-x)<r and abs(c[i,1]-y)<r]
    else: valgt=list(range(len(B)))
    bb=[lo0+(c[valgt,0].min()-900)/orto.KX,la0+(c[valgt,1].min()-900)/orto.KY,lo0+(c[valgt,0].max()+900)/orto.KX,la0+(c[valgt,1].max()+900)/orto.KY]; F=[f for f in json.loads(orto.aabn(f'https://api.dataforsyningen.dk/rest/skraafoto_api/v2/collections/skraafotos{orto.AAR}/items?limit=1000&bbox='+','.join(f'{v:.5f}' for v in bb),n))['features'] if f['properties']['direction']=='nadir']
    valgt.sort(key=lambda i:(c[i,1]//160,c[i,0]*(1 if c[i,1]//160%2 else -1))); K=[[(i,B[i]['r'],B[i]['z']) for i in valgt[a:a+24]] for a in range(0,len(valgt),24)]; ud={}; print(len(valgt),'bygninger',len(F),'fotos',flush=True)
    with ProcessPoolExecutor(int(os.environ.get('N',6)),initializer=start,initargs=(n,F)) as ex:
        for j,r in enumerate(ex.map(flok,K),1):
            ud.update({str(i):v for i,v in r})
            if not j%20: print(f'{time.time()-T:5.0f}s',len(ud),flush=True)
    fil=RAA+f'tage_{OMR}.json' if len(ARG)<5 else os.environ.get('UD',RAA+f'tage_{OMR}_proeve.json'); json.dump(ud,open(fil,'w'),separators=(',',':')); print('Færdig',len(ud),'fejl',sum('fejl' in v for v in ud.values()),f'{time.time()-T:.0f}s'); [print(i,v['fejl']) for i,v in ud.items() if 'fejl' in v][:5]
if __name__=='__main__': main()
