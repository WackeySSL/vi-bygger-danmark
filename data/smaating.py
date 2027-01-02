# Små ting udendørs: havemøbler, trampoliner, drivhuse, gynger, mål, bænke og borde. Kør: python smaating.py <by> <område> <trin> ... --noegle <fil med nøgle>
#   ark [felt ...]      laver ark til at læse: fotoet lige ovenfra, 62,5 gange 62,5 meter pr. ark, kun hvor der er huse, stier, baner eller legepladser
#   placer              samler det læste med OpenStreetMap, retter pladsen til og smider det væk, der ikke kan stå der. Kør byg.py først: der tjekkes mod det, siden tegner
#   stikproeve [antal]  laver ark med tilfældige ting set ovenfra og fra siden, så træfsikkerheden kan tælles
# Det, du eller din AI læser, skrives i data/smaating/<område>/<felt>.json: {"<arkets nummer>":[[slags,x1,y1,x2,y2,bredde],...]}. Reglerne står i OPSKRIFT.md, afsnittet "Små ting".
# Resultat: side/<by>-smaating.json, som siden henter for sig selv. Arkene ligger i data/raa/<by>/smaating/ og kommer ikke med i projektet.
# Kilder: Skråfoto og GeoDanmark (CC BY 4.0) og OpenStreetMap (ODbL).
import glob,gzip,random,collections,zlib,base64,urllib.parse
from concurrent.futures import ThreadPoolExecutor
from PIL import ImageDraw,ImageFont
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,nearest_points
import shapely
from shapely import STRtree,make_valid,contains_xy
from foto import *
ARK,RAND,PX=62.5,2.5,.0625; N=int(FELT/ARK); UD=RAA+'smaating/'; LAEST=f'{HER}/smaating/{OMR}/'; OSMFIL=RAA+f'smaating_osm_{OMR}.json'
skrift=ImageFont.load_default(14)
# ---------- OpenStreetMap ----------
OSM_SLAGS={('amenity','bench'):'baenk',('leisure','picnic_table'):'bordbaenk',('amenity','waste_basket'):'skraldespand',('amenity','bicycle_parking'):'cykelstativ',('man_made','flagpole'):'flagstang',('tourism','information'):'tavle',('amenity','post_box'):'postkasse',
 ('playground','slide'):'rutsjebane',('playground','swing'):'gynge',('playground','basketswing'):'gynge',('playground','climbingframe'):'klatrestativ',('playground','structure'):'klatrestativ',('playground','sandpit'):'sandkasse',('playground','seesaw'):'vippe',('playground','roundabout'):'karrusel',('playground','playhouse'):'legehus'}
def osm():
    if not os.path.exists(OSMFIL):
        C=hg.C['midte']; f=lambda x,y:(C[0]+y/hg.KY,C[1]+x/hg.KX); a,c=f(GX,GY),f(GX+BRED,GY+BRED); bb=f'{a[0]:.5f},{a[1]:.5f},{c[0]:.5f},{c[1]:.5f}'
        q='[out:json][timeout:60];('+''.join(f'nwr["{k}"="{v}"]({bb});' for k,v in OSM_SLAGS)+f'nwr["leisure"~"^(playground|pitch|park|marina|swimming_area|bathing_place)$"]({bb});way["man_made"="pier"]({bb});nwr["tourism"="camp_site"]({bb}););out body geom;'
        for n in range(4):
            try: r=urllib.request.urlopen(urllib.request.Request(('https://overpass-api.de/api/interpreter','https://overpass.kumi.systems/api/interpreter')[n%2],urllib.parse.urlencode({'data':q}).encode(),{'User-Agent':'vi-bygger-danmark'}),timeout=70).read(); json.loads(r)['elements']; open(OSMFIL,'wb').write(r); break
            except Exception as e: fejl=e; time.sleep(4)
        else: sys.exit(f'Kunne ikke hente fra OpenStreetMap: {fejl}')
    C=hg.C['midte']; xy=lambda e:((e['lon']-C[1])*hg.KX,(e['lat']-C[0])*hg.KY); ud=[]
    for e in json.load(open(OSMFIL))['elements']:
        if e['type']=='node': g=Point(xy(e))
        elif len(e.get('geometry',[]))>2: p=[xy(q) for q in e['geometry']]; g=make_valid(Polygon(p)) if p[0]==p[-1] else LineString(p)
        else: continue
        ud.append((e.get('tags',{}),g))
    return ud
# ---------- ark ----------
def ovenfra(x0,y0,bx,by,px,f=None):   # fotoet lagt fladt ned på jorden. Øverst er nord
    X,Y=np.meshgrid(np.arange(x0+px/2,x0+bx,px),np.arange(y0+by-px/2,y0,-px)); E,Nn=til(X,Y); Z=jord(X,Y); f=f or next(iter(lodrette(E,Nn,Z,40,1)),None)
    if f is None: return None
    F=foto(f); u,v=F.ret(E,Nn,Z); m=(u>1)&(v>1)&(u<F.B-2)&(v<F.H-2); ud=np.zeros((*X.shape,3),np.uint8); ud[m]=F.smp(u,v,m)[...,:3].clip(0,255); return ud
def steder():   # de ark, det er værd at læse
    J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2)).buffer(0)
    G=[Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0) for h in json.load(open(f'{HER}/huse/{OMR}.json',encoding='utf8'))['huse'].values() for d in h['dele'] if len(d.get('p',[]))>5]+[fl(r) for k in('sti','stigrus') for r in J['vejnet'].get(k,[])]+[g for t,g in osm() if t.get('leisure')!='park']; T=STRtree(G); ud={}
    for fi in range(int(BRED//FELT)):
        for fj in range(int(BRED//FELT)):
            for i in range(N):
                for j in range(N):
                    x,y=GX+fi*FELT+i*ARK,GY+fj*FELT+j*ARK
                    if len(T.query(box(x,y,x+ARK,y+ARK),predicate='intersects')): ud.setdefault(f'{fi}_{fj}',[]).append(f'{i}{j}')
    return ud
def lav_ark(a):
    navn,nr=a; p=f'{UD}ark/{OMR}_{navn}_{nr}.jpg'
    if os.path.exists(p): return
    x,y=felt(navn); x+=int(nr[0])*ARK; y+=int(nr[1])*ARK; b=ARK+2*RAND; A=ovenfra(x-RAND,y-RAND,b,b,PX)
    if A is None: print('intet foto',navn,nr); return
    im=Image.fromarray(A); d=ImageDraw.Draw(im); u=lambda q:(q+RAND)/PX; w=lambda q:(ARK+RAND-q)/PX; r=RAND/PX; e=ARK/PX
    d.rectangle([r,r,r+e,r+e],outline=(255,230,0))
    for q in range(0,61,5):
        for h in range(0,61,5):
            s=5 if q%10==0 and h%10==0 else 1; d.line([u(q)-s,w(h),u(q)+s,w(h)],fill=(255,230,0)); d.line([u(q),w(h)-s,u(q),w(h)+s],fill=(255,230,0))
        t=str(q)
        for P in((u(q)-7,2),(u(q)-7,r+e+20),(4,w(q)-8),(r+e+8,w(q)-8)): d.rectangle([P[0]-2,P[1],P[0]+17,P[1]+17],fill=(0,0,0)); d.text(P,t,fill=(255,230,0),font=skrift)
    im.save(p,quality=90)
def ark():
    os.makedirs(UD+'ark',exist_ok=True); S=steder(); v=ARG[1:]; L=[(f,n) for f,l in S.items() if not v or f in v for n in l]; print(len(L),'ark i',len({f for f,_ in L}),'felter',flush=True); json.dump(S,open(UD+f'{OMR}_ark.json','w')); T=time.time()
    liste(); noegle()
    with ThreadPoolExecutor(5) as ex:
        for k,_ in enumerate(ex.map(lav_ark,L)):
            if k%100==99: print(k+1,round(time.time()-T),'s',flush=True)
# ---------- det læste ----------
def laes(mappe=LAEST):   # [slags, x1,y1,x2,y2, bredde, tal] i byens meter
    ud=[]
    for p in sorted(glob.glob(f'{mappe}/*.json')):
        navn=os.path.basename(p)[:-5]; fx,fy=felt(navn)
        for nr,L in json.load(open(p,encoding='utf8')).items():
            ox,oy=fx+int(nr[0])*ARK,fy+int(nr[1])*ARK
            for q in L: ud.append([q[0],*(round(v+o,2) for v,o in zip(q[1:5],(ox,oy,ox,oy))),float(q[5]),q[6] if len(q)>6 and isinstance(q[6],(int,float)) else 0,f'{navn}_{nr}'])
    return ud
# ---------- placér ----------
MAAL=dict(havebord=(.6,4.5,.5,2.2),sofa=(1,4.5,.6,3.5),liggestol=(1.4,2.3,.5,.9),parasol=(1.6,5,1.6,5),pavillon=(2,7,2,6),trampolin=(1.5,5.6,1.5,5.2),gynge=(1.4,9,1.2,3),rutsjebane=(1.5,8,.4,1.2),klatrestativ=(1,9,1,7),legehus=(1,3.5,1,3),sandkasse=(.9,10,.9,10),vippe=(1.8,5,.3,.6),karrusel=(1,4,1,4),drivhus=(1.5,9,1.3,5),pool=(1.5,16,1.3,9),spabad=(1.3,3,1.3,3),hoejbed=(.7,8,.4,2.5),braende=(.8,9,.4,1.5),baalsted=(.6,3,.6,3),toerrestativ=(1.5,4.5,1.5,4.5),maal=(.9,7.6,.5,2.5),basket=(.1,3,.1,3),baenk=(1,4,.4,.8),bordbaenk=(1.4,3.5,1.3,2.2),cykelstativ=(1,30,.4,2.2),flagstang=(0,1,.1,.1),badebro=(2,80,.6,4),skraldespand=(0,1,.1,1),tavle=(0,3,.1,1),postkasse=(0,1,.1,1))   # længde og bredde, mindst og størst
RUND={'parasol','trampolin','karrusel','baalsted','toerrestativ'}; PUNKT={'flagstang','skraldespand','tavle','postkasse','basket'}; FOTOFARVE={'havebord','parasol','pavillon','sofa','liggestol','legehus','spabad','badebro','bordbaenk','baenk','trampolin'}
FAST=dict(gynge='#8a6a48',rutsjebane='#c9562e',klatrestativ='#8a5a3c',vippe='#b5482f',karrusel='#4a7d8c',pool='#c9d2d2',skraldespand='#3f5a46',baenk='#8a6a48',bordbaenk='#9b7c58',badebro='#a08c70')
VED_VEJ={'skraldespand','baenk','cykelstativ','tavle','postkasse','bordbaenk'}   # må stå på en plads eller et fortov, bare ikke på kørebane og sti
def ud_(s,t='<u2'): return np.frombuffer(zlib.decompress(base64.b64decode(s)),t)
def flader(g): g=make_valid(g if hasattr(g,'geom_type') else Polygon(g)); return unary_union([q for q in getattr(g,'geoms',[g]) if 'Polygon' in q.geom_type])
def kortet():   # det, siden tegner i området: huse, kørebane, stier, hække og planter
    D=json.load(open(f'{HER}/../side/{BY}.json',encoding='utf8')); X0,X1,Y0,Y1,_,Q=D['RAMME']; ram=box(GX-20,GY-20,GX+BRED+20,GY+BRED+20); H=D['HUSE']; n=H['n']; h=ud_(H['h'],'u1').astype(int); s=ud_(H['s']); c=ud_(H['c'],'<i2'); m=len(c)//2; o=0; huse=[]
    for i in range(n):
        k=h[6*n+i]; p=np.cumsum(np.r_[[[0,0]],np.c_[c[o:o+k-1],c[m+o:m+o+k-1]]/10],0)+(s[2*i]/Q+X0,s[2*i+1]/Q+Y0); o+=k-1
        if ram.contains(Point(p[0])): huse.append(Polygon(p).buffer(0))
    J=next(j for j in D['JORD'] if j['navn']==OMR); lag={}
    for navn,l in J['lag'].items():
        if navn not in('asfalt','vejgrus','sti','stigrus','fortov','fortova'): continue
        ce,ln,ko=ud_(l['ce']),ud_(l['ln']).astype(int),ud_(l['ko'],'<i2'); m=len(ko)//2; a=o=0; G=[]
        for i in range(0,len(ce),3):
            g=Polygon()
            for r in range(ce[i+2]):
                k=ln[a]; a+=1; q=flader(np.cumsum(np.c_[ko[o:o+k],ko[m+o:m+o+k]],0)/20+(J['felt'][0]+int(ce[i])*125,J["felt"][1]+int(ce[i+1])*125)) if k>2 else Polygon(); o+=k; g=flader(shapely.symmetric_difference(g,q,grid_size=.01))   # en ring inde i en anden er et hul
            G+=[q for q in getattr(g,'geoms',[g]) if q.geom_type=='Polygon' and not q.is_empty]
        lag[navn]=G
    hn=ud_(J['hn'],'u1').astype(int); m=len(hn)//4; c=ud_(J['hp'],'<i2').astype(int); k=len(c)//2; x=np.cumsum(c[:k])%65536/20+J['felt'][0]; y=np.cumsum(c[k:])%65536/20+J['felt'][1]; o=0; hk=[]
    for i in range(m): hk.append(LineString(np.c_[x[o:o+hn[i]],y[o:o+hn[i]]]).buffer(hn[2*m+i]/200,cap_style='flat')); o+=hn[i]
    n=D['TRAE']['n']; u=ud_(D['TRAE']['d'],'u1'); tx,ty=u[:2*n].view('<u2')/Q+X0,u[2*n:4*n].view('<u2')/Q+Y0; i=(tx>GX)&(tx<GX+BRED)&(ty>GY)&(ty<GY+BRED); return huse,lag,hk,np.c_[tx,ty,u[4*n:5*n]/6,u[5*n:6*n]/10][i],[b for b in D['BANER']]
def farve(t):   # tingens farve på fotoet, regnet om til den farve, skærmen skal have
    import skaerm
    if t[0] not in FOTOFARVE: return FAST.get(t[0],'#b8b4aa')
    c=np.array([(t[1]+t[3])/2,(t[2]+t[4])/2]); b=max(2,np.hypot(t[3]-t[1],t[4]-t[2])+.5); A=ovenfra(*(c-b/2),b,b,.05)
    if A is None: return FAST.get(t[0],'#b8b4aa')
    n=A.shape[0]; X,Y=np.meshgrid(c[0]-b/2+(np.arange(A.shape[1])+.5)*.05,c[1]+b/2-(np.arange(n)+.5)*.05); g=Polygon(hjoerner(t)); i=contains_xy(g.buffer(-.15 if t[5]>.6 else 0),X,Y); r=np.hypot(X-c[0],Y-c[1])/(b-.5)*2
    if t[0]=='trampolin': i=(r>.86)&(r<1)
    if i.sum()<20: return FAST.get(t[0],'#b8b4aa')
    q=A[i].astype(float); l=q.mean(1); q=q[l>=np.percentile(l,40)]; return skaerm.hx(skaerm.bag(np.median(q,0)))
def placer():
    huse,lag,hk,TR,baner=kortet(); HT,KT=STRtree(huse),STRtree(hk); vej=[*lag.get('asfalt',[]),*lag.get('vejgrus',[])]; sti=[*lag.get('sti',[]),*lag.get('stigrus',[])]; fort=[*lag.get('fortov',[]),*lag.get('fortova',[])]; VT,ST_,FT=STRtree(vej),STRtree(sti),STRtree(fort); TT=STRtree([Point(p) for p in TR[:,:2]]); tal=collections.Counter(); O=osm(); ting=laes(); print('læst',len(ting),'i',len(glob.glob(LAEST+'*.json')),'felter')
    def kend(t):   # samme ting på to ark, eller to gange på det samme
        return (t[1]+t[3])/2,(t[2]+t[4])/2
    for t,g in O:
        k=next((v for q,v in OSM_SLAGS.items() if t.get(q[0])==q[1]),None); c=g.centroid
        if t.get('man_made')=='pier' and not any(q[0]=='badebro' and g.distance(Point(kend(q)))<8 for q in ting):
            p=np.array((g if g.geom_type=='LineString' else LineString(np.array(g.minimum_rotated_rectangle.exterior.coords)[:2])).coords)
            if g.geom_type!='LineString': r=np.array(g.minimum_rotated_rectangle.exterior.coords); a,b,c_=r[0],r[1],r[2]; (a,b,c_)=(a,b,c_) if np.hypot(*(b-a))>np.hypot(*(c_-b)) else (b,c_,r[3]); w=np.hypot(*(c_-b)); n_=(c_-b)/2; ting.append(['badebro',*(a+n_),*(b+n_),float(w),0,'osm'])
            else: ting+=[['badebro',*a,*b,1.4,0,'osm'] for a,b in zip(p,p[1:])]
        if k and not any(q[0] in((k,'baenk','bordbaenk') if k in('baenk','bordbaenk') else (k,)) and np.hypot(kend(q)[0]-c.x,kend(q)[1]-c.y)<7 for q in ting if q[7]!='osm'):
            v=nearest_points(sti[ST_.nearest(c)],c)[0] if sti else c; d=np.array([v.x-c.x,v.y-c.y]); l=np.hypot(*d); d=d/l if .05<l<25 else np.array([0,-1.]); u=np.array([-d[1],d[0]]); L,W=dict(baenk=(1.8,.6),bordbaenk=(1.8,1.6),cykelstativ=(6,1.8),gynge=(3.2,2),rutsjebane=(3,.6),klatrestativ=(3,2.5),sandkasse=(3,3),vippe=(2.6,.4),karrusel=(1.8,1.8),legehus=(1.6,1.6)).get(k,(.4,.4)); m=np.array([c.x,c.y]); ting.append([k,*(m-u*L/2),*(m+u*L/2),W,0,'osm'])
    ud=[]; brugt=[]; glas=[]; HJ=json.load(open(f'{HER}/huse/{OMR}.json',encoding='utf8'))['huse']; DP,DN=[],[]   # små bygninger, der kan være drivhuse
    for nr,h in HJ.items():
        for j,d in enumerate(h['dele']):
            q=Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0) if len(d.get('p',[]))>5 else Polygon()
            if 3<q.area<30: DP.append(q); DN.append([nr,j])
    DT=STRtree(DP); ting.sort(key=lambda q:q[0]!='drivhus')
    for t in ting:
        s=t[0]; a,b=np.array(t[1:3],float),np.array(t[3:5],float); L=float(np.hypot(*(b-a))); W=t[5]
        if s not in MAAL: tal['ukendt slags']+=1; continue
        m=MAAL[s]
        if W>L*1.02 and s not in RUND|PUNKT|{'maal','gynge','rutsjebane'}: u=(b-a)/max(L,.01); c=(a+b)/2; n=np.array([-u[1],u[0]]); a,b,L,W=c-n*W/2,c+n*W/2,W,L
        if L>m[1]*1.25 or L<m[0]*.6: tal[f'forkert størrelse: {s}']+=1; continue
        c=(a+b)/2; u=(b-a)/L if L>.05 else np.array([1.,0]); L=float(np.clip(L,*m[:2])); W=float(np.clip(W,*m[2:]))
        if s in RUND and s!='trampolin' or s=='trampolin' and abs(W-L)<.25*L: L=W=(L+W)/2
        gv=Point(c); ve=[huse[i].exterior for i in HT.query(gv.buffer(4))]; væg=min(ve,key=gv.distance,default=None)   # står den næsten lige med en væg, så gør den det helt
        if væg is not None and s not in RUND|PUNKT:
            k=np.array(væg.coords); e=min(zip(k,k[1:]),key=lambda q:LineString(q).distance(gv)); e=e[1]-e[0]; e=e/max(1e-6,np.hypot(*e))
            for r in(e,-e,np.array([-e[1],e[0]]),np.array([e[1],-e[0]])):
                if r@u>.97: u=r
        fod=lambda c:Polygon(hjoerner([s,*(c-u*L/2),*(c+u*L/2),W])); spaer=[(HT,huse,.0),(VT,vej,.25),(ST_,sti,.15)]+([(FT,fort,.1)] if s not in VED_VEJ else [])+([(KT,hk,.0)] if s!='badebro' else []); max_=3.5 if t[7]=='osm' else 1.6
        if s=='drivhus' and (gl:=max(((q.intersection(fod(c)).area/min(q.area,L*W),k) for k in DT.query(fod(c)) for q in [DP[k]]),default=(0,0)))[0]>.5:   # statens kort har det som en bygning. Så tegnes det med samme omrids, men i glas, og byg.py springer bygningen over
            if DN[gl[1]] in glas: tal['samme ting to gange']+=1; continue
            r=np.array(DP[gl[1]].minimum_rotated_rectangle.exterior.coords); a,b,q=r[:3]; (a,b,q)=(a,b,q) if np.hypot(*(b-a))>=np.hypot(*(q-b)) else (b,q,r[3]); n=(q-b)/2; L,W=float(np.hypot(*(b-a))),float(2*np.hypot(*n)); c=(a+b)/2+n; u=(b-a)/L; glas.append(DN[gl[1]]); g=fod(c); brugt.append((s,c,L,g)); ud.append([s,c,u,L,W,0,[s,*(c-u*L/2),*(c+u*L/2),W]]); tal['brugt']+=1; tal['drivhus i statens kort, nu i glas']+=1; continue
        if s in('legehus','pavillon') and sum(huse[i].intersection(fod(c)).area for i in HT.query(fod(c)))>.5*L*W: tal[f'{s}, der allerede er tegnet som hus']+=1; continue
        if s=='maal' and any(q[0]==1 and max(q[5:7])>40 and np.hypot(c[0]-q[2],c[1]-q[3])<max(q[5:7])/2+4 and abs(abs((c-np.array(q[2:4]))@np.array([math.cos(q[4]),math.sin(q[4])]))-q[5]/2)<6 and L>3 for q in baner): tal['mål, banen allerede har']+=1; continue
        c0=c.copy(); ok=False
        def ramt(c):   # hvor langt inde i noget andet tingen står, og vejen ud
            g=fod(c) if s!='parasol' else Point(c).buffer(.3); v=None
            for T_,l,mg in spaer:
                for i in T_.query(g.buffer(mg)):
                    o=g.buffer(mg).intersection(l[i]) if mg else g.intersection(l[i])
                    if o.area>.02*max(.3,g.area) and (v is None or o.area>v[0]): v=(o.area,l[i],g,o)
            return v
        for _ in range(14):
            r=ramt(c)
            if r is None: ok=True; break
            k=np.array(r[3].centroid.coords[0]); d=c-k; l=np.hypot(*d)
            if l<.05: q=nearest_points(r[1].boundary,Point(c))[0]; d=np.array([q.x,q.y])-c; l=max(.01,np.hypot(*d))
            c=c+d/l*.2
            if np.hypot(*(c-c0))>max_: break
        if not ok and s!='badebro': tal[f'kunne ikke stå der: {s}, '+next(n for n,l in(('hus',huse),('hæk',hk),('vej',vej),('sti',sti),('fortov',fort)) if r[1] in l)]+=1; continue
        if np.hypot(*(c-c0))>.05: tal['flyttet lidt']+=1
        g=fod(c)
        if any(q[0]==s and (np.hypot(*(q[1]-c))<max(.7,.45*min(L,q[2])) or q[3].intersection(g).area>.35*min(g.area,q[3].area) and s not in PUNKT) or s not in('parasol','badebro','havebord','sofa','liggestol','flagstang') and q[0] not in('parasol','badebro','flagstang') and q[3].intersection(g).area>.3*min(g.area,q[3].area) for q in brugt): tal['samme ting to gange']+=1; continue
        # forsiden: bænken mod stien eller væk fra væg og hæk, sofaen væk fra væggen, målet mod banen
        f=np.array([u[1],-u[0]])
        if s in('baenk','sofa','maal','basket','tavle','legehus'):
            ba=min((q for q in baner if np.hypot(c[0]-q[2],c[1]-q[3])<max(q[5:7])*.7+6),key=lambda q:np.hypot(c[0]-q[2],c[1]-q[3]),default=None); maal2=[q for q in ting if q[0]=='maal' and 5<np.hypot(kend(q)[0]-c[0],kend(q)[1]-c[1])<70] if s=='maal' else []; st=sti[ST_.nearest(Point(c))] if sti else None
            if s in('maal','basket') and ba: r=np.array(ba[2:4])-c
            elif maal2: r=np.array(min((kend(q) for q in maal2),key=lambda q:np.hypot(q[0]-c[0],q[1]-c[1])))-c
            elif s in('baenk','tavle') and st is not None and st.distance(Point(c))<6: q=nearest_points(st,Point(c))[0]; r=np.array([q.x,q.y])-c
            else:   # den vej, hvor der er længst til noget
                fri=lambda v:min((LineString([c+v*.3,c+v*15]).intersection(x).distance(Point(c)) for T_,l in((HT,huse),(KT,hk)) for x in [l[i] for i in T_.query(LineString([c+v*.3,c+v*15]))] if x.intersects(LineString([c+v*.3,c+v*15]))),default=15); r=f*(fri(f)-fri(-f))
            if s=='basket': u=np.array([-r[1],r[0]])/max(.01,np.hypot(*r)); f=np.array([u[1],-u[0]])
            if r@f<0: u=-u
        brugt.append((s,c,L,g)); ud.append([s,c,u,L,W,int(t[6]),[s,*(c-u*L/2),*(c+u*L/2),W]]); tal['brugt']+=1
    liste(); noegle()
    with ThreadPoolExecutor(6) as ex: F=list(ex.map(lambda q:farve(q[6]),ud))
    S=sorted({q[0] for q in ud}); vaek=sorted({int(i) for q in ud if q[0]!='flagstang' for i in TT.query(Polygon(hjoerner(q[6])).buffer(.1),predicate='intersects')}); T_=[[S.index(s),round(float(c[0]),2),round(float(c[1]),2),round(math.degrees(math.atan2(u[1],u[0])))%360,round(L,2),round(W,2),f,*([n] if n else [])] for (s,c,u,L,W,n,_),f in zip(ud,F)]; T_.sort(key=lambda q:(q[2]//125,q[1]//125,q[0]))
    json.dump(dict(kilde='Læst på Skråfoto 2025 (CC BY 4.0). Bænke, borde og broer også fra OpenStreetMap (ODbL).',slags=S,ting=T_),open(f'{HER}/../side/{BY}-smaating.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    json.dump(glas,open(f'{HER}/smaating/{OMR}_drivhuse.json','w'),separators=(',',':'))
    for k,v in tal.most_common(): print(f'{v:5d}',k)
    print('ting på siden',dict(collections.Counter(q[0] for q in ud).most_common())); print('planter, der står oven i en ting:',len(vaek)); return vaek,TR
# ---------- stikprøve ----------
def skraat(x,y,b,vej_,px=160):   # et udsnit på b meter af det skråfoto fra den side, hvor stedet ligger bedst
    E,Nn=til(np.array([x]),np.array([y])); Z=jord(np.array([x]),np.array([y])); bed=None
    for f in liste():
        if f['properties']['direction']!=vej_: continue
        q=ser(f,E[0],Nn[0],Z[0],150)
        if q is not None and (bed is None or np.hypot(*q)<bed[0]): bed=(np.hypot(*q),f)
    if bed is None: return Image.new('RGB',(px,px))
    F=foto(bed[1]); u,v=F.ret(E,Nn,Z); E2,N2=til(np.array([x-b/2,x+b/2,x,x]),np.array([y,y,y-b/2,y+b/2])); a,c=F.ret(E2,N2,np.repeat(Z,4)); h=max(np.ptp(a),np.ptp(c))/2; return Image.fromarray(F.klip(u[0]-h,v[0]-h,u[0]+h,v[0]+h)).resize((px,px),Image.BICUBIC)
def hjoerner(t):   # tingens fire hjørner
    a,b=np.array(t[1:3],float),np.array(t[3:5],float); d=b-a; l=np.hypot(*d); u=d/l if l>.05 else np.array([1.,0]); n=np.array([-u[1],u[0]])*max(t[5],.1)/2; return [a+n,b+n,b-n,a-n]
def proevebillede(t,nr,sider=('south','east')):
    c=np.array([(t[1]+t[3])/2,(t[2]+t[4])/2]); b=max(9,1.8*np.hypot(t[3]-t[1],t[4]-t[2])); P=230; A=Image.fromarray(ovenfra(*(c-b/2),b,b,b/P)[:P,:P]); M=A.copy(); d=ImageDraw.Draw(M); pk=[((q[0]-c[0]+b/2)/b*P,(c[1]+b/2-q[1])/b*P) for q in hjoerner(t)]; d.line([*pk,pk[0]],fill=(255,0,60),width=1)
    im=Image.new('RGB',(P*(2+len(sider))+6,P+18)); im.paste(A,(0,18)); im.paste(M,(P+2,18))
    for i,s in enumerate(sider): im.paste(skraat(*c,b,s,P),((P+2)*(i+2),18))
    ImageDraw.Draw(im).text((4,0),f'{nr}: {t[0]}'+(f' ({int(t[6])})' if t[6] else '')+f'  {np.hypot(t[3]-t[1],t[4]-t[2]):.1f} x {t[5]:.1f} m',fill=(255,255,0),font=skrift); return im
def proeveark(L,navn,pr=12):   # to i bredden
    for k in range(0,len(L),pr):
        with ThreadPoolExecutor(5) as ex: B=list(ex.map(lambda q:proevebillede(q[1],q[0]),list(enumerate(L))[k:k+pr]))
        w,h=B[0].size; S=Image.new('RGB',(2*w+8,(h+6)*((len(B)+1)//2)),(40,40,40)); [S.paste(b,((i%2)*(w+8),(i//2)*(h+6))) for i,b in enumerate(B)]; S.save(f'{UD}{navn}_{k//pr}.jpg',quality=88)
def stikproeve():
    q=json.load(open(f'{HER}/../side/{BY}-smaating.json',encoding='utf8')); L=[]   # det, siden viser
    for s,x,y,g,l,b,_,*n in q['ting']: c,v=math.cos(math.radians(g))*l/2,math.sin(math.radians(g))*l/2; L.append([q['slags'][s],x-c,y-v,x+c,y+v,b,n[0] if n else 0])
    random.Random(7).shuffle(L); L=L[:int(ARG[1]) if len(ARG)>1 else 60]; json.dump(L,open(UD+f'{OMR}_stikproeve.json','w'),ensure_ascii=False); liste(); noegle(); proeveark(L,f'{OMR}_stikproeve')
if __name__=='__main__':
    {'ark':ark,'placer':placer,'stikproeve':stikproeve}[ARG[0]]()
