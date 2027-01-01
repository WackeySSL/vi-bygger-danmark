# Målte veje (data/veje/<område>.json) som rene flader: kørebane med rette kanter og runde hjørner, kantsten, fortov, heller, stier og striber.
# Fremgangsmåden står i data/VEJE.md.
# Bruges af byg.py og tegn.py. En vej er en midterlinje i meter fra byens midte, "asfalt" i meter (ét tal, eller flere jævnt fordelt hen ad vejen),
# "fortov" [venstre, højre] set i linjens retning, og "striber": midt, kant, cykel. En sti har "bredde". "belaegning": "grus" gælder begge.
import collections,math
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from shapely.geometry import LineString,MultiLineString,Point,Polygon,box
from shapely.ops import unary_union,substring
from shapely.geometry.polygon import orient
from shapely import STRtree,make_valid,prepare,line_merge,points,contains_xy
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
# ---------- striber efter reglerne (bekendtgørelse om anvendelse af vejafmærkning, bilag 5). Tingene kommer fra striber.py eller er skrevet i hånden ----------
def enhed(g): r=math.radians(g); return np.array([math.cos(r),math.sin(r)])
def firkant(c,u,l,b): p=np.array([-u[1],u[0]]); return Polygon([c-u*l/2-p*b/2,c+u*l/2-p*b/2,c+u*l/2+p*b/2,c-u*l/2+p*b/2])
def stribe_linje(l):   # en linje på langs. stribe 0 = ubrudt; ellers streger i fast takt. bredde 0,1 (smal) eller 0,3 (bred). dobbelt: to linjer ved siden af hinanden med én linjes bredde imellem
    ln=LineString(l['punkter']); b=l['bredde']; L=ln.length; bb=3*b if l.get('dobbelt') else b; ud=[]
    if not l.get('stribe'): ud=[ln.buffer(bb/2,cap_style='flat')]
    else:
        pe=l['stribe']+l['mellemrum']; x=l.get('fase',0)%pe-pe
        while x<L:
            a,e=max(0,x),min(L,x+l['stribe'])
            if e-a>.4*l['stribe']: ud.append(substring(ln,a,e).buffer(bb/2,cap_style='flat'))
            x+=pe
    if l.get('dobbelt'): midt=ln.buffer(b/2,cap_style='flat'); ud=[e for f in ud for e in poly(f.difference(midt)) if e.area>.01]   # mellemrummet skæres ud
    return ud
def stribe_maerke(m):   # et mærke på tværs af vejen
    ud=[]
    if m['slags']=='gang':   # fodgængerfelt: striber på 0,5 m med 0,5 m imellem, parallelle med vejens retning
        u=enhed(m['retning']); p=np.array([-u[1],u[0]]); c=np.array(m['midte'],float); af=m.get('afstand',1.)
        for k in m['striber']: ud.append(firkant(c+p*k*af+u*(m.get('forskudt',0)+m.get('skaev',0)*k*af),u,m.get('laengde',3.),.5))
    elif m['slags']=='tern':   # bump: kvadrater i skaktern. linje = feltets ene kant, rækkerne ligger på "side" af den (1 = til venstre)
        a,b=np.array(m['linje'],float); L=np.hypot(*(b-a)); u=(b-a)/L; p=np.array([-u[1],u[0]])*m.get('side',1); t_=m.get('tern',.5); n=max(2,int(round(L/t_))); a=a+u*(L-n*t_)/2
        for r in range(m.get('raekker',2)):
            for k in range(n):
                if (k+r)%2==0: ud.append(firkant(a+u*(k+.5)*t_+p*(r+.5)*t_,u,t_,t_))
    elif m['slags']=='tand':   # vigelinje: trekanter 0,5 m brede og 0,6 m høje. Spidsen vender mod den, der skal holde tilbage
        a,b=np.array(m['linje'],float); L=np.hypot(*(b-a)); u=(b-a)/L; sp=np.array(m['spids'],float); sp/=np.hypot(*sp); af=m.get('afstand',.9); n=max(1,int((L+af-.5)/af+1e-6)); x0=(L-(n-1)*af)/2
        for k in range(n): c=a+u*(x0+k*af); ud.append(Polygon([c-u*.25-sp*.2,c+u*.25-sp*.2,c+sp*.4]))
    elif m['slags']=='stop':   # stoplinje: bred ubrudt linje på tværs
        a,b=np.array(m['linje'],float); ud.append(LineString([a,b]).buffer(m.get('bredde',.3)/2,cap_style='flat'))
    return ud
def efter_reglen(st):   # alle striber i et område: [(flade, fodaftryk)]. Fodaftrykket er det, mærket dækker; målte pletter inden i det tegnes ikke en gang til
    ud=[]
    for l in st.get('linjer',[]): ud.append((stribe_linje(l),LineString(l['punkter']).buffer(.45,cap_style='flat')))
    for m in st.get('maerker',[]): f=stribe_maerke(m); ud.append((f,unary_union(f).minimum_rotated_rectangle.buffer(.55,join_style='mitre') if f else Polygon()))
    return ud
def med_huller(pl):   # en spærreflade er målt som en yderkant og en kant om hvert mørkt felt imellem stregerne. Felterne skal skæres ud: lægges de til, bliver hele fladen hvid
    T=STRtree(pl); ud=[]; inde=set()
    for i,e in enumerate(pl):
        k=[j for j in T.query(e,predicate='intersects') if j!=i and pl[j].area<e.area and pl[j].intersection(e).area>.97*pl[j].area]
        if k: inde.update(int(j) for j in k); ud.append((i,make_valid(e.difference(unary_union([pl[j] for j in k])))))
        else: ud.append((i,e))
    return [e for i,e in ud if i not in inde and not e.is_empty]
def form(e):   # en plets længde, bredde, retning, og hvor meget den fylder af sin firkant
    q=np.array(e.minimum_rotated_rectangle.exterior.coords); a,b=q[1]-q[0],q[2]-q[1]; la,lb=np.hypot(*a),np.hypot(*b); fy=e.area/max(la*lb,1e-9); return (la,lb,a/max(la,1e-9),fy) if la>=lb else (lb,la,b/max(lb,1e-9),fy)
def ikke_maling(pl,g,pladser,huse,fod,veje=(),behold=None,fast=None):   # målte hvide pletter, der ikke kan være maling. Alle pletter fra Stensballe er set efter på fotoet i grupper: det er hvide biler, tagkanter, terrasser, blomster og lyse blade
    HT=STRtree(list(huse)) if len(huse) else None; A=g['asfalt'].buffer(.3); prepare(A); S=g['sti'].buffer(.4) if 'sti' in g else Polygon(); prepare(S); FT=STRtree(fod) if fod else None; PT=STRtree(pl); FO={id(e):form(e) for e in pl}; VL=[(v,LineString(v['linje'])) for v in veje if 'asfalt' in v]; VT=STRtree([l for _,l in VL]) if VL else None; STOR=[l for v,l in VL if str(v['type']).split('_')[0] in('trunk','primary','secondary','tertiary')]; VS=STRtree(STOR) if STOR else None; tal=collections.Counter(); ud=[]; enlig=[]; god=[]
    ST={}
    if fast:   # vejskraa.py har set efter på fotos fra alle sider: maling ligger fast, mens biler, solpletter og blade flytter sig. Pletten findes igen på sin plads og sin størrelse, for i en spærreflade ligger der mange inden i hinanden
        QT=STRtree([Point(q[0],q[1]) for q in fast])
        for e in pl:
            ar=sum(Polygon(q.exterior).area for q in poly(e)); k=[q for q in (fast[z] for z in QT.query(e.centroid,predicate='dwithin',distance=1.5)) if .7<q[5]/max(ar,1e-6)<1.4]
            if k: q=min(k,key=lambda q:e.centroid.distance(Point(q[0],q[1]))); ST[id(e)]=None if q[3]<3 or q[4]<2 else 'fast' if q[2]>=.7 else 'flytter' if q[2]<.4 else None
    def som_maling(e):   # lyst grus og fliser ligger også fast. En plet, der ligger fast, er kun maling, når den også har form som maling
        b,a,u,fy=FO[id(e)]; c=np.array(e.centroid.coords[0])
        if len(getattr(e,'interiors',()))>1 or b>3 and a<.6 and e.area/b<.36 or fy>.8 and b>.8 and a<.6: return True
        lige_=lambda n,tol:sum(abs(p[0]*q[1]-p[1]*q[0])/max(np.hypot(*(p-q)),1e-6)<tol for x,p in enumerate(n) for q in n[:x])
        if b>.8 and .6<e.area<4:   # vinkelstregerne i en spærreflade, målt hver for sig: mindst tre omtrent lige store på række
            n=[np.array(pl[z].centroid.coords[0])-c for z in PT.query(e.centroid.buffer(6),predicate='intersects') if pl[z] is not e and ST.get(id(pl[z]))=='fast' and .4<pl[z].area/e.area<2.5]
            if lige_(n,.35)>=1: return True
        if fy<.75: return False
        n=[np.array(pl[z].centroid.coords[0])-c for z in PT.query(e.centroid.buffer(4),predicate='intersects') if pl[z] is not e and ST.get(id(pl[z]))=='fast' and FO[id(pl[z])][3]>.75]
        return lige_(n,.12)>=2   # hajtænder og små firkanter: mindst tre på en lige række
    for e in pl:
        c=e.centroid; r=None; st=None
        st=ST.get(id(e))
        if behold is not None and behold.contains(c): ud.append(e); continue
        if HT is not None and sum(e.intersection(huse[i]).area for i in HT.query(e))>.3*e.area: r='på et hus'
        elif A.contains(c):   # på vejen: streger, pile og skravering er højst 0,8 m brede. Er der en tæt flade på over en meter, er det en bil
            if not e.buffer(-.5).is_empty and not(st=='fast' and len(getattr(e,'interiors',()))>1): r='bred flade på vejen (bil)'
            elif st=='flytter': r='flytter sig fra foto til foto'
            elif st=='fast' and som_maling(e): pass
            elif VT is not None and not(VS is not None and len(VS.query(c.buffer(14),predicate='intersects'))):   # på små veje er der kun maling ved bump, hajtænder og p-båse: enten tæt på et genkendt mærke eller en lang, smal streg
                b,a,u,fy=FO[id(e)]; ens=[FO[id(pl[z])] for z in PT.query(c.buffer(9),predicate='intersects') if pl[z] is not e]
                raekke=b>.8 and a<.9 and fy>.8 and sum(1 for b2,a2,u2,f2 in ens if f2>.8 and .65<b2/b<1.55 and abs(u@u2)>.965)>=2   # streger på række: mindst tre ens i samme retning
                if not(b>1.9 and a<.42 or raekke or e.area>3 and len(getattr(e,'interiors',()))>1) and not(FT is not None and len(FT.query(c.buffer(3),predicate='intersects'))): r='enlig plet på en lille vej'
        elif pladser is not None and not pladser.is_empty and pladser.distance(c)<.3:
            if not e.buffer(-.3).is_empty: r='bred flade på en p-plads (bil, tagkant)'
        elif not(FT is not None and len(FT.query(c.buffer(3),predicate='intersects')) and S.contains(c)): r='ved siden af vejen og ikke ved en afmærket cykelsti'
        if r: tal[r]+=1; enlig+=[e] if r.startswith('enlig') else []
        else: ud.append(e); god+=[e] if e.area>.25 and A.contains(c) else []
    if enlig and god:   # en pil eller et symbol mellem flere striber er også maling
        GT=STRtree(god); igen=[e for e in enlig if e.area>.6 and len(GT.query(e.buffer(4),predicate='intersects'))>=4]; ud+=igen; tal['enlig plet på en lille vej']-=len(igen)
    return ud,dict(tal)
# ---------- rette kanter, kantsten og fortov ----------
KANTB,KLOFT,SAENKET=.13,.10,.03   # kantstenens bredde, dens højde over kørebanen, og højden ud for en indkørsel
def lige(f,tol=.15):   # rette kanter: de små knæk og slinger, opmålingen har (under 15 cm), rettes ud. Rigtige hjørner og sving bliver stående
    e=make_valid(f.simplify(tol)); return unary_union(poly(e)) if poly(e) else Polygon()
def kantlinjer(A,F):   # kørebanens kant dér, hvor der ligger fortov: linjer med fortovet til venstre
    if A.is_empty or F.is_empty: return []
    Fb=F.buffer(.06); prepare(Fb); prepare(F); ud=[]
    for a in poly(A):
        for r in(a.exterior,*a.interiors):
            if not Fb.intersects(r): continue
            k=r.intersection(Fb); dl=[e for e in getattr(k,'geoms',[k]) if e.geom_type=='LineString' and e.length>0]
            if not dl: continue
            k=line_merge(MultiLineString(dl),directed=True)
            for l in getattr(k,'geoms',[k]):
                if l.geom_type!='LineString' or l.length<2: continue
                m_=l.interpolate(.5,normalized=True); q=l.interpolate(min(l.length,l.length/2+.3)); n=np.array([-(q.y-m_.y),q.x-m_.x]); n/=max(np.hypot(*n),1e-6); c=np.array(l.coords); ud.append(c if F.contains(Point(m_.x+n[0]*.3,m_.y+n[1]*.3)) else c[::-1])
    return ud
def gering(p,lukket=False):   # normalen til venstre i hvert punkt, og hvor meget længere den skal være i et hjørne, for at en stribe langs linjen får samme bredde på begge sider af hjørnet
    u=np.diff(p,axis=0); u/=np.maximum(np.hypot(*u.T),1e-9)[:,None]; n=np.c_[-u[:,1],u[:,0]]; a=np.r_[n[-1:] if lukket else n[:1],n]; b=np.r_[n,n[:1] if lukket else n[-1:]]; m_=a+b; m_/=np.maximum(np.hypot(*m_.T),1e-9)[:,None]; return m_,1/np.maximum(.5,(m_*b).sum(1))
def flertal(k,s,r=7.5):   # hver plads får den værdi, de fleste har inden for r meter
    return np.array([np.bincount(k[np.abs(s-x)<=r],minlength=4).argmax() for x in s])
LAVT=3.5   # cm: springer jorden mindre op ved kørebanens kant, er kantstenen sænket
def stykker_(m): e=np.flatnonzero(np.diff(np.r_[0,m.astype(int),0])); return list(zip(e[::2],e[1::2]))   # [(fra, til)] for hvert stykke, hvor m er sand
ENS=25.; HUL=75   # meter: så langt et hul i et fortov kan være og stadig blive lukket
def luk_huller(A,F,huse=(),andet=None,set_=()):   # et fortov holder ikke op og begynder igen midt på en lige vej. Mangler der et stykke i kortet, ses der 10 m frem fra begge sider: ligger der fortov langs den samme lige kant, fortsætter det hen over hullet med samme bredde. Huller under 12 m lukkes også i et sving. andet: stier og grusveje. Munder en af dem ud i hullet, skal det være der
    FP=poly(F); hus=unary_union(list(huse)).buffer(.3) if len(huse) else Polygon(); ny=[]; n_=0
    if not FP: return F,0,0
    SP=STRtree([Point(q[0],q[1]) for q in set_]) if len(set_) else None   # set_: det, skråfotos viser i hullerne (vejskraa.py)
    Fb=F.buffer(.1); prepare(Fb); FT=STRtree(FP)
    for a in poly(A):
        for r in(a.exterior,*a.interiors):
            L=r.length
            if L<30: continue
            N=int(L/.5); p=np.array([r.interpolate(i*L/N).coords[0] for i in range(N)]); har=contains_xy(Fb,p[:,0],p[:,1])
            if har.all() or not har.any(): continue
            o=int(np.flatnonzero(har)[0]); p=np.roll(p,-o,0); har=np.roll(har,-o); e=np.flatnonzero(np.diff(np.r_[1,har.astype(int),1]))
            for i,j in zip(e[::2],e[1::2]):
                lg=(j-i)*L/N; sv=[set_[k][2] for k in SP.query(LineString(p[np.arange(i,j+1)%N]),predicate='dwithin',distance=2)] if SP is not None else []; bel_=len(sv)>0 and sv.count('b')>=.5*len(sv)
                if lg>12 and len(sv)>1 and sv.count('g')>=.7*len(sv): continue   # fotos fra alle sider viser græs hele vejen: så er det græs
                q=p[np.arange(i-20,j+20)%N]; u=q[-21]-q[20]; ll=np.hypot(*u)   # 20 skridt = 10 m fortov til hver side
                kort=lg<=12; fr=6 if kort else 20
                if lg>(2*HUL if bel_ else HUL) or ll<(.6 if kort else .9)*lg or not(har[np.arange(i-fr,i)%N].mean()>.9 and har[np.arange(j,j+fr)%N].mean()>.9): continue
                ret=[(b-a_)/max(np.hypot(*(b-a_)),1e-6) for a_,b in((q[20-fr],q[19]),(q[20],q[-21]),(q[-20],q[-21+fr]))]
                if not kort and min(ret[0]@ret[1],ret[1]@ret[2])<.94 or not kort and ret[0]@ret[2]<.9: continue   # et hjørne: her drejer fortovet ned ad en anden vej (20 grader for hver side, 26 i alt: en blød kurve må gerne)
                w=[]; side=0
                for k,rr in((15,ret[0]),(18,ret[0]),(-16,ret[2]),(-19,ret[2])):
                    n=np.array([-rr[1],rr[0]]); m={}
                    for sd in(1,-1):
                        l=LineString([q[k]+n*sd*.02,q[k]+n*sd*5]); m[sd]=max([g.length for z in FT.query(l) for d in [l.intersection(FP[z])] for g in getattr(d,'geoms',[d]) if g.geom_type=='LineString' and Point(q[k]).distance(g)<.25] or [0])
                    sd=max(m,key=m.get); w.append(m[sd]); side+=sd
                b=float(np.median(w))
                if b<.6 or abs(side)<4: continue
                e_=make_valid(LineString(q[17:-17]).buffer(b*(1 if side>0 else -1),single_sided=True,join_style='mitre'))
                if andet is not None and e_.intersection(andet).area>.3*e_.area: continue
                ny.append(e_); n_+=lg
    if not ny: return F,0,0
    fyld=unary_union(ny).difference(unary_union([A,hus])); return unary_union([F,*poly(fyld.buffer(.02))]).difference(A),len(ny),n_
def kantsten(A,F,slags=(),bel=None,heller=(),kant=()):   # kantstenene: [(slags, punkter, fortovets bredde i hvert punkt målt langs geringen, kantstenens højde i cm)]. slags 1 = fliser, 2 = asfalt, 3 = helle. Hvor fotoet viser græs (en rabat), er der ingen kantsten
    FP=poly(F); FT=STRtree(FP) if FP else None; ST_=STRtree([Point(q[0],q[1]) for q in slags]) if len(slags) else None; kode={'f':1,'a':2,'g':3}; ud=[]; rabat=[]
    from scipy.spatial import cKDTree
    KV=np.array([q[2] for q in kant],float); KT=cKDTree(np.array([q[:2] for q in kant],float)) if len(kant) else None
    def bred(p,mi,sk,T_,PP,halv=False):
        w=np.full(len(p),.3)
        for i,(q,m_) in enumerate(zip(p,mi)):
            r=LineString([q+m_*.04,q+m_*6*sk[i]]); d=[e for k in T_.query(r) for e in getattr(r.intersection(PP[k]),'geoms',[r.intersection(PP[k])]) if e.geom_type=='LineString' and Point(q).distance(e)<.15]
            if d: w[i]=max(.3,max(e.length for e in d)+.04)*(.5 if halv else 1)
        return w
    for c in kantlinjer(A,F):
        d=np.r_[0,np.cumsum(np.hypot(*np.diff(c,axis=0).T))]; s=np.unique(np.r_[d,np.arange(0,d[-1],2.5)]); s=s[np.r_[True,np.diff(s)>.2]]; s[-1]=d[-1]; p=np.c_[np.interp(s,d,c[:,0]),np.interp(s,d,c[:,1])]
        if len(p)<2: continue
        mi,sk=gering(p); w=bred(p,mi,sk,FT,FP); w=np.minimum(w,5*sk); w[1:-1]=np.median(np.c_[w[:-2],w[1:-1],w[2:]],1); k=np.zeros(len(p),int)
        if ST_ is not None:
            i,j=ST_.query_nearest(points(p),max_distance=5,all_matches=False); k[i]=[kode.get(slags[e][2],0) for e in j]
        if not k.any(): k[:]=2
        har=np.flatnonzero(k); k=k[har[np.abs(np.arange(len(k))[:,None]-har[None]).argmin(1)]]; k=flertal(k,s); lb=np.flatnonzero(np.r_[True,k[1:]!=k[:-1],True])   # huller fyldes fra den nærmeste måling, og enlige afvigere rettes
        while len(lb)>2:   # stykker under 8 m får naboens slags
            lg=s[np.minimum(lb[1:],len(s)-1)]-s[lb[:-1]]; e=int(lg.argmin())
            if lg[e]>=8: break
            k[lb[e]:lb[e+1]]=k[lb[e+1]] if e==0 else k[lb[e]-1]; lb=np.flatnonzero(np.r_[True,k[1:]!=k[:-1],True])
        for e in range(1,len(lb)-2):   # "græs" midt i et fortov er en trækrone eller en hæk, der dækker det på fotoet: fortovet fortsætter. Set efter i Stensballe: det gjaldt stort set alle 40 steder
            if k[lb[e]]==3 and k[lb[e]-1]!=3 and k[lb[e+1]]!=3 and s[lb[e+1]]-s[lb[e]]<=HUL: k[lb[e]:lb[e+1]]=k[lb[e]-1]
        for e in range(1,len(lb)-2):   # et kort stykke af en anden slags midt i et ellers ens fortov er en målefejl: fortovet ser ens ud på begge sider og fortsætter
            if k[lb[e]]!=3 and k[lb[e]-1]==k[lb[e+1]]!=3 and s[lb[e+1]]-s[lb[e]]<=ENS: k[lb[e]:lb[e+1]]=k[lb[e]-1]
        lb=np.flatnonzero(np.r_[True,k[1:]!=k[:-1],True])
        h=np.full(len(p),round(KLOFT*100))
        if bel is not None:   # ud for en indkørsel er kantstenen sænket: der ligger belægning lige bag fortovet
            bag=p+mi*(w+.7)[:,None]; h[contains_xy(bel,bag[:,0],bag[:,1])&(w<4*sk)]=round(SAENKET*100); h[1:-1]=np.where((h[:-2]==h[2:]),h[:-2],h[1:-1])
        if KT is not None:   # er kantstenens højde målt (kantmaal.py), gælder målingen: lavt spring er en sænket kantsten, og resten får stykkets typiske højde
            dm,im=KT.query(p); ok=dm<1.5; v=KV[im]; hoej=ok&(v>=LAVT)
            if ok.any():
                la=ok&~hoej
                for a_,b_ in stykker_(la): la[a_:b_]&=s[min(b_,len(s)-1)]-s[a_]>=2.
                for a_,b_ in stykker_(~la): la[a_:b_]|=(s[min(b_,len(s)-1)]-s[a_]<2.)&ok[a_:b_]
                h=np.where(ok,np.where(la,round(SAENKET*100),int(np.clip(round(float(np.median(v[hoej]))),6,12)) if hoej.any() else round(KLOFT*100)),h)
        for a_,b_ in zip(lb[:-1],lb[1:]):
            b_=min(b_+1,len(p))
            if b_-a_<2: continue
            (rabat if k[a_]==3 else ud).append((int(k[a_]),p[a_:b_],w[a_:b_],h[a_:b_]))
    for e in heller:   # en helle er hævet og har kantsten hele vejen rundt
        for q in poly(e):
            p=np.array(orient(q).exterior.coords); d=np.r_[0,np.cumsum(np.hypot(*np.diff(p,axis=0).T))]; s=np.unique(np.r_[d,np.arange(0,d[-1],2.5)]); s=s[np.r_[True,np.diff(s)>.2]]; s[-1]=d[-1]; p=np.c_[np.interp(s,d,p[:,0]),np.interp(s,d,p[:,1])]; mi,sk=gering(p,True); w=bred(p,mi,sk,STRtree([q]),[q],True); ud.append((3,p,np.minimum(w,3*sk),np.full(len(p),round(KLOFT*100))))
    return ud,rabat
def bag_kanten(k,ekstra=.4):   # fladen fra et stykke kantsten og ind over fortovet
    return unary_union([LineString(p).buffer(float(w.max())+ekstra,single_sided=True,cap_style='flat',join_style='mitre') for _,p,w,_ in k]) if k else Polygon()
def kant_i_felter(K,x0,y0,br):   # kantstenene delt i felter på 125 m: {felt: [(slags, punkter, bredder, højder)]}
    ud=collections.defaultdict(list); n=int(br/CEL)
    for t_,p,w,h in K:
        c=np.floor(((p[:-1]+p[1:])/2-(x0,y0))/CEL).astype(int); a=0
        for e in range(1,len(c)+1):
            if e==len(c) or (c[e]!=c[a]).any():
                if 0<=c[a][0]<n and 0<=c[a][1]<n: ud[f'{c[a][0]}_{c[a][1]}'].append((t_,p[a:e+1],w[a:e+1],h[a:e+1]))
                a=e
    return dict(ud)
def paent(net,veje,huse=()):   # vejhjørner bliver runde som en rigtig kantsten, og fortovet får samme bredde hele vejen rundt om hjørnet
    ender=collections.defaultdict(set); [ender[tuple(np.round(p,1))].add(i) for i,v in enumerate(veje) if v['type'] in KOERE|{'service'} for p in v['linje']]; tal=collections.Counter(tuple(np.round(p,1)) for v in veje if v['type'] in KOERE|{'service'} for k,p in enumerate(v['linje']) for _ in range(1 if k in(0,len(v['linje'])-1) else 2)); her=unary_union([Point(*p).buffer(17) for p,n in tal.items() if n>2]); A,F=net['asfalt'],net['fortov']; hus=unary_union(list(huse)).buffer(.5) if len(huse) else Polygon()
    ny=[]; T=STRtree(poly(F)); FP=poly(F)
    for e in poly(A.buffer(RUND,quad_segs=8).buffer(-RUND,quad_segs=8).difference(A).intersection(her)):
        if e.area<.15 or e.area>22: continue
        ny.append(e)
    fyld=unary_union(ny).buffer(.03).difference(hus) if ny else Polygon(); A2=unary_union([A,fyld]); ring=unary_union([e.buffer(1.5,quad_segs=6) for e in ny if len(T.query(e.buffer(.4),predicate='intersects'))]) if ny else Polygon()   # hjørner med fortov beholder et fortov
    ring=ring.difference(unary_union([A2,hus])).intersection(A2.buffer(1.5)); hjoerne=ring.intersection(F.buffer(1.7)); F2=unary_union([F,hjoerne]).difference(A2).buffer(-.35).buffer(.35,quad_segs=4)
    return {**net,'asfalt':A2,'fortov':F2,**{k:net[k].difference(unary_union([A2,hjoerne])) for k in net if k not in('asfalt','fortov')}}
def klip_linje(l,F):   # en linje på langs uden det, der ligger inde i fladen F. Stregerne bliver liggende, hvor de lå (fasen regnes om)
    g=LineString(l['punkter']); r=g.difference(F); ud=[]
    for e in getattr(r,'geoms',[r]):
        if e.geom_type!='LineString' or e.length<max(1.5,l.get('stribe',0)): continue
        d={**l,'punkter':np.round(np.array(e.coords),2).tolist()}
        if l.get('stribe'): d['fase']=round(float((l.get('fase',0)-g.project(Point(e.coords[0])))%(l['stribe']+l['mellemrum'])),2)
        ud.append(d)
    return ud
def fra_siden(ting,skraa):   # fortovets slags dér, hvor de lodrette fotos var i tvivl, afgjort af vejskraa.py. Ser to fotos belægning, er det fortov; ellers er det enten græs eller ukendt (som det nærmeste, der kunne måles)
    if not ting or not skraa or not skraa.get('fortov'): return ting
    sv={(q[0],q[1]):q for q in skraa['fortov']}; ny=[]
    for q in ting.get('fortov',[]):
        s=sv.get((q[0],q[1])) if q[2] in 'g?' else None; ny.append(q if s is None else [q[0],q[1],{'g':'g','?':'?'}.get(s[2],'?' if s[3] is None else 'a' if s[3]<3 else 'f')])
    return {**ting,'fortov':ny}
def rettet(ting,striber,ret):   # rettelser lavet i hånden (data/veje/<område>_ret.json) lægges oven på det målte. De overlever, at vejting.py og striber.py køres igen
    ting=dict(ting or {}); ret=ret or {}
    if ret.get('fortov'):   # fortovets slags i en omkreds: f = fliser, a = asfalt, g = græs
        fo=[list(q) for q in ting.get('fortov',[])]
        for r in ret['fortov']:
            for q in fo:
                if math.hypot(q[0]-r['punkt'][0],q[1]-r['punkt'][1])<=r.get('radius',15): q[2]=r['slags']
            fo.append([*r['punkt'],r['slags']])
        ting['fortov']=fo
    cirk=lambda rs:unary_union([Point(r['punkt']).buffer(r.get('radius',3)) for r in rs]) if rs else Polygon()
    fj=cirk([r for r in ret.get('fjern',[]) if r.get('kun')!='regel']); fr=unary_union([fj,cirk([r for r in ret.get('fjern',[]) if r.get('kun')=='regel'])])   # "kun": "regel" fjerner kun det, der er tegnet efter reglerne. Den målte maling bliver liggende og tegnes, som den er målt
    if striber is not None and (ret.get('linjer') or ret.get('maerker') or not fr.is_empty):   # striber, der ikke findes, fjernes i en omkreds; striber, der mangler, skrives ind i samme form som i <område>_striber.json
        striber={**striber,'linjer':[e for l in striber.get('linjer',[]) for e in (klip_linje(l,fr) if not fr.is_empty else [l])]+ret.get('linjer',[]),'maerker':[q for q in striber.get('maerker',[]) if fr.is_empty or not unary_union(stribe_maerke(q)).intersects(fr)]+ret.get('maerker',[])}
    return ting,striber,fj
def flader(veje,m,huse=(),haver=(),andet=(),baner=(),P0=print,ting=None,striber=None,ret=None,skraa=None,kant=None,pbaase=None,broer=None):   # lagene delt i felter på 125 meter, klar til siden. m: den målte jord. Resten er til at finde haverne: huse, boligområder og parker, og det, der ikke er have (marker, skov, strand)
    skraa=skraa or {}; ting,striber,fj=rettet(fra_siden(ting,skraa),striber,ret); x0,y0,br=m['felt']; f=lambda r:np.array(r).reshape(-1,2); g=lag(veje); P=lambda r:make_valid(Polygon(f(r[0]),[f(q) for q in r[1:]])); g.update({k:unary_union([P(r) for r in m['vejnet'][k]]) for k in m.get('vejnet',{})}); 
    if m.get('vejnet'):   # de målte kanter rettes ud, før hjørnerne rundes. Kørebanen bestemmer: det, den giver fra sig, går til fortovet ved siden af
        A0,F0=g['asfalt'],g['fortov']; A1=lige(A0); g.update({k:lige(g[k]).difference(A1) for k in m['vejnet'] if k not in('asfalt','fortov')}); g['asfalt']=A1; g['fortov']=unary_union([lige(F0),A0.difference(A1).intersection(F0.buffer(.25))]).difference(A1)
        g.update(paent({k:g[k] for k in m['vejnet']},veje,huse)); g['fortov'],n1,n2=luk_huller(g['asfalt'],g['fortov'],huse,unary_union([g[k] for k in('sti','stigrus','vejgrus') if k in g]),skraa.get('huller',())); P0('huller i fortovet lukket',n1,'steder,',round(n2),'m')
        g.update({k:g[k].difference(g['fortov']) for k in m['vejnet'] if k not in('asfalt','fortov')})
    if m.get('maerker'):   # målte striber afløser de skønnede. Det, striber.py har genkendt, tegnes efter reglerne; resten tegnes, som det er målt
        q=unary_union([box(a,b,a+c,b+d) for a,b,c,d in m['maerker_felt']]); pl=[e for e in (make_valid(Polygon(f(r))) for r in m['maerker']) if fj.is_empty or not e.intersects(fj)]; R=efter_reglen(striber) if striber else []; fod=[e for _,e in R if not e.is_empty]
        pl=med_huller(pl); hl=[make_valid(Polygon(f(r))) for r in (striber or {}).get('felter',[])]
        if hl: HL=STRtree(hl); pl=[make_valid(e.difference(unary_union([hl[i] for i in k]))) if len(k:=HL.query(e,predicate='intersects')) and e.area>3 else e for e in pl]; pl=[e for e in pl if not e.is_empty]
        if fod: FT=STRtree(fod); pl=[e for e in pl if sum(e.intersection(fod[i]).area for i in FT.query(e))<.5*e.area]
        pl,nej=ikke_maling(pl,g,unary_union([P(r) for k,*r in m.get('belaegning',[]) if k=='moerk']),list(huse),fod,veje,unary_union([Point(r['punkt']).buffer(r.get('radius',5)) for r in (ret or {}).get('behold',[])]) if (ret or {}).get('behold') else None,skraa.get('pletter')); P0('pletter, der ikke er maling:',nej)
        g['striber']=unary_union([g['striber'].difference(q),*pl,*(e for l,_ in R for e in l)]); P0('striber efter reglerne',sum(len(l) for l,_ in R),'flader i',len(R),'ting; målte pletter tilbage',len(pl),'af',len(m['maerker']))
    pb=Polygon()
    if pbaase and pbaase.get('linjer'):   # p-båsene fra pbaase.py tegnes lige og ens. Det, der er målt af de samme streger, tages væk
        pl=[LineString([l[:2],l[2:]]) for l in pbaase['linjer']]; pb=unary_union([l.buffer(.05,cap_style='flat') for l in pl]).difference(unary_union([g['fortov'],*(huse if len(huse) else [])])); om=unary_union([l.buffer(.6) for l in pl]); om=om.union(om.buffer(1.3).buffer(-1.3))
        g['striber']=unary_union([pb,*[e for e in poly(g['striber']) if e.intersection(om).area<.5*e.area]]); bl=[(k,P(q)) for k,*q in m.get('belaegning',[])]   # er en del af p-pladsen blevet til græs, lægges der belægning under båsene og i gangen mellem dem
        fy=unary_union([l.buffer(6.5) for l in pl]).buffer(-5.5).difference(unary_union([*(e for _,e in bl),g['asfalt'],g['sti'],g['fortov'],*(huse if len(huse) else [])])).buffer(-2).buffer(2.4); n=0
        for e in poly(fy):
            if e.area>40 and bl: k=min(bl,key=lambda q:q[1].distance(e)-1e-4*q[1].intersection(e.buffer(1)).area)[0]; m['belaegning']=[*m['belaegning'],*([k,np.round(np.array(q.exterior.coords)[:-1],2).ravel().tolist()] for q in poly(e.simplify(.2)))]; n+=e.area
        P0('p-båse',len(pl),'streger; ny belægning under dem',round(n),'m²')
    for r in (broer or {}).get('broer',[]):   # under en vejbro skal den øverste vejs striber ikke ligge på den nederste vej
        if r['under']!='vej': continue
        a,c=np.array(r['p']).reshape(2,2); u=(c-a)/np.hypot(*(c-a)); daek=LineString([a,c]).buffer(r['b'],cap_style='flat'); ud=[]
        for e in poly(g['striber']):
            if e.intersects(daek):
                k=np.array(e.minimum_rotated_rectangle.exterior.coords); k=max(k[1]-k[0],k[2]-k[1],key=lambda q:np.hypot(*q)); e=e.difference(daek) if abs(k@u)/max(np.hypot(*k),1e-6)>.9 else e
            ud.append(e)
        g['striber']=unary_union(ud)
    mk=unary_union([P(r) for k,*r in m.get('belaegning',[]) if k=='moerk'])   # store p-pladser med mørk asfalt: båsene er også striber, og stumper af sti og fortov inde på pladsen tegnes ikke
    if not mk.is_empty:   # stumperne er skåret ud af pladsen som smalle kiler. De fyldes med asfalt, og stien slutter ved pladsens kant
        luk=mk.buffer(2.5,join_style='mitre').buffer(-2.5,join_style='mitre'); fyld=unary_union([g[k].intersection(luk) for k in('sti','stigrus','fortov')]).buffer(.35,join_style='mitre')
        g.update({k:g[k].difference(luk.buffer(.3)) for k in('sti','stigrus','fortov')}); m['belaegning']=[*m['belaegning'],*(['moerk',np.round(np.array(e.exterior.coords)[:-1],2).ravel().tolist()] for e in poly(fyld) if e.area>.5)]; mk=unary_union([mk,fyld])
    ting=ting or {}; ramme=box(x0,y0,x0+br,y0+br); hel=unary_union([make_valid(Polygon(f(r))) for r in ting.get('heller',[])]).intersection(ramme) if ting.get('heller') else Polygon(); g['asfalt']=g['asfalt'].difference(hel); g['helle']=hel
    sp=g['fortov'].buffer(.3,join_style='mitre').intersection(g['asfalt'].buffer(.3)).difference(unary_union([g['asfalt'],hel,*(g[k] for k in('sti','stigrus','vejgrus') if k in g),*huse])); g['fortov']=unary_union([g['fortov'],sp]).buffer(.01).buffer(-.01)   # kanterne rettes ud hver for sig og kan ende nogle centimeter fra hinanden. Sprækken lukkes, ellers mangler kantstenen dér
    K,rabat=kantsten(g['asfalt'],g['fortov'],ting.get('fortov',()),unary_union([make_valid(Polygon(f(r[0]))) for k,*r in m.get('belaegning',[])]) if m.get('belaegning') else None,poly(hel),(kant or {}).get('kant',())) if m.get('vejnet') else ([],[])
    ra=bag_kanten(rabat,.6).intersection(g['fortov']); fa=bag_kanten([k for k in K if k[0]==2]).intersection(g['fortov']).difference(ra); g['fortova']=fa; g['fortov']=g['fortov'].difference(unary_union([ra,fa]))   # rabatten er græs og tegnes ikke som fortov; fortov af asfalt får sit eget lag
    g['sten']=unary_union([*(LineString(p).buffer(KANTB,single_sided=True,cap_style='flat',join_style='mitre') for k,p,_,_ in K if k<3),hel.difference(hel.buffer(-KANTB))]) if K else Polygon()
    g['striber']=g['striber'].intersection(unary_union([unary_union([g['asfalt'],g['sti'],mk]).buffer(-.05),pb])); P0('kantsten',len(K),'stykker',round(sum(LineString(p).length for _,p,_,_ in K)/1000,1),'km, heraf med fliser',round(sum(LineString(p).length for k,p,_,_ in K if k==1)/1000,1),'asfalt',round(sum(LineString(p).length for k,p,_,_ in K if k==2)/1000,1),'sænket ved indkørsler',round(sum(2.5*(h<5).sum() for *_,h in K)/1000,1),'rabat',round(sum(LineString(p).length for _,p,_,_ in rabat)/1000,1),'heller',len(poly(hel)))
    vej=unary_union([g['fortov'],g['fortova'],g['asfalt'].buffer(KANT),hel,g['vejgrus'],g['stigrus'],g['sti']]); bel=collections.defaultdict(list); alle=[]; T=STRtree(poly(vej)); vp=poly(vej)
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
    return ud,g,kant_i_felter(K,x0,y0,br)
