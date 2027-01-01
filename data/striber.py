# Genkender vejens striber, så de kan tegnes efter reglerne i stedet for som pletter fra fotoet.
# Kør: python striber.py <by> <område> --noegle <fil> [--kun-regler] [--gem] [vej-id ...]     Med vej-id prøves kun de veje, og intet gemmes. Med --gem måles de veje om og lægges ind mellem de gemte målinger. --kun-regler måler ikke om: de gemte målinger sies igen efter reglerne
# 1) Linjer på langs (midterlinje, vognbanelinje, kantlinje): hver vej rulles ud langs sin midterlinje på de lodrette fotos (8 cm), så en linje på langs bliver en vandret stribe.
#    Dér måles, hvor linjen ligger, om den er smal eller bred, og om den er ubrudt eller punkteret med hvilken takt.
# 2) Mærker på tværs (fodgængerfelt, tern ved bump, hajtænder): de hvide pletter, maerker.py har målt, samles i grupper efter reglerne for hvert mærke.
# Resultatet er en liste af ting med slags og mål i data/veje/<område>_striber.json. vejflader.py tegner dem efter reglerne.
# Filen skrives forfra ved hver kørsel. Rettelser i hånden skrives derfor i data/veje/<område>_ret.json. Se data/VEJE.md.
import sys,glob,collections
from foto import *
import maerker as mk, vejflader
from scipy import ndimage as nd
from shapely.geometry import Polygon,LineString,Point,MultiPoint,box
from shapely.ops import unary_union
from shapely import contains_xy,STRtree,prepare,distance,points
DS,DT=.1,.05   # skridt hen ad vejen og på tværs, i meter
# Takter fra reglerne (bekendtgørelse om anvendelse af vejafmærkning, bilag 5): stribe og mellemrum i meter
TAKT={.1:[(2.5,5),(5,10),(5,2.5),(10,5),(2.5,1.25),(1.25,2.5),(.5,1),(1,.5),(1,1),(2,2)],.3:[(.5,.5),(1,1),(2,2),(4,4),(6,6)]}   # smalle og brede linjer
def rul(linje,halv):   # fotoet rullet ud: række = meter på tværs (venstre er plus), kolonne = meter hen ad vejen. Vejen tages i stykker på 80 m, så der kun hentes foto langs vejen
    s0,q0,n0,L=vejflader.langs(linje,DS); s=np.arange(0,L+DS/2,DS); q=np.c_[np.interp(s,s0,q0[:,0]),np.interp(s,s0,q0[:,1])]; n=np.c_[np.interp(s,s0,n0[:,0]),np.interp(s,s0,n0[:,1])]; n/=np.maximum(np.hypot(*n.T),1e-6)[:,None]   # ens skridt hen ad vejen, så længder kan tælles i skridt
    t=np.arange(-halv,halv+DT/2,DT); X=q[:,0][None]+t[:,None]*n[:,0][None]; Y=q[:,1][None]+t[:,None]*n[:,1][None]; m=np.zeros(X.shape,np.float32); far=np.zeros(X.shape,np.float32)
    for k in range(0,len(s),800):
        x_,y_=X[:,k:k+800],Y[:,k:k+800]; x0,y0=np.floor(x_.min())-1,np.floor(y_.min())-1; x,y,O=mk.paa_jorden(x0,y0,np.ceil(x_.max())+1-x0,np.ceil(y_.max())+1-y0); g=np.median(O,0); c=[(y_-y[0])/mk.ST,(x_-x[0])/mk.ST]
        m[:,k:k+800]=map_coordinates(g.mean(-1),c,order=1); far[:,k:k+800]=np.maximum(map_coordinates(g.max(-1)-g.min(-1),c,order=1),38*(map_coordinates(g[...,1]-(g[...,0]+g[...,2])/2,c,order=1)>8))   # blade er grønne: de tæller som farvede
    return s,t,m,far,X,Y,q,n
ALLE=sorted({k for l in TAKT.values() for k in l})
def takt(st,pe,gr=.3):   # den takt fra reglerne, der ligger nærmest det målte, eller None. Takten (stregernes afstand) måles sikrere end stregens længde, så den vejer tungest
    f=lambda k:.5*abs(math.log(k[0]/st))+abs(math.log(sum(k)/pe)); k=min(ALLE,key=f); return k if f(k)<gr else None
def glat(linje,gange=2):   # midterlinjen er tegnet med rette stykker. I et sving (og i en rundkørsel) slår en stribe derfor små buer i det udrullede foto. Hjørnerne skæres af, højst 2 m fra hvert knæk
    p=np.array(linje,float)
    for g in range(gange):
        luk=len(p)>3 and np.hypot(*(p[0]-p[-1]))<.5; q=p[:-1] if luk else p; n=len(q); ud=[]
        for i in range(n):
            if not luk and i in(0,n-1): ud.append(q[i]); continue
            a,b,c=q[i-1],q[i],q[(i+1)%n]; la,lc=np.hypot(*(a-b)),np.hypot(*(c-b)); v=abs((np.arctan2(*(b-a)[::-1])-np.arctan2(*(c-b)[::-1])+np.pi)%(2*np.pi)-np.pi)
            if v<.03 or la<.2 or lc<.2: ud.append(b); continue
            d=2/(g+1); ud+=[b+(a-b)*min(d,.25*la)/la,b+(c-b)*min(d,.25*lc)/lc]
        p=np.array(ud+[ud[0]] if luk else ud)
    return p.tolist()
def loeb(a):   # [start, slut) for hvert stykke, der er sandt
    d=np.diff(np.r_[0,a.astype(np.int8),0]); return np.c_[np.flatnonzero(d==1),np.flatnonzero(d==-1)]
def linjer(v,asf):   # det lyse på langs på én vej, som det er målt: hvor det ligger, hvor bredt det er, og om det er ubrudt eller streger i fast takt. regler() afgør bagefter, hvad der er en stribe
    a=max(vejflader.aendre(v['asfalt'])); L0=LineString(v['linje']).length
    if L0<25 or a<4.5: return []
    s,t,m,far,X,Y,q,n=rul(glat(v['linje']),a/2+.6); inde=contains_xy(asf,X,Y); top=(m-nd.grey_opening(m,size=(15,1))).clip(0,80)*(far<38)*inde   # lysere end asfalten lige ved siden af, uden farve og inde på kørebanen
    top=nd.uniform_filter1d(top,5,axis=1); V=120; trin=60; spor=[]   # vinduer på 12 m
    for k0 in range(0,max(1,len(s)-V//2),trin):
        w=top[:,k0:k0+V]; n_=inde[:,k0:k0+V].sum(1); p=np.where(n_>.5*w.shape[1],w.sum(1)/np.maximum(n_,1),0); p=nd.uniform_filter1d(p,3); gr=max(1.3,4*np.median(p[p>0])) if (p>0).any() else 9
        for i in np.flatnonzero((p>.4*gr)&(p>=nd.maximum_filter1d(p,9))):   # et spor, der er i gang, må fortsætte på et svagere udslag: i en linje med lange mellemrum er der vinduer med kun et par meter streg
            lo,hi=max(0,i-4),min(len(p),i+5); tc=float((p[lo:hi]*t[lo:hi]).sum()/p[lo:hi].sum()); nr=next((z for z in spor if k0-3*trin<=z[-1][0]<k0 and abs(z[-1][1]-tc)<.3),None)
            if nr is not None: nr.append((k0,tc))
            elif p[i]>gr: spor.append([(k0,tc)])
    ud=[]
    for z in spor:
        if len(z)<3: continue
        ks=np.array([k for k,_ in z])+V/2; tc=np.array([c for _,c in z]); tk=np.interp(np.arange(len(s)),ks,nd.median_filter(tc,3,mode='nearest')); i0,i1=max(0,z[0][0]),min(len(s),z[-1][0]+V); ii=np.arange(i0,i1); r=np.round((tk[ii]+a/2+.6)/DT).astype(int)
        bd=np.stack([top[np.clip(r+d,0,len(t)-1),ii] for d in range(-9,10)]); g=nd.median_filter(bd[6:13].max(0),5)
        if (g>0).sum()<40: continue
        niv=np.percentile(g[g>0],92); paa=nd.binary_opening(nd.binary_closing(g>max(6.,.4*niv),np.ones(5)),np.ones(4)); R=loeb(paa)
        if len(R)==0 or niv<11: continue
        pr=bd[:,paa].mean(1); pr=pr-pr.min(); bm=float((pr>.5*pr.max()).sum()*DT); jm=ii[paa][::40]; kant=float(np.median(distance(points(q[jm]+n[jm]*tk[jm][:,None]),asf.boundary)))+.45 if len(jm) else 9
        lg=R[:,1]-R[:,0]; st=[]; k=0; lange=R[lg>=130]; K=R[lg<130]; fri=np.ones(len(K),bool)   # streger er under 13 m (den længste streg i reglerne er 10 m); alt længere er en ubrudt linje
        while k<len(K):   # punkterede stykker: streger i fast takt og med samme længde
            e=k
            while e+1<len(K) and K[e+1,0]-K[e,1]<135 and max(K[e+1,1]-K[e+1,0],K[e,1]-K[e,0])<1.7*min(K[e+1,1]-K[e+1,0],K[e,1]-K[e,0])+10 and not any(x0_>K[e,1] and x1_<K[e+1,0] for x0_,x1_ in lange): e+=1
            rr=K[k:e+1]; k1=k; k=e+1
            if len(rr)<3: continue
            pe=np.diff(rr[:,0])*DS; pm0=np.median(pe); ant=np.round(pe/pm0).clip(1); pm=float(np.median(pe/ant)); ok=(np.abs(pe/ant-pm)<.18*pm)&(ant<=3)
            if ok.sum()<2 or ok.mean()<.6: continue   # ikke en fast takt: ikke en linje
            o=np.flatnonzero(ok); rr=rr[o[0]:o[-1]+2]; fri[k1+o[0]:k1+o[-1]+2]=False   # stumper i enderne, der ikke følger takten, hører ikke med
            st.append((rr[0,0],rr[-1,1],(float(np.median((rr[:,1]-rr[:,0])*DS)),pm),((rr[:,0]-rr[0,0])*DS).round(2).tolist()))
        for x0_,x1_ in sorted([*map(tuple,lange),*(tuple(r) for r,f_ in zip(K,fri) if f_ and r[1]-r[0]>=70)]):   # ubrudte stykker; et lille hul (slid, skygge) lukkes
            if st and st[-1][2]==0 and 0<=x0_-st[-1][1]<25: st[-1]=(st[-1][0],x1_,0,0)
            else: st.append((x0_,x1_,0,0))
        for x0_,x1_,tk_,fa in st:
            if (x1_-x0_)*DS<(6 if tk_ else 7): continue
            jj=ii[x0_:x1_][::20]; jj=np.r_[jj,ii[x1_-1]] if jj[-1]!=ii[x1_-1] else jj; l=LineString(q[jj]+n[jj]*tk[jj][:,None]).simplify(.05)
            ud.append(dict(vej=v['id'],side=round(float(np.median(tk[ii[x0_:x1_]])),2),maalt=round(bm,2),kant=round(kant,2),vejbredde=round(float(a),1),ubrudt=not tk_,**(dict(streg=round(tk_[0],2),takt=round(tk_[1],2),starter=fa) if tk_ else {}),punkter=np.round(np.array(l.coords),2).tolist()))
    return ud
def halv_bredde(P,t):   # en lys top i en profil på tværs: (bredden i halv højde, hvor meget den lyser over asfalten, hvor toppen ligger). Bunden er det mørkeste sted højst 0,7 m ude til hver side, og den lyseste af de to bunde er asfalten: så regnes græs eller skygge ved siden af vejen ikke for asfalt. Bredden måles fra toppens midte ud til den reneste side og ganges med to: så tæller en lys rabat eller en kantsten på den ene side ikke med. None, når toppen er for svag
    i0=len(t)//2; k=i0-11+int(np.argmax(P[i0-11:i0+12])); n=18; bund=max(P[k-n:k].min(),P[k+1:k+n+1].min()); hj=P[k]-bund
    if hj<6: return None
    def kryds(niv,ret):   # hvor profilen falder under niv, gående fra toppen mod venstre (-1) eller højre (1)
        i=k
        while 0<i<len(t)-1 and P[i]>=niv: i+=ret
        return None if P[i]>=niv else float(t[i]+(niv-P[i])/(P[i-ret]-P[i])*(t[i-ret]-t[i]))
    a8,b8,a5,b5=kryds(bund+.8*hj,-1),kryds(bund+.8*hj,1),kryds(bund+.5*hj,-1),kryds(bund+.5*hj,1)
    if a8 is None or b8 is None: return None
    c=(a8+b8)/2; s=[2*abs(x-c) for x in(a5,b5) if x is not None]
    return (min(s),float(hj),c) if s else None
def bredde_foto(l):   # linjen målt direkte på fotoet langs den fundne linje: bredde, lys og hvor meget den ligger til siden for det fundne (plus er til venstre). De tre fotos måles hver for sig (lagt oven på hinanden bliver de uskarpe), i stykker på 6 m, og midterværdien bruges
    g=LineString(l['punkter']); L=g.length; t=np.arange(-1.2,1.2001,.04); ud=[]
    for a in np.arange(0,L,60):
        s=np.arange(a+.15,min(L,a+60)-.1,.1)
        if l.get('starter'): s=s[np.any([(s>=q+.15*l['streg'])&(s<=q+.85*l['streg']) for q in l['starter']],0)]   # kun dér, hvor der er streg
        if len(s)<12: continue
        p=np.array([g.interpolate(x).coords[0] for x in s]); q=np.array([g.interpolate(min(L,x+.4)).coords[0] for x in s])-np.array([g.interpolate(max(0,x-.4)).coords[0] for x in s]); q/=np.maximum(np.hypot(*q.T),1e-6)[:,None]; n=np.c_[-q[:,1],q[:,0]]
        cx=p[:,0][:,None]+n[:,0][:,None]*t[None]; cy=p[:,1][:,None]+n[:,1][:,None]*t[None]; x0,y0=np.floor(cx.min())-1,np.floor(cy.min())-1; x,y,O=mk.paa_jorden(x0,y0,np.ceil(cx.max())+1-x0,np.ceil(cy.max())+1-y0)
        for o in O:
            pr=map_coordinates(o.mean(-1),[(cy-y[0])/mk.ST,(cx-x[0])/mk.ST],order=1)
            for k in range(0,len(s)-11,60):
                e=pr[k:k+60]
                if len(e)>=12 and (b:=halv_bredde(np.median(e,0),t)) is not None: ud.append(b)
    return dict(zip(('bredde_foto','lys_foto','flyt_foto'),np.round(np.median(ud,0),3).tolist())) if len(ud)>=2 else dict(bredde_foto=None)
# ---------- vejreglerne som si: kun det, der kan være en rigtig stribe, kommer med ----------
LANGE=((10,5),(5,2.5))   # varslingslinjens takter (Q 42). Ved siden af den kan der ligge en vognbanelinje (Q 41) med de omvendte mål: 5+10 eller 2,5+5
def makker(l):   # ved siden af en midterlinje med lange streger kan der ligge en linje med korte streger midt for de lange: varslingslinje og vognbanelinje side om side (Q 41/42). Lyset måles i spor på langs, 4 cm fra hinanden, ét foto ad gangen: i sporene hen over den lange linje er der maling i hele stregens længde, i sporene hen over den korte kun på midten. Giver siden (1 er til venstre, 0 er ingen makker), den lange linjes plads (c) og den korte stregs start og længde inde i den lange
    g=LineString(l['punkter']); L=g.length; T=np.arange(-.44,.4401,.04); st,sg=np.array(l['starter']),l['streg']; E=[]; M=[]; U=[]
    for a in np.arange(0,L,60):
        s=np.arange(a+.1,min(L,a+60)-.05,.25)
        if len(s)<16: continue
        p=np.array([g.interpolate(x).coords[0] for x in s]); q=np.array([g.interpolate(min(L,x+.4)).coords[0] for x in s])-np.array([g.interpolate(max(0,x-.4)).coords[0] for x in s]); q/=np.maximum(np.hypot(*q.T),1e-6)[:,None]; n=np.c_[-q[:,1],q[:,0]]
        cx=p[:,0][:,None]+n[:,0][:,None]*T[None]; cy=p[:,1][:,None]+n[:,1][:,None]*T[None]; x0,y0=np.floor(cx.min())-1,np.floor(cy.min())-1; x,y,O=mk.paa_jorden(x0,y0,np.ceil(cx.max())+1-x0,np.ceil(cy.max())+1-y0)
        rel=s[:,None]-st[None]; inde=(rel>=0)&(rel<sg); u=np.where(inde.any(1),rel[np.arange(len(s)),inde.argmax(1)]/sg,-1.)   # hvor langt inde i en streg (0 til 1), eller -1 i et mellemrum
        en=((u>=.04)&(u<=.2))|((u>=.8)&(u<=.96)); mi=(u>=.35)&(u<=.65)
        if en.sum()<4 or mi.sum()<4: continue
        for o in O:
            pr=map_coordinates(o.mean(-1),[(cy-y[0])/mk.ST,(cx-x[0])/mk.ST],order=1); b=np.median(pr[:,[0,1,-2,-1]]); top=np.percentile(pr[u>=0].max(1),75)
            if top-b<12: continue
            m=pr>b+.5*(top-b); E.append(m[en].mean(0)); M.append(m[mi].mean(0)); U.append((u,m))
    if len(E)<2: return None
    E=np.median(E,0)>=.6; M=np.median(M,0)>=.6
    if not E.any() or not M.any(): return None
    c=round(float(T[E].mean()),3); ek=M&~E; ingen=dict(side=0,c=c)
    if ek.sum()<2 or not(T[ek].min()>c or T[ek].max()<c): return ingen   # den ekstra bredde på midten skal ligge samlet på den ene side
    fr=np.zeros(20); nn=np.zeros(20)
    for u,m in U:
        ok=u>=0; k=np.clip((u[ok]*20).astype(int),0,19); np.add.at(fr,k,m[ok][:,ek].mean(1)>=.5); np.add.at(nn,k,1)
    i=np.flatnonzero(fr/np.maximum(nn,1)>=.5)
    return dict(side=1 if T[ek].mean()>c else -1,c=c,start=round(float(i[0]/20*sg),2),laengde=round(float((i[-1]+1-i[0])/20*sg),2)) if len(i) else ingen
BRED_FRA=.28   # målt bredde på fotoet, hvor en bred linje (30 cm) begynder. Smalle linjer (10 cm) måles til højst 0,27 m
def regler(R,veje,M):
    V={v['id']:v for v in veje}; nv=lambda v:v.get('navn') or f"#{v['id']}"; navn=lambda l:nv(V[l['vej']]); lg=lambda l:LineString(l['punkter']).length; alle=[]; nej=collections.Counter()
    for l in R:   # takt og bredde
        l=dict(l); midt=abs(l['side'])<max(.8,.2*l['vejbredde']); tk=None
        if abs(l['side'])>l['vejbredde']/2-.15: nej['uden for vejens egen bredde']+=1; continue
        bf=l.get('bredde_foto')   # bredden målt direkte på fotoet: en smal linje (10 cm) måles til 0,14-0,27 m, en bred (30 cm) til 0,28-0,38 og en dobbeltlinje til 0,34-0,46
        if (l['maalt']>=.55 if bf is None else bf>=.58): nej['for bredt til at være en stribe']+=1; continue   # lyse bånd på over en halv meter er skravering, symboler eller slid. Malingen dér tegnes som målte pletter
        if l['ubrudt'] and bf is None: nej['ubrudt linje, der ikke kan ses på de enkelte fotos']+=1; continue   # maling giver en lys top på tværs af linjen på hvert foto. Kan toppen ikke måles, er det en kant, en rabat eller en skygge. I Stensballe var alle seks af den slags falske
        if l['ubrudt'] and bf is not None and l['lys_foto']<(13 if bf<BRED_FRA else 20): nej['svag lys stribe i asfalten (slid eller en gammel linje, ikke maling)']+=1; continue   # en smal malet linje lyser 15-25 gråtoner over asfalten og en bred 30-45. En ubrudt linje har ingen takt at blive genkendt på, så den skal lyse tydeligt
        if not l['ubrudt']:
            tk=takt(l['streg'],l['takt']); l['faa']=len(l['starter'])<4   # tre streger er for lidt til at sige, at vejen har striber, men nok til et kort stykke midterlinje på en vej, der har
            if tk is None or len(l['starter'])<3 or (l['faa'] and not(midt and takt(l['streg'],l['takt'],.12))): nej['streger uden en takt fra reglerne']+=1; continue
            pe=sum(tk); st=np.array(l['starter']); T=pe
            if len(st)>=4:   # stregernes afstand må afvige fra reglens med -5 til +10 % (bilag 5). Er den målt på mindst fire streger, tegnes den målte afstand med reglens forhold mellem streg og mellemrum: ellers glider stregerne væk fra malingen hen ad en lang vej
                T_=float(np.polyfit(np.round((st-st[0])/l['takt']),st,1)[0])
                if .95<=T_/pe<=1.1: T=T_
            l['sk']=T/pe; l['fase']=round(float(np.angle(np.exp(2j*np.pi*st/T).mean())/(2*np.pi)*T)%T,2)%T
        l['stribe'],l['mellemrum']=tk or (0,0); l['midt']=midt
        # Takten afgør bredden, når den kun findes for smalle eller kun for brede linjer. Ellers afgør målingen på fotoet.
        # Midt på vejen findes ingen bred linje i reglerne. Er linjen dér for bred til at være én smal linje, er det en dobbeltlinje: to smalle linjer med én linjes bredde imellem (Q 42/42 og Q 44/44)
        smal=tk in TAKT[.1] and tk not in TAKT[.3]; l['dobbelt']=False; mk_=l.get('makker')
        if tk in LANGE and midt and mk_ and mk_['side'] and abs(mk_['laengde']-tk[1])<=.3*tk[1]: l['bredde']=.1; l['par']=mk_   # varslingslinje og vognbanelinje side om side (Q 41/42)
        elif smal: l['bredde']=.1; l['dobbelt']=(bf or 0)>=.33
        elif tk in TAKT[.3] and tk not in TAKT[.1]: l['bredde']=.3
        elif bf is None: l['bredde']=.1 if midt or l['kant']<.6 else .3 if l['maalt']>=.22 else .1   # fotoet gav ingen bredde (linjen ligger op ad noget lyst): stedet afgør
        elif midt and l['ubrudt']: l['bredde']=.1; l['dobbelt']=bf>=.33
        else: l['bredde']=.3 if bf>=BRED_FRA else .1
        alle.append(l)
    ved=collections.defaultdict(list)   # den samme linje har samme bredde langs hele vejstykket: ubrudte linjer uden for midten samles pr. vejstykke og afstand til midten, og midterværdien af målingerne (vægtet med længden) afgør
    for l in alle:
        if l['ubrudt'] and not l['midt']: ved[l['vej']].append(l)
    for ls in ved.values():
        ls.sort(key=lambda l:l['side']); gr=[[ls[0]]]
        for l in ls[1:]: gr[-1].append(l) if l['side']-gr[-1][-1]['side']<=.6 else gr.append([l])
        for g in gr:
            m=sorted((l['bredde_foto'],lg(l)) for l in g if l.get('bredde_foto'))
            if m:
                w=np.cumsum([b for _,b in m]); b=m[int(np.searchsorted(w,w[-1]/2))][0]
                for l in g: l['bredde']=.3 if b>=BRED_FRA else .1
    n0=len(alle); alle=[l for l in alle if not(l['bredde']>=.3 and l['kant']<.6)]; nej['bred linje helt ude ved kanten (det er kantstenen)']+=n0-len(alle)   # en bred kantlinje ligger mindst 0,9 m fra kørebanens kant (§ 188). Linjen mod en cykelbane er altid bred (§ 188, stk. 3) og kan ligge tættere på
    LG=collections.Counter(); PU=collections.Counter(); MI=collections.Counter(); stor=set()
    for v in veje:
        if 'asfalt' in v:
            LG[nv(v)]+=LineString(v['linje']).length
            if str(v.get('type')).split('_')[0] in('trunk','primary','secondary','tertiary'): stor.add(nv(v))
    for l in alle:
        if l['stribe'] and not l.get('faa'): PU[navn(l)]+=lg(l); MI[navn(l)]+=lg(l)*(l['midt'] and l['bredde']==.1)
    har={n for n in PU if (PU[n]>=6 if n in stor else PU[n]>=60 and PU[n]>=.05*LG[n])}   # en vej har kun striber på langs, når der er fundet streger i fast takt på den: en ubrudt lys linje alene kan lige så godt være en kantsten eller en samling i asfalten. På de gennemgående veje (primary, secondary og tertiary i OpenStreetMap) er ét stykke nok. På andre veje skal der 60 m til, og mindst 5 % af vejens længde
    print('meter streger i fast takt pr. vej (de 12 største):',{n:round(v) for n,v in PU.most_common(12)},'dobbelt ubrudt midterlinje:',dict(collections.Counter({navn(l):round(lg(l)) for l in alle if l['dobbelt'] and not l['stribe']}).most_common(6)))
    MP=[Point(m['midte']) if m['slags']=='gang' else LineString(m['linje']) for m in M if m['slags'] in('gang','tand','stop')]; MT=STRtree(MP) if MP else None; ud=[]
    tv=[unary_union(vejflader.stribe_maerke(m)).minimum_rotated_rectangle.buffer(.25,join_style='mitre') for m in M if m['slags'] in('gang','tern')]; TV=STRtree(tv) if tv else None   # linjer på langs holder op ved et fodgængerfelt og ved tern
    for l in alle:
        n=navn(l); g=LineString(l['punkter'])
        if n not in har:   # på en vej uden striber findes kun den korte spærrelinje frem mod en vigelinje eller et fodgængerfelt (§ 178 og § 183)
            if not(l['ubrudt'] and l['midt'] and 7<=g.length<=40 and MT is not None and any(len(MT.query(Point(c).buffer(14),predicate='intersects')) for c in(g.coords[0],g.coords[-1]))): nej['vej uden striber']+=1; continue
        elif l['bredde']==.1 and not l['midt'] and l['kant']<.9 and not(MI[n]>=40 and l['vejbredde']>=5.8): nej['smal kantlinje på en vej uden midterlinje eller under 5,8 m (§ 185)']+=1; continue
        if l.get('faa') and n not in har: nej['streger uden en takt fra reglerne']+=1; continue
        d={k:l[k] for k in('vej','bredde','stribe','mellemrum','side','punkter')}|({'dobbelt':True} if l['dobbelt'] else {}); i=TV.query(g,predicate='intersects') if TV is not None else []; D=[d]
        if l['stribe']: a,b=l['stribe'],l['mellemrum']; s_=l['sk']; d|=dict(regel=f'{a:g}+{b:g}',stribe=round(a*s_,3),mellemrum=round(b*s_,3),fase=l['fase'])   # regel er takten fra bilag 5. stribe og mellemrum er de mål, der tegnes: reglens, strakt til den målte afstand mellem stregerne
        if l.get('par'):   # to linjer med 10 cm imellem: den lange, hvor den er målt, og den korte ved siden af, midt for den lange (er den målt mere end en meter fra midten, bruges det målte)
            pr=l['par']; p=np.array(l['punkter']); m_,sk=vejflader.gering(p); flyt=lambda e:np.round(p+m_*(e*sk)[:,None],2).tolist(); st=(a-b)/2; st=(st if abs(pr['start']-st)<=1 else pr['start'])*s_
            D=[d|dict(punkter=flyt(pr['c']),side=round(l['side']+pr['c'],2)),d|dict(punkter=flyt(pr['c']+.2*pr['side']),side=round(l['side']+pr['c']+.2*pr['side'],2),regel=f'{b:g}+{a:g}',stribe=round(b*s_,3),mellemrum=round(a*s_,3),fase=round((l['fase']+st)%((a+b)*s_),2))]
        for d in D: ud+=vejflader.klip_linje(d,unary_union([tv[k] for k in i])) if len(i) else [d]
    print('veje med striber:',sorted(har)); print('ikke taget med:',dict(nej)); return ud
# ---------- mærker på tværs, fra de målte pletter ----------
def pletter():
    ud=[]
    for f in sorted(glob.glob(f'{HER}/felter/{OMR}/*.json')):
        for m in json.load(open(f)).get('maerker',[]):
            g=Polygon(np.array(m).reshape(-1,2)).buffer(0)
            if g.is_empty or g.area<.02: continue
            r=np.array(g.minimum_rotated_rectangle.exterior.coords); e1,e2=np.hypot(*(r[1]-r[0])),np.hypot(*(r[2]-r[1])); u=(r[1]-r[0])/e1 if e1>=e2 else (r[2]-r[1])/e2
            ud.append(dict(g=g,c=np.array(g.centroid.coords[0]),L=max(e1,e2),W=min(e1,e2),u=u if u[0]>0 or (u[0]==0 and u[1]>0) else -u,fyld=g.area/max(e1*e2,.01)))
    return ud
def grupper(n,nabo):   # sammenhængende grupper
    set_=set(n); ud=[]
    while set_:
        k=[set_.pop()]; g=[]
        while k:
            i=k.pop(); g.append(i)
            for j in nabo(i):
                if j in set_: set_.remove(j); k.append(j)
        ud.append(g)
    return ud
def gang(B):   # fodgængerfelter: brede striber side om side, parallelle med vejen
    S=[i for i,b in enumerate(B) if .34<=b['W']<=.85 and 1.7<=b['L']<=7 and b['fyld']>.78]; T=STRtree([Point(B[i]['c']) for i in S]); ud=[]; brugt=[]
    S0=set(S); T0=STRtree([Point(b['c']) for b in B])
    def nabo(a):
        i=S[a]; r=[]
        for e in T.query(Point(B[i]['c']).buffer(3.3),predicate='intersects'):
            j=S[e]; d=B[j]['c']-B[i]['c']; u=B[i]['u']; paa,langs=abs(d[0]*-u[1]+d[1]*u[0]),abs(d@u)
            if j!=i and abs(u@B[j]['u'])>.96 and .7<paa<3.4 and langs<.75*B[i]['L'] and .6<B[j]['L']/B[i]['L']<1.7: r.append(e)
        return r
    for g in grupper(range(len(S)),nabo):
        if len(g)<3: continue
        b=[B[S[a]] for a in g]; u=np.mean([x['u'] for x in b],0); u/=np.hypot(*u); p=np.array([-u[1],u[0]]); c0=np.mean([x['c'] for x in b],0); x=np.array([(x_['c']-c0)@p for x_ in b]); y=np.array([(x_['c']-c0)@u for x_ in b]); o=np.argsort(x); x,y=x[o],y[o]; d=np.diff(x); d1=d[(d>.8)&(d<1.25)]
        if len(d1)<2: continue
        af=float(np.clip(np.median(d1),.95,1.05)); nr=np.round(np.cumsum(np.r_[0,d])/af).astype(int); x0=float(np.mean(x-nr*af)); sk=np.polyfit(x,y,1) if len(x)>3 else (0,float(np.mean(y))); lg=float(np.clip(round(np.median([x_['L'] for x_ in b])*4)/4,2.5,6))
        har=set(nr.tolist()); kort=[i for i in T0.query(Point(c0).buffer(af*(len(har)+4)),predicate='intersects') if i not in S0 and .3<=B[i]['W']<=.9 and B[i]['L']>=.8 and abs(B[i]['u']@u)>.94]
        for i in kort:   # en kort stump på en plads i rækken
            k=(B[i]['c']-c0)@p; kk=int(round((k-x0)/af))
            if abs(k-x0-kk*af)<.28 and abs((B[i]['c']-c0)@u-(sk[0]*(x0+kk*af)+sk[1]))<.75*lg and -3<=kk<=nr[-1]+3: har.add(kk); brugt.append(i)
        k0,k9=min(har),max(har); huller=[k for k in range(k0,k9+1) if k not in har]
        # et hul på tre striber eller mere er en helle: dér tegnes ingen striber
        ud_=[]; 
        for k in range(k0,k9+1):
            if k in huller and sum(1 for h in huller if abs(h-k)<=2)>=3: continue
            ud_.append(k)
        ud.append(dict(slags='gang',midte=np.round(c0+p*x0,2).tolist(),retning=round(math.degrees(math.atan2(u[1],u[0])),1),striber=ud_,afstand=round(af,2),laengde=lg,skaev=round(float(sk[0]),3),forskudt=round(float(sk[0]*x0+sk[1]),2))); brugt+=[S[a] for a in g]
    return ud,brugt
def gang_maal(G,Tn):   # stribernes ender måles på fotoet: lyset på stribernes pladser minus lyset på pladserne imellem dem. Pletterne alene giver for korte striber, når malingen er slidt i hjulsporene
    tf=[unary_union(vejflader.stribe_maerke(m)).minimum_rotated_rectangle.buffer(.05) for m in Tn]; TT=STRtree(tf) if tf else None
    for d in G:
        try:
            u=vejflader.enhed(d['retning']); p=np.array([-u[1],u[0]]); c=np.array(d['midte'],float); af=d['afstand']; ks=d['striber']; t=np.arange(-6,6.01,.1); hj=np.array([c+p*k*af+u*s for k in(ks[0]-1,ks[-1]+1) for s in(-7,7)])
            x0,y0=np.floor(hj.min(0))-1; x1,y1=np.ceil(hj.max(0))+1; x,y,O=mk.paa_jorden(x0,y0,x1-x0,y1-y0); g=np.median(O,0).mean(-1)
            def lys(k):
                q=[c[None]+p[None]*(k*af+dv)+u[None]*(t[:,None]+d.get('forskudt',0)+d.get('skaev',0)*k*af) for dv in(-.12,0,.12)]; return np.mean([map_coordinates(g,[(e[:,1]-y[0])/mk.ST,(e[:,0]-x[0])/mk.ST],order=1) for e in q],0)
            f=nd.uniform_filter1d(np.mean([lys(k) for k in ks],0)-np.mean([lys(k+.5) for k in(ks[0]-1,*ks)],0),3)
            if TT is not None:   # tern lige ved siden af hører ikke med
                ak=np.array([c+p*(ks[0]+ks[-1])/2*af+u*(s+d.get('forskudt',0)) for s in t]); f[[len(TT.query(Point(e),predicate='intersects'))>0 for e in ak]]=0
            kerne=np.median(f[np.abs(t)<.3*d['laengde']])
            if kerne<6: continue   # for svagt til at måle
            ja=nd.binary_closing(f>.55*kerne,np.ones(3)); lo_hi=[r for r in loeb(ja) if t[r[0]]<=.5 and t[r[1]-1]>=-.5]
            if not lo_hi: continue
            a,b=t[lo_hi[0][0]]-.05,t[lo_hi[0][1]-1]+.05; lg=float(np.clip(round((b-a)*4)/4,2.5,6))
            if lg>=d['laengde']-.26: d['forskudt']=round(float(d.get('forskudt',0)+(a+b)/2),2); d['laengde']=lg
        except Exception as e: print('fodgængerfelt ved',d['midte'],'ikke målt på fotoet:',e)
    return G
def tern(B,chik,brugt,veje=()):   # tern ved bump: pletter tæt på statens linje for bumpets fod. Klynger af små pletter uden et bump tælles ikke: i Stensballe var ingen af 77 rigtige tern (det var pile, skravering, hajtænder, hække og biler). De tegnes, som de er målt
    fri=[i for i in range(len(B)) if i not in brugt and B[i]['W']>.25 and ((B[i]['fyld']<.75 and .7<B[i]['W']<2.3 and B[i]['L']<12) or (B[i]['L']<.8 and B[i]['fyld']>.7))]; T=STRtree([Point(B[i]['c']) for i in fri]); ud=[]; nu=set(); VL=[LineString(v['linje']) for v in veje]; VT=STRtree(VL) if VL else None
    for l in (LineString(e) for c in (np.array(l.simplify(.3).coords) for l in chik) for e in zip(c[:-1],c[1:])):   # hvert lige stykke af linjen for sig (et bump kan være tegnet som en ring)
        if l.length<2.5: continue
        if VT is not None:   # tern males på rampen, og den ligger på tværs af vejen. Bumpets sider langs vejen har ingen tern: dér fanger linjen kun hjørnerne af rækkerne på tværs
            mp=l.interpolate(.5,normalized=True); w=VL[VT.nearest(mp)]; s=w.project(mp); q=np.array(w.interpolate(min(w.length,s+2)).coords[0])-np.array(w.interpolate(max(0,s-2)).coords[0]); e=np.array(l.coords[-1])-np.array(l.coords[0])
            if w.distance(mp)<15 and abs(q@e)>.87*np.hypot(*q)*np.hypot(*e): continue   # under 30 grader fra vejens retning
        k=[fri[e] for e in T.query(l.buffer(1.9),predicate='intersects') if fri[e] not in nu]; ar=sum(B[i]['g'].area for i in k)
        if ar<.7 or len(k)<2: continue
        a,b=np.array(l.coords[0]),np.array(l.coords[-1]); u=(b-a)/np.hypot(*(b-a)); p=np.array([-u[1],u[0]]); pk=np.concatenate([np.array(B[i]['g'].exterior.coords) for i in k]); d=(pk-a)@p; la=(pk-a)@u; sd=1 if np.median(d)>0 else -1; d=d*sd; d0,d1=np.percentile(d,4),np.percentile(d,96)
        if d1-d0<.55 or d1-d0>2.2: continue
        rk=3 if d1-d0>1.3 else 2; tn=.5 if (d1-d0)/rk>.42 else round((d1-d0)/rk*20)/20; ud.append(dict(slags='tern',linje=np.round([a+u*max(0,la.min())+p*sd*d0,a+u*min(l.length,la.max())+p*sd*d0],2).tolist(),side=sd,raekker=rk,tern=tn)); nu.update(k)
    return ud,list(nu)
def taender(B,brugt,veje):   # hajtænder: små pletter på række med fast afstand. Spidsens retning er her kun et skøn ud fra vejen; taender_maal() måler den på fotoet
    fri=[i for i in range(len(B)) if i not in brugt and .22<B[i]['W'] and B[i]['L']<.85 and .06<B[i]['g'].area<.45]; T=STRtree([Point(B[i]['c']) for i in fri]); ud=[]; nu=[]
    VL=[LineString(v['linje']) for v in veje]; VT=STRtree(VL)
    for g in grupper(range(len(fri)),lambda a:[e for e in T.query(Point(B[fri[a]]['c']).buffer(1.25),predicate='intersects') if e!=a]):
        if len(g)<4: continue
        c=np.array([B[fri[a]]['c'] for a in g]); m=c.mean(0); w,vv=np.linalg.eigh(np.cov((c-m).T)); u=vv[:,1]; x=(c-m)@u; y=(c-m)@vv[:,0]; o=np.argsort(x); d=np.diff(x[o])
        if np.sqrt(w[0])>.16 or np.median(d)<.6 or np.median(d)>1.15 or (np.abs(d-np.median(d))>.3).mean()>.34: continue
        af=float(np.clip(np.median(d),.8,1.)); p=np.array([-u[1],u[0]]); sp=p; bedst=9
        if np.median([np.ptp(np.array(B[fri[a]]['g'].exterior.coords)@p)/max(np.ptp(np.array(B[fri[a]]['g'].exterior.coords)@u),.01) for a in g])<.9: continue   # længere hen ad rækken end på tværs: det er streger i en bred punkteret linje (0,5 + 0,5 m), ikke trekanter. Målt: streger 0,72-0,85, trekanter 1,0-1,33
        for e in VT.query(Point(m).buffer(7),predicate='intersects'):   # vejen, tænderne ligger på tværs af. Krydset er ved den nærmeste ende, og spidsen vender væk fra det, mod den, der skal holde tilbage
            l=VL[e]; x_=l.project(Point(m)); a_,b_=np.array(l.interpolate(max(0,x_-1)).coords[0]),np.array(l.interpolate(min(l.length,x_+1)).coords[0]); r=(b_-a_)/max(np.hypot(*(b_-a_)),1e-6); dd=l.distance(Point(m))
            if abs(r@p)>.75 and dd<bedst: bedst=dd; sp=(r if x_<l.length-x_ else -r); sp=p if sp@p>0 else -p
        ud.append(dict(slags='tand',linje=np.round([m+u*(x.min()-.25),m+u*(x.max()+.25)],2).tolist(),spids=np.round(sp,3).tolist(),afstand=round(af,2),pletter=[fri[a] for a in g])); nu+=[fri[a] for a in g]
    return ud,nu
def taender_maal(Ta,B):   # hver plet målt på fotoet. Lyset lægges sammen på langs af rækken, så der er én kurve på tværs pr. plet. En trekant giver en skæv kurve: stejl ved grundlinjen og med en lang hale mod spidsen. En firkant (en streg, et tern) giver en lige kurve
    s=np.arange(-.44,.441,.04); t=np.arange(-.6,.601,.04); S_,T_=np.meshgrid(s,t); ud=[]; nej=collections.Counter()   # målt i Stensballe: 42 rækker trekanter 0,34-0,47, streger og tern 0,00-0,09. Skønnet ud fra vejen vendte spidsen forkert i 6 af de 42
    for m in Ta:
        try:
            l=np.array(m['linje']); u=l[1]-l[0]; lg=np.hypot(*u); u=u/lg; p=np.array([-u[1],u[0]]); c=l.mean(0); H=lg/2+2; x,y,O=mk.paa_jorden(np.floor(c[0]-H),np.floor(c[1]-H),2*H+1,2*H+1); sk=[]
            for gr in O.mean(-1):   # hvert foto for sig: lagt oven på hinanden bliver trekanterne udtværet
                for i in m['pletter']:
                    a=B[i]['c']; q=map_coordinates(gr,[(a[1]+S_*u[1]+T_*p[1]-y[0])/mk.ST,(a[0]+S_*u[0]+T_*p[0]-x[0])/mk.ST],order=1); bund,top=np.percentile(q,30),np.percentile(q,99)
                    if top-bund<12: continue
                    w=np.clip(q-bund-.3*(top-bund),0,None).sum(1); mu=(w*t).sum()/w.sum(); var=(w*(t-mu)**2).sum()/w.sum(); sk.append((w*(t-mu)**3).sum()/w.sum()/max(var,1e-6)**1.5)
            if len(sk)>=6:
                k1,k2,k3=np.percentile(sk,[25,50,75])
                if abs(k2)<.25 or k1*k3<=0: nej[f'{c[0]:.0f},{c[1]:.0f}']=round(float(k2),2); continue   # ikke trekanter. Pletterne tegnes, som de er målt
                m['spids']=np.round(p*np.sign(k2),3).tolist(); m['trekant']=round(float(abs(k2)),2)
        except Exception as e: print('hajtænder ved',np.round(np.array(m['linje']).mean(0)).tolist(),'ikke målt på fotoet:',e)
        ud.append(m)
    if nej: print('rækker af små pletter, der ikke er trekanter på fotoet (sted: skævhed):',dict(nej))
    return ud
def felter_imellem(B):   # spærreflader er fundet som én stor plet med hele yderkanten. De mørke felter imellem stregerne måles på fotoet, så de kan skæres ud (ellers bliver fladen helt hvid)
    from contourpy import contour_generator
    ud=[]
    for b in B:
        g=b['g']
        if g.area<3 or g.buffer(-.5).is_empty: continue
        try:
            x0,y0,x1,y1=g.bounds; x,y,O=mk.paa_jorden(np.floor(x0)-1,np.floor(y0)-1,np.ceil(x1)-np.floor(x0)+2,np.ceil(y1)-np.floor(y0)+2); l=np.median(O,0).mean(-1); X,Y=np.meshgrid(x,y); m=contains_xy(g,X,Y); lo,hi=np.percentile(l[m],[8,92])
            if hi-lo<22: continue   # ens lys over det hele: ikke striber
            q=np.where(m,l,hi)
            for c in contour_generator(x,y,nd.gaussian_filter(q,.6)).lines((lo+hi)/2):
                h=Polygon(c).buffer(0).simplify(.07) if len(c)>4 else Polygon()
                if h.geom_type=='Polygon' and h.area>.15: ud.append(np.round(np.array(h.exterior.coords)[:-1],2).ravel().tolist())
        except Exception as e: print('stor plet ved',np.round(b['c']).tolist(),'ikke målt:',e)
    return ud
def stier(B,veje,brugt):   # midterstriben på cykelstier med trafik i begge retninger: smal punkteret linje med streg og mellemrum af samme længde (§ 113, stk. 5; Q 47.2: 1 + 1 m). Den findes ud fra de målte pletter: mindst 8 streger på række med 2 m imellem. Huller op til 30 m (skygge, træer, sideveje) fyldes, for linjen fortsætter også over sideveje
    fri=[i for i in range(len(B)) if i not in brugt and .4<B[i]['L']<2.4 and B[i]['W']<.4]; T=STRtree([Point(B[i]['c']) for i in fri]); ud=[]; nu=set()
    for v in sorted((v for v in veje if 'asfalt' not in v and v['type'] in('cycleway','path','footway')),key=lambda v:-LineString(v['linje']).length):
        l=LineString(v['linje']); k=[]
        if l.length<15: continue
        for e in T.query(l.buffer(2.5),predicate='intersects'):
            i=fri[e]; c=B[i]['c']
            if i in nu: continue
            s=l.project(Point(c)); a=np.array(l.interpolate(max(0,s-1)).coords[0]); r=np.array(l.interpolate(min(l.length,s+1)).coords[0])-a; r/=max(np.hypot(*r),1e-6)
            if 1<s<l.length-1 and abs(r@B[i]['u'])>.94: k.append((s,float((c-np.array(l.interpolate(s).coords[0]))@np.array([-r[1],r[0]])),i))
        k.sort(); g=[]   # rækker: den næste streg ligger højst 30 m længere fremme og højst 0,5 m mere til siden
        for e in k:
            m=next((q for q in g if 1.2<e[0]-q[-1][0]<30 and abs(e[1]-np.median([z[1] for z in q[-4:]]))<.5+.02*(e[0]-q[-1][0])),None)
            if m is not None: m.append(e)
            else: g.append([e])
        for q in g:
            d=np.diff([e[0] for e in q])
            if len(q)<8 or ((d>1.6)&(d<2.4)).mean()<.5: continue
            c=np.array([B[e[2]]['c'] for e in q]); gl=c.copy(); gl[1:-1]=(c[:-2]+c[1:-1]+c[2:])/3; u0,u1=gl[1]-gl[0],gl[-1]-gl[-2]; gl=np.r_[[gl[0]-u0/max(np.hypot(*u0),1e-6)*.5],gl,[gl[-1]+u1/max(np.hypot(*u1),1e-6)*.5]]; L=LineString(gl).simplify(.06); s=np.array([L.project(Point(e)) for e in c]); nu.update(e[2] for e in q)
            n=max(1,round(L.length/50)); kn=[0]; T0=float(np.median(np.diff(s)[(np.diff(s)>1.6)&(np.diff(s)<2.4)]))   # stykker på ca. 50 m, så stregerne følger malingen, selv om afstanden glider lidt
            for j in range(1,n):
                z=s[np.abs(s-j*L.length/n).argmin()]-T0/2
                if z-kn[-1]>8: kn.append(z)
            kn.append(L.length)
            for a,b in zip(kn[:-1],kn[1:]):
                z=s[(s>=a)&(s<=b)]; T_=T0
                if len(z)>=4:
                    nr=np.round((z-z[0])/T0); p_=float(np.polyfit(nr,z,1)[0]); T_=p_ if abs(p_-T0)<.08*T0 else T0
                if not len(z): continue
                fa=float(np.angle(np.exp(2j*np.pi*(z-a-T_/4)/T_).mean())/(2*np.pi)*T_)%T_; w=vejflader.substring(L,a,b)
                ud.append(dict(vej=v['id'],bredde=.1,stribe=round(T_/2,3),mellemrum=round(T_/2,3),side=round(float(np.median([e[1] for e in q])),2),punkter=np.round(np.array(w.coords),2).tolist(),regel='1+1',fase=round(fa,2)%round(T_,3)))
    return ud,nu
def main():
    import gzip; ids=[a for a in ARG if a.isdigit()]; gem='--gem' in ARG; V=json.load(open(f'{HER}/veje/{OMR}.json',encoding='utf8'))['veje']; ve=[v for v in V if 'asfalt' in v and (not ids or str(v['id']) in ids)]; J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0)
    asf=unary_union([fl(r) for r in J['vejnet'].get('asfalt',[])]).buffer(-.45); prepare(asf); R=[]; t0=time.time(); fil=f'{HER}/veje/{OMR}_striber.json'; raa=f'{RAA}striber_{OMR}.json'   # de rå målinger gemmes, så reglerne kan rettes uden at måle om
    if NFIL: liste(); noegle()   # uden nøgle kan de gemte målinger stadig sies igen (--kun-regler); så måles fodgængerfelternes længde ikke
    if '--kun-regler' in ARG: R=json.load(open(raa,encoding='utf8'))
    else:
        for k,v in enumerate(ve):
            try: R+=linjer(v,asf)
            except Exception as e: print('vej',v['id'],'sprunget over:',e,flush=True)
            if k%25==24: print(k+1,'af',len(ve),'veje,',len(R),'målte linjer,',round(time.time()-t0),'s',flush=True)
        if ids and gem: R=[l for l in json.load(open(raa,encoding='utf8')) if str(l['vej']) not in ids]+R; ve=[v for v in V if 'asfalt' in v]; ids=[]   # de andre veje bruger de målinger, der er gemt
        if not ids: json.dump(R,open(raa,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    if NFIL and any('bredde_foto' not in l for l in R):   # bredden måles én gang og gemmes sammen med de rå målinger
        for k,l in enumerate(R):
            if 'bredde_foto' not in l:
                try: l.update(bredde_foto(l))
                except Exception as e: l['bredde_foto']=None; print('bredden af en linje på vej',l['vej'],'ikke målt:',e,flush=True)
            if k%50==49: print('bredde målt på',k+1,'af',len(R),'linjer,',round(time.time()-t0),'s',flush=True)
        if not ids: json.dump(R,open(raa,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    kan=lambda l:not l['ubrudt'] and takt(l['streg'],l['takt']) in LANGE and abs(l['side'])<max(.8,.2*l['vejbredde'])
    if NFIL and any('makker' not in l for l in R if kan(l)):   # makker-linjen ved siden af en midterlinje med lange streger måles også kun én gang
        for l in R:
            if kan(l) and 'makker' not in l:
                try: l['makker']=makker(l)
                except Exception as e: l['makker']=None; print('makker-linjen på vej',l['vej'],'ikke målt:',e,flush=True)
        if not ids: json.dump(R,open(raa,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    B=pletter(); G,b1=gang(B)
    ch=[e for g,_ in hg.kortfil(OMR,'chikane') for e in getattr(g,'geoms',[g]) if e.geom_type=='LineString']   # statens linjer for bumpets fod
    Tn,b2=tern(B,ch,set(b1),ve); Ta,b3=taender(B,set(b1)|set(b2),ve)
    if NFIL: gang_maal(G,Tn); Ta=taender_maal(Ta,B)
    else: print('uden nøgle måles fodgængerfelternes længde og hajtændernes form ikke på fotoet: spidsens retning er et skøn')
    b3=[i for m in Ta for i in m.pop('pletter')]
    M=G+Tn+Ta; L=regler(R,V,M); C,b4=stier(B,V,set(b1)|set(b2)|set(b3)); L+=C; print('midterstriber på cykelstier',len(C),'stykker',round(sum(LineString(l['punkter']).length for l in C)),'m på',len({l['vej'] for l in C}),'stier, ud fra',len(b4),'målte streger')
    ud=dict(kilde='Linjer på langs er målt på Skråfotos lodrette billeder (Skråfoto 2025, DMI, Kort og Grunddata, CC BY 4.0) langs vejens midterlinje fra OpenStreetMap (ODbL). Midterstriben på cykelstier og mærker på tværs er samlet af de målte pletter i data/felter. Takter og mål følger bekendtgørelse om anvendelse af vejafmærkning (nr. 426 af 13/04/2023), bilag 5.',linjer=L,maerker=M)
    hul=felter_imellem(B) if NFIL else (json.load(open(fil,encoding='utf8')).get('felter',[]) if os.path.exists(fil) else []); ud['felter']=hul; print('mørke felter imellem stregerne i spærreflader:',len(hul))
    if not ids: json.dump(ud,open(fil,'w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    print('varslingslinje med vognbanelinje ved siden af (Q 41/42):',[(l['vej'],l['makker']) for l in R if l.get('makker') and l['makker']['side']]); print('dobbeltlinjer',sum(1 for l in L if l.get('dobbelt')),'i alt',round(sum(LineString(l['punkter']).length for l in L if l.get('dobbelt'))),'m'); print('målt',len(R),'linjer; efter reglerne',len(L),'linjer,',round(sum(LineString(l['punkter']).length for l in L)/1000,2),'km',collections.Counter((l['bredde'],l.get('regel','ubrudt')) for l in L).most_common(14)); print('fodgængerfelter',len(G),'tern',len(Tn),'hajtænder',len(Ta),'pletter brugt',len(b1)+len(b2)+len(b3),'af',len(B)); return ud
if __name__=='__main__': main()
