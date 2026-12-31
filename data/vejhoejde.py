# Gør vejene jævne: hver vej får en rolig højde på langs og er flad på tværs. Bruges af byg.py.
# Hele vejnettet regnes ud på én gang, så veje, der mødes, har samme højde i krydset. Terrænet ved siden af glider over i vejen.
# Går en vej på en bro over en anden vej, ligger den nederste fladt hele vejen under, og broen gives videre til siden, som tegner den.
import collections
import numpy as np
from scipy.ndimage import map_coordinates
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve
from scipy.spatial import cKDTree
from shapely.geometry import LineString
from shapely import contains_xy,distance,points,STRtree
KOERE={'primary','secondary','tertiary','unclassified','residential','living_street'}
BLOED={'vej':16.,'ind':10.,'sti':7.}   # meter. Bump, der er kortere end cirka seks gange tallet, forsvinder
TAAL=.22   # så langt må vejen ligge fra det målte, før den får lov at bue mere
PLAN,GLID=3.2,5.   # så langt ud over kanten er der fladt, og så langt glider terrænet over i vejen
def slags(v): return None if v['type']=='steps' else 'vej' if v['type'] in KOERE else 'ind' if v['type']=='service' else 'sti'
def halv(v): a=v.get('asfalt') or v.get('bredde') or 2.; a=max(a) if isinstance(a,(list,tuple)) else a; return a/2+max(v.get('fortov') or [0])
def net(veje,ramme,ds=4.):   # punkter hen ad vejene; punkter, som flere veje deles om, er det samme punkt
    x0,y0,x1,y1=ramme; nr={}; P=[]; W=[]
    def punkt(p,delt):
        k=(round(p[0],1),round(p[1],1))
        if delt and k in nr: return nr[k]
        P.append(p); nr.setdefault(k,len(P)-1) if delt else None; return len(P)-1
    for e,v in enumerate(veje):
        s=slags(v); l=np.asarray(v['linje'],float)
        if not s or len(l)<2: continue
        ind=(l[:,0]>=x0)&(l[:,0]<=x1)&(l[:,1]>=y0)&(l[:,1]<=y1); st=[]   # stykker inden for området
        for i in range(len(l)-1):
            if ind[i] and ind[i+1]: st[-1].append(i+1) if st and st[-1][-1]==i else st.append([i,i+1])
        for q in st:
            n=[punkt(l[q[0]],True)]
            for i in q[1:]:
                a,b=l[i-1],l[i]; m=int(np.hypot(*(b-a))//ds)
                n+=[punkt(a+(b-a)*t/(m+1),False) for t in range(1,m+1)]+[punkt(b,True)]
            n=[k for i,k in enumerate(n) if not i or k!=n[i-1]]
            if len(n)>1: W.append((s,halv(v),n,e))
    return np.array(P),W
def broer(veje,bro):   # veje på bro, der går hen over en anden vej. bro: numrene på de veje, der er en bro
    L=[LineString(v['linje']) for v in veje]; ud=[]
    for i,v in enumerate(veje):
        if v['id'] in bro and slags(v)=='vej' and any(j!=i and slags(u) and L[i].crosses(L[j]) and not {tuple(p) for p in v['linje']}&{tuple(p) for p in u['linje']} for j,u in enumerate(veje)): ud.append(i)
    return ud
def hoejder(P,W,h,laas):   # laas: punkter uden et mål, som regnes ud fra resten
    T=[]; naboer=collections.defaultdict(list)
    for s,b,n,_ in W:
        T+=[(n[i-1],n[i],n[i+1],BLOED[s]) for i in range(1,len(n)-1)]
        for k,m in((n[0],n[1]),(n[-1],n[-2])): naboer[k].append((m,s))
    for k,l in naboer.items():   # en vej, der fortsætter i en anden, må ikke knække
        for i in range(len(l)):
            for j in range(i): a,b=P[l[i][0]]-P[k],P[l[j][0]]-P[k]; c=a@b/max(1e-9,np.hypot(*a)*np.hypot(*b)); T+=[(l[i][0],k,l[j][0],max(BLOED[l[i][1]],BLOED[l[j][1]]))] if c<-.85 else []
    a,b,c,L=np.array(T,float).T; a,b,c=a.astype(int),b.astype(int),c.astype(int); h1,h2=np.maximum(np.hypot(*(P[b]-P[a]).T),.3),np.maximum(np.hypot(*(P[c]-P[b]).T),.3); m=(h1+h2)/2; r=np.arange(len(a)); w=np.zeros(len(P))
    for s,_,n,_ in W: q=np.hypot(*np.diff(P[n],axis=0).T)/2; np.add.at(w,n[:-1],q); np.add.at(w,n[1:],q)   # hvert punkt vejer som det stykke vej, det dækker
    w=np.where(laas,1e-4,w); naer=cKDTree(P).query_ball_point(P,14)
    for _ in range(6):   # hvor vejen kommer for langt fra det målte, er det en rigtig bakke, og så får den lov at bue mere
        f=L**2/np.sqrt(m); D=coo_matrix((np.r_[f/h1,-f/h1-f/h2,f/h2],(np.r_[r,r,r],np.r_[a,b,c])),shape=(len(a),len(P))).tocsr(); z=spsolve((D.T@D+coo_matrix((w,(np.arange(len(P)),)*2))).tocsc(),w*h); e=np.where(laas,0,np.abs(z-h)); stor=np.array([e[n].max() for n in naer])>TAAL; L=np.where(stor[b],np.maximum(L*.7,3.),L)
    return z
def jaevn(veje,hoejde,X,Y,g,ramme,bro=(),huse=(),P0=print):   # hoejde(x,y): det målte terræn. X,Y,g: nettet, som siden tegner. Svarer med det nye net og broerne
    P,W=net(veje,ramme)
    if not W: return g,[]
    N=np.zeros_like(P); b_=np.zeros(len(P)); BR=broer(veje,set(bro)); laas=np.zeros(len(P),bool); LB={i:LineString(veje[i]['linje']) for i in BR}; ende={n[k] for *_,n,e in W if e in LB for k in(0,-1)}
    for s,b,n,e in W:
        v=np.gradient(P[n],axis=0); v/=np.maximum(np.hypot(*v.T),1e-6)[:,None]; N[n]=np.c_[-v[:,1],v[:,0]]; b_[n]=b
        for i,l in LB.items():
            if e!=i: q=np.array(n); laas[q[(distance(points(P[q]),l)<halv(veje[i])+6)&~np.isin(q,[k for *_,m,o in W if o==i or m[0] in ende or m[-1] in ende for k in m])]]=True
    h=np.median([hoejde(*(P+N*(b_*k)[:,None]).T) for k in(-.6,-.3,0,.3,.6)],0); z=hoejder(P,W,h,laas); st=X[0,1]-X[0,0]; ZB=[l.buffer(halv(veje[i])+4,cap_style='flat') for i,l in LB.items()]; ib=np.zeros(g.shape,bool)
    for f in ZB: ib|=contains_xy(f,X,Y)
    ud=g.copy(); under=np.zeros(g.shape); fri_=np.full(g.shape,9.)   # afstand til nærmeste hus: dér bliver jorden, hvor den er målt
    if len(huse): (i,_),q=STRtree(huse).query_nearest(points(X.ravel(),Y.ravel()),max_distance=9,return_distance=True); np.minimum.at(fri_.ravel(),i,q)
    hus=np.clip((fri_-.3)/4.5,0,1)
    for lag in('sti','ind','vej'):   # de største veje til sidst, så en sti aldrig laver en bule i en vej
        su,sv,mx=np.zeros((3,*g.shape))
        for s,b,n,e in W:
            if s!=lag or e in LB: continue
            p,q=P[n],z[n]; pl,gl=(PLAN,GLID) if s!='sti' else (1.6,3.5); R=b+pl+gl; i0,i1=[int(np.clip((c-X[0,0])/st,0,g.shape[1])) for c in(p[:,0].min()-R,p[:,0].max()+R+st)]; j0,j1=[int(np.clip((c-Y[0,0])/st,0,g.shape[0])) for c in(p[:,1].min()-R,p[:,1].max()+R+st)]
            if i1<=i0 or j1<=j0: continue
            S=(slice(j0,j1),slice(i0,i1)); x,y=X[S].ravel(),Y[S].ravel(); bd=np.full(len(x),1e9); bz=np.zeros(len(x)); m=[]; nr=[]   # nærmeste stykke af vejen
            for i in range(len(p)-1): k=max(1,int(np.ceil(np.hypot(*(p[i+1]-p[i]))/2))); m+=[p[i]+(p[i+1]-p[i])*(t+.5)/k for t in range(k)]; nr+=[i]*k
            nr=np.array(nr); T=cKDTree(m); d,k=T.query(np.c_[x,y],k=list(range(1,min(3,len(m))+1)),distance_upper_bound=R+2)
            for c in range(k.shape[1]):
                o=np.flatnonzero(np.isfinite(d[:,c])); i=nr[k[o,c]]; a,v=p[i],p[i+1]-p[i]; t=((x[o]-a[:,0])*v[:,0]+(y[o]-a[:,1])*v[:,1])/np.maximum((v*v).sum(1),1e-9); fri=(i==len(p)-2)&(t>1)&(n[-1] in ende)|(i==0)&(t<0)&(n[0] in ende); t=np.clip(t,0,1); dd=np.where(fri,1e9,np.hypot(x[o]-a[:,0]-v[:,0]*t,y[o]-a[:,1]-v[:,1]*t)); bedre=dd<bd[o]; bd[o[bedre]]=dd[bedre]; bz[o[bedre]]=(q[i]+(q[i+1]-q[i])*t)[bedre]
            i=ib[S].ravel(); u=under[S].ravel(); t=np.clip((bd-b-np.where(i,.6,pl*(1-.8*u)))/np.where(i,3.5,gl*(1-.5*u)),0,1); w=1-t*t*(3-2*t); w=np.minimum(w,np.maximum(hus[S].ravel(),1-np.clip((bd-b-.4)/2.4,0,1))); u=w/(bd*bd+.1)**2; f=(j1-j0,i1-i0); su[S]+=u.reshape(f); sv[S]+=(u*bz).reshape(f); mx[S]=np.maximum(mx[S],w.reshape(f))
        ud=np.where(su>0,ud*(1-mx)+mx*sv/np.where(su>0,su,1),ud); under=np.maximum(under,mx)
    BU=[]
    for i,l in LB.items():   # broen rækker lidt ind over kanten i begge ender
        n=next((n for *_,n,e in W if e==i),None)
        if n is None: continue
        p=P[n]; a,c=[q+(q-r_)/np.hypot(*(q-r_))*3 for q,r_ in((p[0],p[1]),(p[-1],p[-2]))]; H=lambda q:float(np.squeeze(map_coordinates(ud,[[(q[1]-Y[0,0])/st],[(q[0]-X[0,0])/st]],order=1))); BU.append(dict(p=[round(float(c_),2) for q in(a,*p,c) for c_ in q],z=[round(float(q),2) for q in(H(a),*z[n],H(c))],b=round(halv(veje[i])+1,2)))
    P0('jævne veje',len(W),'stykker, flyttet i gennemsnit',round(float(np.abs(z-h)[~laas].mean()),3),'m, mest',round(float(np.abs(z-h)[~laas].max()),2),'m,',len(BU),'broer'); return ud,BU
