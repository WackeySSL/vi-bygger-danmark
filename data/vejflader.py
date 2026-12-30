# Målte veje (data/veje/<område>.json) som rene flader: kørebane med runde hjørner, kantsten, fortov, stier og striber.
# Bruges af byg.py. En vej er en midterlinje i meter fra byens midte, "asfalt" i meter (ét tal, eller flere jævnt fordelt hen ad vejen),
# "fortov" [venstre, højre] set i linjens retning, og "striber": midt, kant, cykel. En sti har "bredde". "belaegning": "grus" gælder begge.
import collections,math
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString,Point,Polygon,box
from shapely.ops import unary_union
from shapely import STRtree,make_valid
KOERE={'primary','secondary','tertiary','unclassified','residential','living_street'}; CEL=125
RUND=5.; KANT=.15   # hjørnernes radius og kantstenens bredde
poly=lambda f:[g for g in (f.geoms if hasattr(f,'geoms') else [f]) if g.geom_type=='Polygon' and not g.is_empty]
def langs(p,ds):
    p=np.asarray(p,float); d=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; s=np.linspace(0,d[-1],max(2,int(math.ceil(d[-1]/ds))+1)); s=np.unique(np.r_[s,d]); q=np.c_[np.interp(s,d,p[:,0]),np.interp(s,d,p[:,1])]; f=lambda u:np.c_[np.interp(u,d,p[:,0]),np.interp(u,d,p[:,1])]
    v=f(np.minimum(s+1.5,d[-1]))-f(np.maximum(s-1.5,0)); v/=np.maximum(np.hypot(*v.T),1e-6)[:,None]; return s,q,np.c_[-v[:,1],v[:,0]],d[-1]
def aendre(c): return c if isinstance(c,(list,tuple)) else [c]
def bred(v,s,L): a=aendre(v['asfalt']); return np.interp(s,[(i+.5)/len(a)*L for i in range(len(a))],a) if len(a)>1 else np.full(len(s),float(a[0]))
def baelte(q,w):   # linje med skiftende bredde
    if np.ptp(w)<.05: return LineString(q).buffer(w[0]/2,quad_segs=6)
    return unary_union([LineString(q[i:i+2]).buffer((w[i]+w[i+1])/4,quad_segs=6) for i in range(len(q)-1)])
def runde(f,r,her): return unary_union([f,f.buffer(r,quad_segs=6).buffer(-r,quad_segs=6).intersection(her)])
def flader(veje,kanter,felt,P0=print):
    x0,y0,br=felt; ve=[v for v in veje if v['type'] in KOERE]; st=[v for v in veje if v.get('bredde')]; A,K,G,mk,linj=[],[],[],[],[]
    for v in ve:
        s,q,n,L=langs(v['linje'],8); a=bred(v,s,L); f=v.get('fortov',[0,0]); A.append(baelte(q,a)); K.append(baelte(q+n*(f[0]-f[1])/2,a+sum(f)) if sum(f) else A[-1])
    # kryds og blinde ender
    tal=collections.Counter(tuple(p) for v in ve for p in v['linje']); ende=collections.Counter(tuple(p) for v in ve for p in (v['linje'][0],v['linje'][-1])); kr=[Point(*p) for p,k in tal.items() if k>1]; her=unary_union([p.buffer(15) for p in kr])
    ct={k:unary_union([make_valid(Polygon(l)) for l in lo if len(l)>3 and Polygon(l).area>9]) for k,lo in kanter.items()}; grus=[v.get('belaegning')=='grus' for v in ve]; asf=unary_union([a for a,g in zip(A,grus) if not g]); gr=unary_union([a for a,g in zip(A,grus) if g]); vp=[]
    for p,k in ende.items():
        if tal[p]>1: continue
        i,j=int((p[0]-x0)//CEL),int((p[1]-y0)//CEL); u=[ct[f'{i+a}_{j+b}'] for a in(-1,0,1) for b in(-1,0,1) if f'{i+a}_{j+b}' in ct]
        if u: h=unary_union(u).intersection(Point(p).buffer(13)).buffer(-2.9).buffer(4.1).buffer(-1.6).simplify(.15); vp+=[g.buffer(.4) for g in poly(h) if g.distance(Point(p))<1 and g.difference(asf).area>25]
    asf=runde(unary_union([asf,*vp]),RUND,her); kor=runde(unary_union([*K,asf,gr]),RUND-1.4,her); gr=gr.difference(asf); fort=kor.difference(unary_union([asf,gr])).buffer(-.3).buffer(.3); kor=unary_union([asf,gr,fort])
    sti={}
    for navn,g in(('grus',1),('sti',0)): l=[LineString(v['linje']).buffer(v['bredde']/2,quad_segs=4) for v in st if (v.get('belaegning')=='grus')==bool(g)]; sti[navn]=unary_union(l).difference(kor) if l else Polygon()
    sti['sti']=sti['sti'].difference(sti['grus'])
    # striber
    T=STRtree(A)
    for i,v in enumerate(ve):
        sb=v.get('striber',[])
        if not sb: continue
        s,q,n,L=langs(v['linje'],4); a=bred(v,s,L); andre=unary_union([A[j] for j in T.query(A[i]) if j!=i and not (tuple(ve[j]['linje'][0]) in(tuple(v['linje'][0]),tuple(v['linje'][-1])) and ve[j].get('navn')==v.get('navn')) and not (tuple(ve[j]['linje'][-1]) in(tuple(v['linje'][0]),tuple(v['linje'][-1])) and ve[j].get('navn')==v.get('navn'))] or [Polygon()])
        if 'kant' in sb or 'cykel' in sb:
            for sg in(-1,1):
                ind,b=(1.35,.28) if 'cykel' in sb else (np.maximum(.4,(a-7.4)/2),.14); l=LineString(q+n*(sg*(a/2-ind))[:,None]).buffer(b/2,cap_style='flat'); mk+=poly(l.difference(andre.buffer(1.2)))
        if 'spaer' in sb:
            for sg in(-1,1): mk+=poly(LineString(q+n*sg*1.45).buffer(.07,cap_style='flat').difference(andre.buffer(1.2)))
            for x in np.arange(2,L-3,2.2): e=LineString([(ln_:=LineString(q)).interpolate(x),ln_.interpolate(x+1.6)]); (a_,b_),(c_,d_)=e.coords; l=math.hypot(c_-a_,d_-b_) or 1; nx,ny=-(d_-b_)/l,(c_-a_)/l; e=LineString([(a_-nx*1.35,b_-ny*1.35),(c_+nx*1.35,d_+ny*1.35)]); mk+=[e.buffer(.2,cap_style='flat')] if e.distance(andre)>1.5 or not andre.area else []
        if 'midt' in sb:
            ln=LineString(q); nu=1.; ta,mel=(5,10) if 'kant' in sb else (3,4.5)
            while nu+ta<L: c=[ln.interpolate(x) for x in(nu,nu+ta)]; e=LineString(c); mk+=[e.buffer(.07,cap_style='flat')] if e.distance(andre)>1.5 or not andre.area else []; nu+=ta+mel
    for v in veje:   # mærker på kørebanen: [slags, x, y, retning på tværs af vejen i grader, længde på tværs]. slags: gang (fodgængerfelt), bump (tern), tand (hajtænder)
        for ty,x,y,r,l in v.get('maerker',[]):
            c,s_=math.cos(math.radians(r)),math.sin(math.radians(r)); f=lambda *p:mk.append(Polygon([(x+c*a-s_*e,y+s_*a+c*e) for a,e in p])); m=-l/2+.25
            while m+.5<=l/2:
                if ty=='gang': f((m,-1.5),(m+.5,-1.5),(m+.5,1.5),(m,1.5)); m+=1
                elif ty=='bump':
                    for q_ in range(3): d=.5*(q_%2); f((m+d,-.75+q_*.5),(m+d+.5,-.75+q_*.5),(m+d+.5,-.25+q_*.5),(m+d,-.25+q_*.5))
                    m+=1
                else: f((m,-.3),(m+.5,-.3),(m+.25,.3)); m+=.75
    lag=dict(fortov=fort,sten=asf.buffer(KANT),asfalt=asf,vejgrus=gr,stigrus=sti['grus'],sti=sti['sti'],striber=unary_union(mk) if mk else Polygon())
    P0('målte veje',len(ve),'stier',len(st),'kryds',len(kr),'vendepladser',len(vp),{k:round(g.area) for k,g in lag.items()})
    # del i felter; faste flader uden om vejene får rene kanter, så indkørsler går lige til fortovet
    alt=unary_union([kor,sti['grus'],sti['sti']]); LT={k:(STRtree(p),p) for k,p in((k,poly(g)) for k,g in lag.items()) if p}; ud={k:{} for k in lag}; nyk={}
    ring=lambda g:[np.array(r.coords)[:-1] for r in (g.exterior,*g.interiors)]
    stk={}   # vejene klippet til hvert felt, så regnestykkerne bliver små
    felter=[(i,j) for i in range(int(br/CEL)) for j in range(int(br/CEL))]
    def klip(ij):
        i,j=ij; b=box(x0+i*CEL-5,y0+j*CEL-5,x0+(i+1)*CEL+5,y0+(j+1)*CEL+5); c=box(x0+i*CEL-.3,y0+j*CEL-.3,x0+(i+1)*CEL+.3,y0+(j+1)*CEL+.3); al,ud_=[],{}
        for k,(t,p) in LT.items():
            r=[]
            for m in t.query(b):
                g=p[m].intersection(b)
                if g.is_empty: continue
                if k not in('sten','striber'): al.append(g)
                r+=[e.simplify(.03) for e in poly(g.intersection(c)) if e.area>.02]
            if r: ud_[k]=[x for e in r for x in ring(e)]
        return ij,ud_,unary_union(al) if al else None
    with ThreadPoolExecutor(4) as ex:
        for (i,j),u,al in ex.map(klip,felter):
            stk[i,j]=al
            for k,r in u.items(): ud[k][f'{i}_{j}']=r
    raa={k:[Polygon(l) for l in lo if len(l)>3] for k,lo in kanter.items()}
    def lige(lo):   # hullerne ligger som egne ringe: lige antal lag = hul
        f=Polygon()
        for g in sorted((make_valid(g) for g in lo),key=lambda g:-g.area): f=f.symmetric_difference(g)
        return f
    aab=lambda g,r:g.buffer(-r,join_style='mitre',mitre_limit=2).buffer(r,join_style='mitre',mitre_limit=2)
    def ren(ij):
        i,j=ij; k=f'{i}_{j}'
        if k not in hel: return k,None
        c=box(x0+i*CEL,y0+j*CEL,x0+(i+1)*CEL,y0+(j+1)*CEL); b=c.buffer(5,join_style='mitre'); h=unary_union([hel[q].intersection(b) for q in(f'{i+a}_{j+e}' for a in(-1,0,1) for e in(-1,0,1)) if q in hel]).buffer(0); v=stk[i,j]
        if v is not None:   # smalle grå rande langs fortovet er vejens egen kant og skal væk; indkørsler og havegange går helt hen til fortovet
            h=aab(h.difference(v),.45); ner=v.buffer(2.2); ude=h.difference(ner); ind=h.intersection(ner); fast=aab(h,1.1).buffer(.5).intersection(ind); rest=[g for g in poly(ind.difference(fast)) if g.area<7 and g.distance(ude)<.05 and g.distance(v)<.3]
            h=unary_union([ude,fast,*rest]).buffer(.02); u=unary_union([h,v]); h=unary_union([h,u.buffer(.8,join_style='mitre').buffer(-.8,join_style='mitre').intersection(v.buffer(1.3))]).difference(v.buffer(-.1))
        r=[x for e in poly(aab(h,.45).simplify(.28).intersection(c)) if e.area>1.5 for x in ring(e)]; return k,r
    with ThreadPoolExecutor(4) as ex: hel=dict(zip(raa,ex.map(lige,raa.values()))); nyk={k:r for k,r in ex.map(ren,felter) if r}
    return ud,nyk,lag
