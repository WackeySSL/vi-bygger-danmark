# Målte veje (data/veje/<område>.json) som rene flader: kørebane med runde hjørner, kantsten, fortov, stier og striber.
# Bruges af byg.py og tegn.py. En vej er en midterlinje i meter fra byens midte, "asfalt" i meter (ét tal, eller flere jævnt fordelt hen ad vejen),
# "fortov" [venstre, højre] set i linjens retning, og "striber": midt, kant, cykel. En sti har "bredde". "belaegning": "grus" gælder begge.
import collections,math
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString,Point,Polygon,box
from shapely.ops import unary_union
from shapely.geometry.polygon import orient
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
def lag(veje):   # alle flader som geometri, tegnet ud fra midterlinjerne
    ve=[v for v in veje if v['type'] in KOERE and 'asfalt' in v]; st=[v for v in veje if v.get('bredde')]; A,K,mk=[],[],[]
    for v in ve:
        s,q,n,L=langs(v['linje'],8); a=bred(v,s,L); f=v.get('fortov',[0,0]); A.append(baelte(q,a)); K.append(baelte(q+n*(f[0]-f[1])/2,a+sum(f)) if sum(f) else A[-1])
    tal=collections.Counter(tuple(p) for v in ve for p in v['linje']); her=unary_union([Point(*p).buffer(15) for p,k in tal.items() if k>1]); grus=[v.get('belaegning')=='grus' for v in ve]
    asf=runde(unary_union([*(a for a,g in zip(A,grus) if not g)]),RUND,her); gr=unary_union([a for a,g in zip(A,grus) if g]); kor=runde(unary_union([*K,asf,gr]),RUND-1.4,her); gr=gr.difference(asf); fort=kor.difference(unary_union([asf,gr])).buffer(-.3).buffer(.3); kor=unary_union([asf,gr,fort]); sti={}
    for navn,g in(('stigrus',True),('sti',False)): l=[LineString(v['linje']).buffer(v['bredde']/2,quad_segs=4) for v in st if (v.get('belaegning')=='grus')==g]; sti[navn]=unary_union(l).difference(kor) if l else Polygon()
    sti['sti']=sti['sti'].difference(sti['stigrus'])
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
    return dict(fortov=fort,sten=asf.buffer(KANT),asfalt=asf,vejgrus=gr,**sti,striber=unary_union(mk) if mk else Polygon())
def paent(net,veje,huse=()):   # vejhjørner bliver runde som en rigtig kantsten, og fortovet får samme bredde hele vejen rundt om hjørnet
    ender=collections.defaultdict(set); [ender[tuple(np.round(p,1))].add(i) for i,v in enumerate(veje) if v['type'] in KOERE|{'service'} for p in v['linje']]; tal=collections.Counter(tuple(np.round(p,1)) for v in veje if v['type'] in KOERE|{'service'} for k,p in enumerate(v['linje']) for _ in range(1 if k in(0,len(v['linje'])-1) else 2)); her=unary_union([Point(*p).buffer(17) for p,n in tal.items() if n>2]); A,F=net['asfalt'],net['fortov']; hus=unary_union(list(huse)).buffer(.5) if len(huse) else Polygon()
    ny=[]; T=STRtree(poly(F)); FP=poly(F)
    for e in poly(A.buffer(RUND,quad_segs=8).buffer(-RUND,quad_segs=8).difference(A).intersection(her)):
        if e.area<.15 or e.area>22: continue
        ny.append(e)
    fyld=unary_union(ny).buffer(.03).difference(hus) if ny else Polygon(); A2=unary_union([A,fyld]); ring=unary_union([e.buffer(1.5,quad_segs=6) for e in ny if len(T.query(e.buffer(.4),predicate='intersects'))]) if ny else Polygon()   # hjørner med fortov beholder et fortov
    ring=ring.difference(unary_union([A2,hus])).intersection(A2.buffer(1.5)); hjoerne=ring.intersection(F.buffer(1.7)); F2=unary_union([F,hjoerne]).difference(A2).buffer(-.35).buffer(.35,quad_segs=4)
    return {**net,'asfalt':A2,'fortov':F2,**{k:net[k].difference(unary_union([A2,hjoerne])) for k in net if k not in('asfalt','fortov')}}
def flader(veje,m,huse=(),haver=(),andet=(),baner=(),P0=print):   # lagene delt i felter på 125 meter, klar til siden. m: den målte jord. Resten er til at finde haverne: huse, boligområder og parker, og det, der ikke er have (marker, skov, strand)
    x0,y0,br=m['felt']; f=lambda r:np.array(r).reshape(-1,2); g=lag(veje); P=lambda r:make_valid(Polygon(f(r[0]),[f(q) for q in r[1:]])); g.update({k:unary_union([P(r) for r in m['vejnet'][k]]) for k in m.get('vejnet',{})}); 
    if m.get('vejnet'): g.update(paent({k:g[k] for k in m['vejnet']},veje,huse))
    if m.get('maerker'): q=unary_union([box(a,b,a+c,b+d) for a,b,c,d in m['maerker_felt']]); g['striber']=unary_union([g['striber'].difference(q),*(make_valid(Polygon(f(r))) for r in m['maerker'])])   # målte striber afløser de skønnede
    mk=unary_union([P(r) for k,*r in m.get('belaegning',[]) if k=='moerk'])   # store p-pladser med mørk asfalt: båsene er også striber, og stumper af sti og fortov inde på pladsen tegnes ikke
    if not mk.is_empty:   # stumperne er skåret ud af pladsen som smalle kiler. De fyldes med asfalt, og stien slutter ved pladsens kant
        luk=mk.buffer(2.5,join_style='mitre').buffer(-2.5,join_style='mitre'); fyld=unary_union([g[k].intersection(luk) for k in('sti','stigrus','fortov')]).buffer(.35,join_style='mitre')
        g.update({k:g[k].difference(luk.buffer(.3)) for k in('sti','stigrus','fortov')}); m['belaegning']=[*m['belaegning'],*(['moerk',np.round(np.array(e.exterior.coords)[:-1],2).ravel().tolist()] for e in poly(fyld) if e.area>.5)]; mk=unary_union([mk,fyld])
    g['sten']=g['asfalt'].buffer(KANT); g['striber']=g['striber'].intersection(unary_union([g['asfalt'],g['sti'],mk]).buffer(-.05))
    vej=unary_union([g['fortov'],g['sten'],g['vejgrus'],g['stigrus'],g['sti']]); bel=collections.defaultdict(list); alle=[]; T=STRtree(poly(vej)); vp=poly(vej)
    for k,*r in m.get('belaegning',[]):   # en belægning, der ligger oven på en anden, står senere i listen
        e=make_valid(Polygon(f(r[0]),[f(q) for q in r[1:]])).buffer(.12,join_style='mitre'); n=T.query(e); e=e.difference(unary_union([vp[i] for i in n])) if len(n) else e
        if not e.is_empty: alle.append((k,e))
    bn=unary_union(list(baner)).buffer(1); alle=[(k,e.difference(bn)) for k,e in alle]; ov=STRtree([e for _,e in alle])
    for i,(k,e) in enumerate(alle): n=[j for j in ov.query(e) if j>i and alle[j][0]!=k]; bel[k]+=poly(e.difference(unary_union([alle[j][1] for j in n])) if n else e)
    # haverne: græsset fra huset og ud til hækken, vejen eller stien
    hk=[LineString(f(h[3:])).buffer(.25,cap_style='flat') for h in m['haekke']]; hv=[]
    if len(huse): z=unary_union([*(h.buffer(18,join_style='mitre') for h in huse),*haver]).difference(unary_union([*andet,bn])).difference(unary_union([*hk,vej])); HT=STRtree(list(huse)); ht=STRtree(list(haver)); hv=[e for e in poly(z) if e.area<900 or len(HT.query(e,predicate='intersects')) or len(ht.query(e.representative_point(),predicate='within'))]
    g={'have':unary_union(hv).buffer(.3) if hv else Polygon(),**{k:unary_union(v) for k,v in bel.items()},**g}; P0('målte flader',{k:round(e.area) for k,e in g.items()}); LT={k:(STRtree(p),p) for k,p in((k,poly(e)) for k,e in g.items()) if p}; ud={k:{} for k in g}
    def klip(ij):
        i,j=ij; c=box(x0+i*CEL-.3,y0+j*CEL-.3,x0+(i+1)*CEL+.3,y0+(j+1)*CEL+.3); ud_={}
        for k,(t,p) in LT.items():
            r=[np.array(q.coords)[:-1] for n in t.query(c) for e in poly(p[n].intersection(c)) if e.area>.02 for e in map(orient,poly(e.simplify(.3 if k=='have' else .03))) for q in(e.exterior,*e.interiors)]
            if r: ud_[k]=r
        return ij,ud_
    with ThreadPoolExecutor(4) as ex:
        for (i,j),u in ex.map(klip,[(i,j) for i in range(int(br/CEL)) for j in range(int(br/CEL))]):
            for k,r in u.items(): ud[k][f'{i}_{j}']=r
    return ud,g
