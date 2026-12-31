# Gør målingerne fra tage.py til huse på kortet: data/huse/<område>.json. Kør: python huse.py horsens stensballe     (hent orto.py først, det giver tagenes farver)
# Hvert hus er en eller flere dele med hver sit tag. Målene er decimeter: p er væggenes hjørner, z er væggens top over havet, r er tagets rejsning, f er tagets farve, s er solceller.
# Huse, der er bygget i hånden (skolen og hallen fx), har stadig deres eget nummer og højden e over jorden. De bliver stående, og målte tage samme sted springes over.
import sys,os,json,math
import numpy as np
import skaerm as sk
from PIL import Image
from scipy.ndimage import label,binary_opening,binary_closing
from shapely import STRtree,contains_xy
from shapely.geometry import Polygon,Point,box
BY,OMR=sys.argv[1:3]; HER=os.path.dirname(os.path.abspath(__file__)); RAA=f'{HER}/raa/{BY}/'; FIL=f'{HER}/huse/{OMR}.json'; C=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8'))
B=json.load(open(RAA+f'bygninger_{OMR}.json'))['huse']; T=json.load(open(sys.argv[3] if len(sys.argv)>3 else RAA+f'tage_{OMR}.json')); GL=json.load(open(FIL,encoding='utf8'))['huse']
t_=np.load(RAA+f'terraen_{OMR}.npz'); OX,OY=float(t_['x0']),float(t_['y0']); FL,ST=250,.2   # luftfotoets felter
UDH,GAVL=.42,.33   # statens omrids er tagets kant; væggen står så meget længere inde
drej=lambda p,v:(lambda q,c,s:np.stack([q[...,0]*c-q[...,1]*s,q[...,0]*s+q[...,1]*c],-1))(np.asarray(p,float),math.cos(v),math.sin(v))
dm=lambda P:[int(round(v*10)) for p in P for v in p]; hx=lambda c:'#%02x%02x%02x'%tuple(int(np.clip(round(float(v)),0,255)) for v in c); rgb=lambda h:np.array([int(h[i:i+2],16) for i in(1,3,5)],float)

# ---------- farver fra luftfotoet ----------
F={}
def foto(x,y):   # farven i punkterne (rød, grøn, blå, nærinfrarød)
    ud=np.zeros((x.size,4),np.float32); x,y=x.ravel(),y.ravel(); i,j=((x-OX)//FL).astype(int),((y-OY)//FL).astype(int)
    for a,b in set(zip(i.tolist(),j.tolist())):
        f=RAA+f'orto/{OMR}_{a}_{b}.npy'
        if (a,b) not in F: F[a,b]=np.load(f,mmap_mode='r') if os.path.exists(f) else None
        if F[a,b] is None: continue
        k=(i==a)&(j==b); n=F[a,b].shape[0]; ud[k]=F[a,b][np.clip(((y[k]-OY-b*FL)/ST).astype(int),0,n-1),np.clip(((x[k]-OX-a*FL)/ST).astype(int),0,n-1)]
    return ud
KAM=np.array(json.load(open(RAA+'orto_kamera.json'))) if os.path.exists(RAA+'orto_kamera.json') else None
def paa_foto(x,y,h):   # et punkt h meter over jorden ses lidt forskudt på fotoet, væk fra det sted flyet hang
    if KAM is None: return x,y
    k=KAM[np.hypot(KAM[:,0]-x.mean(),KAM[:,1]-y.mean()).argmin()]; q=h/(k[2]-h); return x+(x-k[0])*q,y+(y-k[1])*q
def skaerm(c,t='flad'): return np.clip(sk.bag(np.clip(np.asarray(c[:3],float),40,235),1.04 if t=='flad' else 1.14),20,240)   # den farve, taget skal have i kortet for at ligne fotoet. Et skråt tag får mere lys end et fladt (målt på 200 tage)
def tagprøver(K,t,h0,h):   # fotoets farver i et net på taget: rækker fra a-b mod c-d. K er hjørnerne, h0 tagkantens højde over jorden og h rejsningen
    K=np.array(K); L,W=np.hypot(*(K[1]-K[0])),np.hypot(*(K[3]-K[0])); ns,nt=max(6,int(L/.25)),max(6,int(W/.25)); s,u=np.meshgrid((np.arange(ns)+.5)/ns,(np.arange(nt)+.5)/nt); P=K[0]+s[...,None]*(K[1]-K[0])+u[...,None]*(K[3]-K[0]); f=1-abs(2*u-1) if t in('saddel','valm') else u if t=='ensidig' else 0*u
    x,y=paa_foto(P[...,0],P[...,1],h0+h*f); return foto(x,y).reshape(nt,ns,4),L,W
def farve(px):   # tagets typiske farve uden skygge, planter og blanke pletter
    q=px[2:-2,2:-2].reshape(-1,4) if min(px.shape[:2])>7 else px.reshape(-1,4); q=q[q[:,:3].sum(1)>30]
    if len(q)<8: return None
    groen=(q[:,3]-q[:,0])/(q[:,3]+q[:,0]+8)>.12
    if groen.mean()>.6: return None
    q=q[~groen]; l=q[:,:3].mean(1); a,b=np.percentile(l,[45,88]); return np.median(q[(l>=a)&(l<=b)],0)[:3]
def solceller(px,L,W,t):   # mørke, blålige felter med lige kanter
    if t=='valm' or L*W<30: return []
    a=px[...,:3].astype(float); l=a.mean(2); bl=a[...,2]-a[...,0]; nt,ns=l.shape; da=L/ns*W/nt; ud=[]
    for si,(p,q) in enumerate([(0,nt)] if t!='saddel' else [(0,nt//2),(nt//2,nt)]):
        v,b=l[p:q],bl[p:q]; m,mb=np.median(v),np.median(b); M=(v<m-14)&(b>mb+9)&(b>-6)&(v<150); M=binary_opening(binary_closing(M,np.ones((3,5))),np.ones((3,5))); lb,n=label(M)
        for k in range(1,n+1):
            y,x=np.where(lb==k); y0,y1,x0,x1=y.min(),y.max()+1,x.min(),x.max()+1; ar=len(y)*da
            if ar<6 or len(y)<.74*(y1-y0)*(x1-x0) or ar>.82*(q-p)*ns*da: continue
            h=q-p; u0,u1=(y0/h,y1/h) if si==0 else (1-y1/h,1-y0/h); s_=[si,*(int(round(100*min(.96,max(.04,z)))) for z in(x0/ns,x1/ns,u0,u1))]
            if s_[2]-s_[1]>5 and s_[4]-s_[3]>12: ud.append(s_)
    return ud[:4]

# ---------- fra tag til hus ----------
P=[Polygon(b['r'][0],b['r'][1:]).buffer(0) for b in B]; TR=STRtree(P)
def ude(a,b,n,eget):   # er der fri luft uden for siden a-b? n peger udad
    q=[np.array(a)+(np.array(b)-a)*s+np.array(n)*.45 for s in(.2,.4,.5,.6,.8)]; return sum(not any(P[i].contains(Point(p)) for i in TR.query(Point(p))) for p in q)>=3
def dele(i):
    v=T[str(i)]; ud=[]; A=v['a']
    for d in v['dele']:
        x0,y0,x1,y1=d['r']; t,e,h=d['t'],d['e'],d['h']; b_,l_=x1-x0,y1-y0; e=max(e,v['g']+(1.9 if A<30 else 2.05))
        if min(b_,l_)<1.1 or b_*l_<3: continue
        if t in('x','y','valm') and d['s']<.1 and min(b_,l_)<3.4: t,h='flad',0
        if t=='flad' or h<.12:
            p=np.array(d['poly']) if 'poly' in d else np.array([(x0,y0),(x1,y0),(x1,y1),(x0,y1)]); K=drej(p,v['v']); K=K if Polygon(K).exterior.is_ccw else K[::-1]; q=dict(p=dm(K),t='flad',z=int(round(10*(e-.25)))); R=drej([(x0,y0),(x1,y0),(x1,y1),(x0,y1)],v['v']); R=R if b_>=l_ else np.roll(R,-1,0); px,L,W=tagprøver(R,'flad',e-v['g'],0); ud.append((q,px,L,W,Polygon(K).area)); continue
        r=[x0,y0,x1,y1]; rygx=t=='x' or t=='valm' and b_>=l_ or t in('e2','e3'); hl=h/((l_ if rygx else b_)/(1 if t[0]=='e' else 2)); løft=0.
        for k,(a,b,n) in enumerate((((x0,y0),(x0,y1),(-1,0)),((x0,y0),(x1,y0),(0,-1)),((x1,y0),(x1,y1),(1,0)),((x0,y1),(x1,y1),(0,1)))):
            if not ude(*drej([a,b],v['v']),drej(n,v['v']),i): continue
            fod=t=='valm' or (k%2==1)==rygx; ind=UDH if fod else GAVL; r[k]+=ind*(1 if k<2 else -1)
            if fod: løft=max(løft,ind*(h/(min(b_,l_)/2) if t=='valm' else hl))
        a0,c0,a1,c1=r; K={True:[(a0,c0),(a1,c0),(a1,c1),(a0,c1)],False:[(a1,c0),(a1,c1),(a0,c1),(a0,c0)]}[rygx]
        if t[0]=='e': K={'e0':[(a0,c1),(a0,c0),(a1,c0),(a1,c1)],'e1':[(a1,c0),(a1,c1),(a0,c1),(a0,c0)],'e2':[(a0,c0),(a1,c0),(a1,c1),(a0,c1)],'e3':[(a1,c1),(a0,c1),(a0,c0),(a1,c0)]}[t]
        K=drej(K,v['v']); n={'x':'saddel','y':'saddel','valm':'valm'}.get(t,'ensidig'); løft=min(løft,.6*h); px,L,W=tagprøver(K,n,e-v['g'],h); ud.append((dict(p=dm(K),t=n,z=int(round(10*(e+løft))),r=max(1,int(round(10*(h-løft))))),px,L,W,b_*l_))
    return ud
def omr(m): return max((Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0) for d in m['dele']),key=lambda q:q.area)
if __name__=='__main__':
    HAAND={k:v for k,v in GL.items() if any(n in d for d in v['dele'] for n in('flader','blind','mur')) or k in('nyskole1','r7894691')}   # bygget i hånden
    hp=[Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0) for v in HAAND.values() for d in v['dele']]; ht=STRtree(hp); gl=[(omr(v),v['mur']) for v in GL.values()]; gt=STRtree([a for a,_ in gl]); ud=dict(HAAND); rå=[]
    for i,b in enumerate(B):
        p=P[i]
        if p.area<3.5 or str(i) not in T or 'fejl' in T[str(i)]: continue
        D=[d for d in dele(i) if (q:=Polygon(np.array(d[0]['p']).reshape(-1,2)/10).buffer(0)) and sum(q.intersection(hp[j]).area for j in ht.query(q))<.3*q.area]
        if not D: continue
        o=[(p.intersection(gl[j][0]).area,j) for j in gt.query(p)]; j=max(o)[1] if o and max(o)[0]>4 else int(gt.nearest(p.centroid)); fv=[farve(d[1]) for d in D]; hoved=max(range(len(D)),key=lambda k:D[k][4]); fæl=fv[hoved] if fv[hoved] is not None else next((f for f in fv if f is not None),None)
        for k,(d,px,L,W,a) in enumerate(D):
            f=fv[k] if fv[k] is not None else fæl
            if f is not None and fæl is not None and np.abs(f-fæl).max()<13: f=fæl
            s=solceller(px,L,W,d['t']); d['f']=f
            if s: d['s']=s
        rå.append((b['id'],gl[j][1],[d for d,*_ in D]))
    from scipy.cluster.vq import kmeans2
    np.random.seed(4); X=np.array([skaerm(d['f'],d['t']) for _,_,D in rå for d in D if d['f'] is not None]); c,l=kmeans2(X,min(120,len(X)//4),iter=25,minit='++',seed=4); grå=np.median(X,0)
    for i,m,D in rå:
        for d in D: f=skaerm(d['f'],d['t']) if d['f'] is not None else grå; s=d.pop('s',None); d['f']=hx(c[((c-f)**2).sum(1).argmin()]); d.update({'s':s} if s else {})
        ud['g'+i]=dict(mur=m,dele=D)
    with open(FIL if len(sys.argv)<4 else sys.argv[4],'w',encoding='utf8') as o: o.write('{"huse": {\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,separators=(',',':')) for k,v in sorted(ud.items(),key=lambda t:(t[0][0]!='g',t[0].zfill(14))))+'\n}}\n')
    from collections import Counter; print(len(ud),'huse, heraf',len(HAAND),'bygget i hånden;',Counter(d['t'] for v in ud.values() for d in v['dele']),'solceller',sum(len(d.get('s',[])) for v in ud.values() for d in v['dele']))
