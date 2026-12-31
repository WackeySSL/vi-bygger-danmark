# Felter på 250 gange 250 meter (data/felter/<område>/<felt>.json) med målte hække, planter og striber. De erstatter det, området ellers har dér. Bruges af byg.py.
import json,glob,os
import numpy as np
from shapely.geometry import LineString,Polygon,box
from shapely.ops import unary_union
from shapely import make_valid,STRtree,contains_xy,prepare
from scipy.spatial import cKDTree
def aegte(H,T,huse,veje):   # en hæk står ved et hus, en vej eller en sti, og den er åben på mindst én side. Ellers er det siv, krat eller skov
    if not H: return H
    hu,ve=STRtree(huse),STRtree(veje); tp=np.array([t[:4] for t in T],float).reshape(-1,4); tr=cKDTree(tp[:,:2]) if len(tp) else None; ud=[]
    for h in H:
        l=LineString(np.array(h[3:]).reshape(-1,2)); a=hu.query_nearest(l,return_distance=True,all_matches=False)[1] if len(huse) else [1e9]; b=ve.query_nearest(l,return_distance=True,all_matches=False)[1] if len(veje) else [1e9]
        if a[0]>40 and b[0]>15: continue
        if a[0]>20 and tr is not None:
            s_=np.arange(.5,max(l.length,1),1.5); q=np.array([l.interpolate(t).coords[0] for t in s_]); v=np.array([l.interpolate(min(t+.5,l.length)).coords[0] for t in s_])-[l.interpolate(max(t-.5,0)).coords[0] for t in s_]; v/=np.maximum(np.hypot(*v.T),1e-9)[:,None]; n=np.c_[-v[:,1],v[:,0]]*(h[1]/2+1.3); d=[]
            for g in(1,-1): p=q+n*g; d.append(np.mean([any(np.hypot(*(tp[k,:2]-c))<tp[k,3] for k in tr.query_ball_point(c,8)) for c in p]))
            if min(d)>.5: continue
        ud.append(h)
    return ud
def daekket(m,her,omr):   # det dækkede område er det, der var dækket i forvejen, og alle målte felter; huller fyldes ud. Giver ringe og de fliser på 500 m, der skal til
    x0,y0,_=m['felt']; F=[json.load(open(f))['felt'] for f in sorted(glob.glob(f'{her}/felter/{omr}/*.json'))]; dk=unary_union([*(make_valid(Polygon(p)) for p in m['daekning']),*(box(x,y,x+b,y+b) for x,y,b in F)]).buffer(.5,join_style='mitre').buffer(-.5,join_style='mitre')
    return [[[round(x,1),round(y,1)] for x,y in g.exterior.coords[:-1]] for g in getattr(dk,'geoms',[dk]) if g.geom_type=='Polygon'],[list(t) for t in sorted({*map(tuple,m['fliser']),*((int((x-x0)//500),int((y-y0)//500)) for x,y,b in F)})]
def laeg(m,her,omr):
    m['daekning'],m['fliser']=daekket(m,her,omr)
    F=m['farver']; m.setdefault('maerker',[]); m.setdefault('maerker_felt',[]); nr={f:i for i,f in reversed(list(enumerate(F)))}
    def farve(f):
        if f not in nr: nr[f]=len(F); F.append(f)
        return nr[f]
    P=lambda r:make_valid(Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]])); D=[json.load(open(f)) for f in sorted(glob.glob(f'{her}/felter/{omr}/*.json'))]; M=[d for d in D if 'haekke' in d]
    if M:
        k=unary_union([box(x,y,x+b,y+b) for x,y,b in(d['felt'] for d in M)]); prepare(k); hp=f'{her}/huse/{omr}.json'; huse=[make_valid(Polygon(np.array(q['p']).reshape(-1,2)/10)) for h in json.load(open(hp,encoding='utf8'))['huse'].values() for q in h['dele'] if len(q['p'])>5] if os.path.exists(hp) else []; veje=[P(r) for n in('asfalt','fortov','sti','stigrus','vejgrus') for r in m['vejnet'].get(n,[])]
        ny=[]
        for c,w,h,*p in m['haekke']:   # de gamle hække klippes af ved de målte felters kant
            g=LineString(np.array(p).reshape(-1,2)); g=g.difference(k) if k.intersects(g) else g; ny+=[[c,w,h,*np.array(e.coords).ravel().tolist()] for e in getattr(g,'geoms',[g]) if e.length>.5]
        t=np.array([t[:2] for t in m['traeer']],float).reshape(-1,2); ind=contains_xy(k,t[:,0],t[:,1]); T=[q for q,i in zip(m['traeer'],ind) if not i]; hk=[]
        for d in M: d['haekke']=aegte(d['haekke'],d['traeer'],huse,veje)
        for d in M: fh,ft=[[farve(f) for f in d['farver'][n]] for n in('haekke','traeer')]; ny+=[[fh[h[0]],*h[1:]] for h in d['haekke']]; hk+=d['haekke']; T+=[[*t[:4],ft[t[4]],t[5]] for t in d['traeer']]
        m['haekke'],m['traeer']=ny,T
        # vejen slutter, hvor fotoet viser græs, og fortovet slutter ved hækken
        gr=[P([q]) for d in M for q in d.get('graes',[])]; hb=[LineString(np.array(h[3:]).reshape(-1,2)).buffer(h[1]/2+.05,cap_style='flat') for h in hk]
        for n,l in(('asfalt',gr),('fortov',gr+hb)):
            tr=STRtree(l); ny=[]
            for r in m['vejnet'].get(n,[]):
                p=P(r); i=tr.query(p,predicate='intersects') if l else []
                if not len(i): ny.append(r); continue
                u=unary_union([l[j] for j in i]); p=p.difference(u.buffer(.1))
                if n=='fortov': p=p.buffer(-.25).buffer(.25)
                else: v=u.buffer(9); p=unary_union([p.difference(v),p.buffer(-1.3).buffer(1.3).intersection(v)]).buffer(.02).buffer(-.02)   # smalle rester ved siden af græsset er ikke vej
                ny+=[[np.round(np.array(e.coords)[:-1],2).ravel().tolist() for e in(g.exterior,*g.interiors)] for g in getattr(p,'geoms',[p]) if g.geom_type=='Polygon' and g.area>1]
            m['vejnet'][n]=ny
    for d in D:
        if 'maerker' in d: x,y,b=d['felt']; m['maerker']+=d['maerker']; m['maerker_felt'].append([x,y,b,b])
    return m
