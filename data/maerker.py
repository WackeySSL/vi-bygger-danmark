# Måler de hvide striber på vejene og på store p-pladser med mørk asfalt i et felt: streger, båse, fodgængerfelter, bump og spærreflader. En stribe er lysere end asfalten rundt om på tre fotos på én gang.
# Kør: python maerker.py <by> <område> <felt> --noegle <fil>     Striberne lægges i data/felter/<område>/<felt>.json som "maerker": kanten af hver stribe i meter.
import sys,gzip,subprocess
from concurrent.futures import ThreadPoolExecutor
from foto import *
from scipy import ndimage as nd
from shapely.geometry import Polygon,box,MultiPoint,Point
from shapely.ops import unary_union
from shapely import contains_xy,STRtree
from contourpy import contour_generator
ST,DEL,KANT=.08,84,2.
def flader(slags,bb,pladser=True):   # vejene i udsnittet, og de store flader med mørk asfalt (asfalt.py): en p-plads har også striber
    J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); ud=[g for k in slags for g in map(fl,J['vejnet'].get(k,[])) if g.intersects(bb)]; p=f'{HER}/felter/{OMR}_asfalt.json'
    if pladser and 'asfalt' in slags and os.path.exists(p):
        pk=[q for q in json.load(open(p))['punkter'] if bb.buffer(150).contains(Point(q[0],q[1]))]
        if pk: ud+=[g for g in (fl(b[1:]) for b in J['belaegning'] if b[0]=='graa') if g.intersects(bb) and any(g.contains(Point(q[0],q[1])) for q in pk)]
    return unary_union(ud)
def paa_jorden(x0,y0,bx,by):   # de tre nærmeste lodrette fotos lagt fladt på jorden
    x=x0+(np.arange(int(round(bx/ST)))+.5)*ST; y=y0+(np.arange(int(round(by/ST)))+.5)*ST; X,Y=np.meshgrid(x,y); Z=jord(X,Y); h=hg.til(np.array([[x[0],y[0]],[x[-1],y[0]],[x[0],y[-1]]])); a,b=(X-x[0])/(x[-1]-x[0]),(Y-y[0])/(y[-1]-y[0]); E=h[0,0]+a*(h[1,0]-h[0,0])+b*(h[2,0]-h[0,0]); N=h[0,1]+a*(h[1,1]-h[0,1])+b*(h[2,1]-h[0,1]); ud=[]
    for f in lodrette(E,N,Z,20,3):
        s=foto(f); U,V=s.ret(E,N,Z); u0,v0=int(U.min())-2,int(V.min())-2; a=s.klip(u0,v0,int(U.max())+4,int(V.max())+4).astype(np.float32); ud.append(np.stack([map_coordinates(a[...,c],[V-v0,U-u0],order=1) for c in range(3)],-1))
    return x,y,np.array(ud)
def stykke(x0,y0):
    bb=box(x0-KANT,y0-KANT,x0+DEL+KANT,y0+DEL+KANT); vej=flader(('asfalt','sti'),bb).buffer(-.25)
    if vej.is_empty or not vej.intersects(bb): return []
    x,y,O=paa_jorden(x0-KANT,y0-KANT,DEL+2*KANT,DEL+2*KANT); X,Y=np.meshgrid(x,y); m=contains_xy(vej,X,Y); g=O.mean(-1); hv=[]
    for k in range(len(g)):   # lysere end asfalten rundt om, og uden farve
        l=np.where(m,g[k],np.nan)[::6,::6]; bg=nd.generic_filter(l,np.nanmedian,size=9,mode='nearest') if np.isfinite(l).any() else l; bg=nd.zoom(np.nan_to_num(bg,nan=150),(g[k].shape[0]/bg.shape[0],g[k].shape[1]/bg.shape[1]),order=1)[:g[k].shape[0],:g[k].shape[1]]; hv.append((g[k]-bg)*(O[k].max(-1)-O[k].min(-1)<34))
    d=np.median(np.array(hv),0)*m; lb,n=nd.label(nd.gaussian_filter(d,.8)>17,np.ones((3,3))); med=np.median(O,0); ud=[]
    for i,sl in enumerate(nd.find_objects(lb),1):
        q=lb[sl]==i; A=q.sum()*ST*ST
        if A<.09 or A>30: continue
        jj,ii=np.nonzero(q); p=np.c_[x[sl[1].start+ii],y[sl[0].start+jj]]; c=np.array(MultiPoint(p).buffer(ST/2).convex_hull.minimum_rotated_rectangle.exterior.coords)[:4]; e1,e2=np.hypot(*(c[1]-c[0])),np.hypot(*(c[2]-c[1])); L,W=max(e1,e2),min(e1,e2); fyld=A/(L*W); om=med[sl][nd.binary_dilation(q,iterations=6)&~q]; moerk=(om.mean(-1)<95).mean() if len(om) else 0
        if float(d[sl][q].mean())<20 or (moerk>.12 and L<6) or (W>1 and fyld>.8): continue   # biler har mørke ruder tæt på det hvide
        m_=c.mean(0)
        if not(x0<=m_[0]<x0+DEL and y0<=m_[1]<y0+DEL): continue   # ligger i nabostykket
        if fyld>.58 and W<.75: ud.append(np.round(c,2).ravel().tolist())
        elif A>1.2 or (fyld>.45 and L<3):   # tern, spærreflader og pile følger deres egen kant
            for l in contour_generator(x[sl[1].start]+(np.arange(q.shape[1]+2)-1)*ST,y[sl[0].start]+(np.arange(q.shape[0]+2)-1)*ST,np.pad(q.astype(float),1)).lines(.5):
                h=Polygon(l).buffer(0).simplify(.07) if len(l)>4 else Polygon()
                if h.geom_type=='Polygon' and h.area>.1: ud.append(np.round(np.array(h.exterior.coords)[:-1],2).ravel().tolist())
    return ud
def rens(M,bb):   # rigtige striber er lange og smalle, eller der står flere ens ved siden af hinanden. Lyse pletter på grus og fliser gør ikke
    A=flader(('asfalt',),bb).buffer(-.3); PP=flader(('asfalt',),bb).difference(flader(('asfalt',),bb,False)); G=[Polygon(np.array(q).reshape(-1,2)).buffer(0) for q in M]; I=[]; ud=[]   # PP: p-pladserne med mørk asfalt
    for g in G: c=np.array(g.minimum_rotated_rectangle.exterior.coords); a,b=np.hypot(*(c[1]-c[0])),np.hypot(*(c[2]-c[1])); I.append((max(a,b),min(a,b),g.area/max(a*b,.01)))
    T=STRtree(G)
    for q,g,(L,W,fyld) in zip(M,G,I):
        r=5 if L<4 else 14; ens=[j for j in T.query(g.buffer(r)) if G[j] is not g and G[j].distance(g)<r and .5<I[j][0]/L<2 and .5<I[j][1]/max(W,.05)<2]
        if not A.contains(g.centroid): ok=W<.35 and L<2.4 and len(ens)>=2
        elif W>=.42 and fyld>.45 and PP.contains(g.centroid): ok=False   # på en p-plads er en bred, tæt hvid plet en bil. En række båse hænger sammen som en kam og fylder kun lidt af sin firkant
        elif W<.42: ok=L>2.5 and (len(ens)>=1 or L>9) or len(ens)>=2
        elif L<1.3: ok=len(ens)>=3
        else: ok=len(ens)>=2 or (g.area>4 and fyld<.75 and len(T.query(g.buffer(12)))>5)
        if ok: ud.append(q)
    return ud
def main(navn):
    T=time.time(); x0,y0=felt(navn); D=[(x0+i*DEL,y0+j*DEL) for j in range(3) for i in range(3)]; liste(); noegle()
    def koer(a): r=subprocess.run([sys.executable,__file__,BY,OMR,'stykke',*map(str,a),*(['--noegle',NFIL] if NFIL else [])],capture_output=True,text=True); return json.loads(r.stdout) if not r.returncode else sys.exit(r.stderr[-600:])
    with ThreadPoolExecutor(max(1,min(int(os.environ.get('SAMTIDIGE',6)),(os.cpu_count() or 4)//2))) as ex: M=[q for r in (ex.map(koer,D) if NFIL else map(lambda a:stykke(*a),D)) for q in r]
    n=len(M); M=[q for q in rens(M,box(x0-20,y0-20,x0+FELT+20,y0+FELT+20)) if x0<=np.mean(q[::2])<x0+FELT and y0<=np.mean(q[1::2])<y0+FELT]; fil=f'{HER}/felter/{OMR}/{navn}.json'; os.makedirs(os.path.dirname(fil),exist_ok=True); J=json.load(open(fil)) if os.path.exists(fil) else {}; J.update(felt=[x0,y0,FELT],maerker=M); json.dump(J,open(fil,'w'),separators=(',',':')); print('striber',navn,n,'pletter,',len(M),'striber',round(time.time()-T),'s')
if __name__=='__main__':
    if ARG[0]=='stykke': import warnings; warnings.simplefilter('ignore'); print(json.dumps(stykke(float(ARG[1]),float(ARG[2]))))
    else: main(ARG[0])
