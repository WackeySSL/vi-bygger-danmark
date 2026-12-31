# Finder solceller på tagene på fotoet lige ovenfra. Kør: python solceller.py <by> <område> <alle|afgoer|ark|husnumre> --noegle <fil>
# Solceller er mørke firkanter, der følger tagets kanter. Hver tagside deles i mørkt og lyst, og de største rene firkanter i det mørke findes.
# Skygger ligner solceller, så for hver firkant måles det, der kan skelne dem: er der almindeligt tag rundt om firkanten, er der sol på taget
# lige foran den (så er den ikke en skygge), ligger den op ad en kant, og skygger et andet tag for den. Fotoets klokkeslæt fortæller, hvor solen stod.
# Solceller, der er lige så mørke som taget, findes på farven i stedet: de er mere blå end taget. Det er glastage og skygger også, så de blå fund
# tæller kun, når de er set efter på fotoet.
# Det rå resultat (alle firkanter med måltal) ligger i data/raa/<by>/solceller_<område>.json og svaret i data/solceller/<område>.json
# {hus: {del: [[side, fra, til, nede, oppe], ...]}} i procent af tagsiden: fra-til langs tagfoden, nede-oppe fra tagfod mod ryg.
# Fundene skal ses efter: "ark" tegner dem i data/raa/<by>/solceller_<område>_ark<nr>.jpg, og svarene skrives i tre lister ved siden af svaret
# (<område>_nej.json, <område>_ja.json og <område>_blaa.json). Se data/OPSKRIFT.md. "afgoer" regner svaret om efter listerne uden at hente fotos.
import sys,subprocess,glob,threading
from concurrent.futures import ThreadPoolExecutor
from scipy.ndimage import binary_opening,binary_closing,uniform_filter,uniform_filter1d
from ark import *
FIL=f'{HER}/solceller/{OMR}.json'; NEJ=f'{HER}/solceller/{OMR}_nej.json'; JA=f'{HER}/solceller/{OMR}_ja.json'; BLAA=f'{HER}/solceller/{OMR}_blaa.json'; RAAFIL=f'{RAA}solceller_{OMR}.json'; MINDST=25; LOFT=3e9; ST=.1
def ryd():
    F=[]
    for p in glob.glob(RAA+'fotolager/*.npy'):   # en fil kan nå at blive flyttet af en anden tråd, mens der ryddes
        try: F.append((os.path.getmtime(p),os.path.getsize(p),p))
        except OSError: pass
    F.sort(); n=sum(f[1] for f in F)
    for _,st_,p in F:
        if n<LOFT: break
        try: os.remove(p); n-=st_
        except FileNotFoundError: pass
def stoerste(M):   # den største firkant af lutter sande punkter: (antal punkter, række fra, række til, søjle fra, søjle til)
    h,w=M.shape; hi=np.zeros(w+1,int); bedst=(0,0,0,0,0)
    for r in range(h):
        hi[:w]=np.where(M[r],hi[:w]+1,0); st=[]; q=hi.tolist()
        for c in range(w+1):
            s=c
            while st and st[-1][1]>=q[c]:
                s,hh=st.pop()
                if hh*(c-s)>bedst[0]: bedst=(hh*(c-s),r-hh+1,r+1,s,c)
            st.append((s,q[c]))
    return bedst
def firkanter(M,mindst=400,flest=5):   # de største firkanter i masken, mindst 4 kvadratmeter og mindst 0,9 meter på den smalle led
    M=binary_opening(binary_closing(M,np.ones((5,5))),np.ones((9,9))); ud=[]
    for _ in range(12):
        if len(ud)>=flest or M.sum()<mindst: break
        a,r0,r1,c0,c1=stoerste(M)
        if a<mindst: break
        M[r0:r1,c0:c1]=False
        if min(r1-r0,c1-c0)>=9: ud.append((r0,r1,c0,c1))
    return ud
def kam(p):   # smalle streger med fast afstand i en række tal: [styrke, afstand i meter, antal streger, stregernes højde i procent af lysheden, hvor meget der er midt imellem, lyse (1) eller mørke (-1) streger]
    n=len(p); bedst=[0,0,0,0,0,0]; mid=float(max(1,p.mean()))
    if n<34: return bedst
    q=p-uniform_filter1d(p,13,mode='nearest')
    for pol in(1,-1):
        v=q*pol; vm=np.maximum(v,np.maximum(np.roll(v,1),np.roll(v,-1)))   # en streg må ligge et punkt ved siden af
        for T2 in range(18,39):   # afstand 0,9 til 1,9 meter
            T=T2/2; nf=int(math.ceil(T)); K=int((n-4-(3+nf-1))/T)+1
            if K<3: break
            x=np.round(3+np.arange(nf)[:,None]+T*np.arange(K)[None]).astype(int); t=vm[x]; med=np.median(t,1); f=int(med.argmax()); s_=float(med[f])
            if s_<=0: continue
            bg=np.ones(n,bool); bg[:3]=bg[-3:]=False
            for dx in(-2,-1,0,1,2): bg[np.clip(x[f]+dx,0,n-1)]=False
            b=np.sort(np.abs(v[bg])); b=b[:max(4,int(len(b)*.9))]; z=s_/(float(np.sqrt((b*b).mean()))+.003*mid)
            if z>bedst[0]: xm=np.clip(np.round(x[f]+T/2).astype(int),0,n-1); bedst=[round(z,1),round(T*ST,2),K,round(100*s_/mid,1),round(float(np.median(vm[xm]))/s_,2),pol]
    return bedst
def trin(g,S,r0,r1,c0,c1):   # for hver af firkantens fire kanter (venstre, højre, nede, oppe): None, hvis tagsiden slutter dér, ellers [hvor meget lysere taget er lige udenfor, hvor stor en del af kanten det gælder]
    h,w=g.shape; ud=[]
    for ind,ude,akse in(((slice(r0,r1),slice(c0+1,c0+4)),(slice(r0,r1),slice(max(0,c0-5),max(0,c0-2))),1),((slice(r0,r1),slice(c1-4,c1-1)),(slice(r0,r1),slice(min(w,c1+2),min(w,c1+5))),1),
                        ((slice(r1-4,r1-1),slice(c0,c1)),(slice(min(h,r1+2),min(h,r1+5)),slice(c0,c1)),0),((slice(r0+1,r0+4),slice(c0,c1)),(slice(max(0,r0-5),max(0,r0-2)),slice(c0,c1)),0)):
        if g[ude].shape[akse]<3: ud.append(None); continue
        ok=S[ude].mean(akse)>=.67
        if ok.mean()<.5: ud.append(None); continue
        a_,b_=g[ind].mean(akse)[ok],g[ude].mean(akse)[ok]; ud.append([round(float(1-np.median(a_)/max(1,np.median(b_))),2),round(float(((b_-a_)>.06*b_).mean()),2)])
    return ud
def nadir(d):   # det lodrette foto, tagfoto() bruger til denne del
    c=hg.til((np.array(d['p']).reshape(-1,2)/10).mean(0)[None])[0]; return min((np.hypot(c[0]-q[0],c[1]-q[1]),f['id'],f) for f in FF if f['properties']['direction']=='nadir' for q in[f['properties']['pers:perspective_center']])[2]
def i_skygge(x,y,z,s):   # skygger et tag for punktet? Der gås fra punktet mod solen, og tagenes højde sammenlignes med strålens
    hy=math.hypot(s[0],s[1])
    if hy<1e-6 or s[2]<=0: return True
    ux,uy,uz=s[0]/hy,s[1]/hy,s[2]/hy; l=LineString([(x+ux*.5,y+uy*.5),(x+ux*30,y+uy*30)])
    for i in PT.query(l,predicate='intersects'):
        _,_,po,dd=PP[i]
        for t in np.arange(.5,30,.4):
            if po.contains(Point(x+ux*t,y+uy*t)) and taghoejde(dd,x+ux*t,y+uy*t)>z+uz*t+.3: return True
    return False
def otsu(v):   # den lyshed, der deler tallene bedst i to bunker
    lo,hi=np.percentile(v,[1,99])
    if hi-lo<4: return None
    h,_=np.histogram(v,64,(lo,hi)); c=(np.arange(64)+.5)/64*(hi-lo)+lo; w=np.cumsum(h); m=np.cumsum(h*c); n=w[-1]; k=np.arange(63); bv=(m[-1]*w[k]/n-m[k])**2/np.maximum(w[k]*(n-w[k]),1); return float(c[bv.argmax()]+(hi-lo)/128)
def kandidater(d):   # de mørke firkanter på delen med måltal: side, x0-x1 langs tagfoden og y0-y1 på tværs i meter, lyshed mod resten af siden (rel), farve (c) og tagets farve (co), fyldt (fy),
    # mørkt i en ring på en halv meter rundt om (ring), sol på taget lige foran (foran), afstand til delens kant mod solen (solkant) og væk fra solen (modkant), nabotagets højde over dette ved solkanten (nabo), punkter af 5 i skygge af et tag (sk)
    im,_,_=tagfoto(d,st=ST,kant=0); a=im.astype(np.float32); g=g0=a.mean(-1); h,w=g.shape; W,L=h*ST,w*ST; gs=gs0=uniform_filter(g,5); cs=np.stack([uniform_filter(a[...,c],5) for c in range(3)],-1); blr=100*(a[...,2]-a[...,0])/(a.sum(-1)+1); bls=100*(cs[...,2]-cs[...,0])/(cs.sum(-1)+1)
    groen=(cs[...,1]>cs[...,0]+4)&(cs[...,1]>cs[...,2]+4); p=np.array(d['p']).reshape(-1,2)/10; a0=p[0]; u=(p[1]-a0)/np.hypot(*(p[1]-a0)); nv=np.array([-u[1],u[0]]); s=sol(nadir(d)); su,sn=float(s[:2]@u),float(s[:2]@nv); hy=max(1e-6,math.hypot(su,sn)); su,sn=su/hy,sn/hy; ud=[]
    yy=(W-(np.arange(h)+.5)*ST)[:,None]*np.ones((1,w)); xx=((np.arange(w)+.5)*ST)[None]*np.ones((h,1))   # punktets plads på taget i meter: y fra side 0 og op
    for si,S in [(0,yy>-1)] if d['t'] in('ensidig','flad') else [(0,yy<W/2-.2),(1,yy>W/2+.2)]:
        fod=np.where(S,yy if si==0 else W-yy,0)   # afstand fra tagfoden
        if d['t']=='valm': S=S&(xx>fod+.3)&(xx<L-fod-.3)   # kun den del af siden, der ligger mellem graterne
        S=S&(xx>.3)&(xx<L-.3)&(yy>.3)&(yy<W-.3)&~groen&(gs0<225)   # blanke pletter (genskin) er hverken tag eller mørke
        if S.sum()<600: continue
        mb=float(np.median(bls[S])); kanaler=((0,g0,gs0),(1,np.clip(160-10*(blr-mb),1,255),np.clip(160-10*(bls-mb),1,255)))   # kanal 1: hvor blå punktet er i forhold til taget, vendt så blåt er mørkt. Den finder solceller, der er lige så mørke som taget
        for ka,g,gs in kanaler:
         t=otsu(gs[S])
         if t is None: continue
         M,Lys=S&(gs<t),S&(gs>=t)
         if min(M.sum(),Lys.sum())<300: continue
         m0,m1=float(np.median(gs[M])),float(np.median(gs[Lys])); co=np.median(a[Lys],0)
         if m0>.93*m1: continue   # siden har kun én lyshed
         for ks,Mk in((0,M),(1,Lys)):
          for r0,r1,c0,c1 in firkanter(Mk) if ks==0 or (ka==0 and Lys.sum()<.6*S.sum()) else []:   # det lyse er kun solceller (i genskin), når det er den mindste del af siden
               b=g[r0:r1,c0:c1]; x0,x1,y0,y1=c0*ST,c1*ST,W-r1*ST,W-r0*ST; pk=[]
               for fx,fy in((.5,.5),(.2,.2),(.8,.2),(.2,.8),(.8,.8)):
                   X,Y=a0+u*(x0+(x1-x0)*fx)+nv*(y0+(y1-y0)*fy); pk.append(i_skygge(X,Y,taghoejde(d,X,Y),s))
               ring=np.zeros((h,w),bool); ring[max(0,r0-5):r1+5,max(0,c0-5):c1+5]=True; ring[r0:r1,c0:c1]=False; ring&=S
               q=gs[r0+2:r1-2,c0+2:c1-2]; uj=float((np.percentile(q,90)-np.percentile(q,10))/max(1,np.median(q)))
               dc,dr=int(round(su*9)),-int(round(sn*9)); fr=np.zeros((h+40,w+40),bool); fr[r0+dr+20:r1+dr+20,c0+dc+20:c1+dc+20]=True; fr[r0+20:r1+20,c0+20:c1+20]=False; n_fr=int(fr.sum()); foran=float((fr[20:-20,20:-20]&Lys).sum()/max(1,n_fr))   # striben på 0,9 meter mellem firkanten og solen
               kanter=[(x0,-1,0),(L-x1,1,0),(y0,0,-1),(W-y1,0,1)]; mod=[(e,ex,ey) for e,ex,ey in kanter if ex*su+ey*sn>.35]; e,ex,ey=min(mod) if mod else (99,0,0); vaek=min([e_ for e_,ex_,ey_ in kanter if ex_*su+ey_*sn<-.35],default=99)
               X,Y=a0+u*((x0+x1)/2+ex*((L-x1 if ex>0 else x0)+1.))+nv*((y0+y1)/2+ey*((W-y1 if ey>0 else y0)+1.)); nabo=max([taghoejde(PP[i][3],X,Y) for i in PT.query(Point(X,Y),predicate='within')],default=None) if mod else None
               Xc,Yc=a0+u*(x0+x1)/2+nv*(y0+y1)/2
               ude=S.copy(); ude[r0:r1,c0:c1]=False
               ud.append(dict(ka=ka,ly=round(float(np.median(gs0[r0:r1,c0:c1]))/max(1.,float(np.median(gs0[ude])) if ude.any() else 1.),2),k=ks,si=si,x=[round(float(v),1) for v in(x0,x1,y0,y1)],rel=round(float(np.median(b))/max(m1 if ks==0 else m0,1),2),m=round(m1 if ks==0 else m0),fy=round(float(Mk[r0:r1,c0:c1].mean()),2),c=[int(v) for v in np.median(a[r0:r1,c0:c1].reshape(-1,3),0)],co=[int(v) for v in co],sk=int(sum(pk)),
                   ring=round(float((ring&Mk).sum()/max(1,ring.sum())),2),foran=round(foran,2),solkant=round(float(e),1),modkant=round(float(vaek),1),nabo=None if nabo is None else round(float(nabo-taghoejde(d,Xc,Yc)),1),del_=round((r1-r0)*(c1-c0)/S.sum(),2),uj=round(uj,2),trin=trin(gs,S,r0,r1,c0,c1),kx=kam(b.mean(0)),ky=kam(b.mean(1)),W=round(W,1),L=round(L,1),t=d['t']))
    return ud
def godkendt(c,mild=False):   # er firkanten solceller? Tom tekst er ja, ellers grunden til et nej. mild bruges på huse, der har solceller i forvejen
    x0,x1,y0,y1=c['x']; a=(x1-x0)*(y1-y0); T=c['trin']; nt=sum(t is not None and t[0]>=.07 and t[1]>=.75 for t in T); nk=sum(t is None for t in T)   # nt: kanter med et rent trin op til taget, nk: kanter, hvor tagsiden slutter
    if a<4.5 or min(x1-x0,y1-y0)<1.4: return 'lille'
    if any(k[0]>=2.5 and k[3]>=18 and k[2]>=3 for k in(c['kx'],c['ky'])) and c['uj']<=.45: return ''   # et tydeligt gitter af streger
    if c['k']==1: return 'lys'
    if a>60 or c['del_']>.55: return 'stor'
    if c['fy']<(.8 if mild else .85): return 'hullet'
    if c['rel']>(.95 if nt==4 else .9): return 'svag'
    if c['rel']<.47: return 'sort'   # så mørkt er kun skygge
    if c['ring']>(.4 if nt>=3 or (mild and nt>=2) else .25): return 'ring'
    if c['sk']>=2: return 'skygge'
    if c['uj']>.22: return 'ujaevn'
    if c['c'][2]-c['c'][0]<-3: return 'roed'
    if not (nt>=3 or (nt==2 and nk==2)): return 'kanter'
    if nt==2 and ((T[0] is None or T[1] is None) and (y1-y0)>.8*c['W']*(1 if c['t'] in('ensidig','flad') else .5) or (T[2] is None or T[3] is None) and (x1-x0)>.5*c['L']): return 'baand'   # et bånd langs hele kanten er skygge eller et andet tag
    if c['solkant']<=.6 and c['nabo'] is not None and c['nabo']>=1.0: return 'nabo'   # et højere tag står lige mod solen
    return ''
def naesten(c):   # firkanter, reglen er i tvivl om. De tælles kun med på dele, der står på ja-listen
    x0,x1,y0,y1=c['x']; a=(x1-x0)*(y1-y0); T=c['trin']; nt=sum(t is not None and t[0]>=.07 and t[1]>=.75 for t in T); st=max([t[0] for t in T if t is not None and t[1]>=.75],default=0)
    return c['k']==0 and godkendt(c) in('ring','kanter','svag','hullet','baand','stor') and 5<=a<=45 and min(x1-x0,y1-y0)>=1.4 and c['uj']<=.14 and c['del_']<=.6 and nt>=2 and st>=.12 and .5<=c['rel']<=.93 and c['sk']<2 and c['c'][2]-c['c'][0]>=-3 and c['ring']<=.6
def blaa(c):   # blå firkanter: solceller, der er lige så mørke som taget, men mere blå. Tom tekst er ja, ellers grunden til et nej
    x0,x1,y0,y1=c['x']; a=(x1-x0)*(y1-y0); T=c['trin']; nt=sum(t is not None and t[0]>=.1 and t[1]>=.75 for t in T); nk=sum(t is None for t in T)
    if a<4.5 or min(x1-x0,y1-y0)<1.4: return 'lille'
    if a>70 or c['del_']>.6: return 'stor'
    if c['rel']>.8: return 'svag'
    if c['ly']<.6 or c['sk']>=2: return 'skygge'   # skygger er også blå, men meget mørkere end taget
    if c['fy']<.85: return 'hullet'
    if nt<1 or nt+nk<3: return 'kanter'
    return ''
def felt(c):   # firkanten i procent af tagsiden: [side, fra, til, nede, oppe]
    x0,x1,y0,y1=c['x']; L,W=c['L'],c['W']; hv=W if c['t'] in('ensidig','flad') else W/2; t0,t1=(y0/hv,y1/hv) if c['si']==0 else ((W-y1)/hv,(W-y0)/hv); return [c['si'],*(int(round(100*min(.97,max(.03,z)))) for z in(x0/L,x1/L,t0,t1))]
def afgoer(R_):   # {hus: {del: [[side, fra, til, nede, oppe], ...]}}. Reglen bestemmer, men den rammer kun to ud af tre gange. Derfor er hver del set efter på et ark:
    # de forkerte står på nej-listen, og de rigtige, som reglen var i tvivl om, på ja-listen (<område>_nej.json og <område>_ja.json, "hus.del").
    # De blå firkanter rammer kun hver tiende gang (glastage og skygger er også blå), så de tæller kun, når de står på blå-listen (<område>_blaa.json):
    # {"hus.del": [[x0, x1, y0, y1], ...]} er de firkanter, der er set efter på fotoet og er solceller. "haand" er felter, der er sat ind i hånden
    les=lambda f:set(json.load(open(f))) if os.path.exists(f) else set(); nej,ja=les(NEJ),les(JA); bl=json.load(open(BLAA)) if os.path.exists(BLAA) else {}; ud={}; lys=lambda v:[c for c in v or [] if not c.get('ka')]
    huse={k for k,r in R_.items() for j,v in r.items() for c in lys(v) if f'{k}.{j}' not in nej and (not godkendt(c) or f'{k}.{j}' in ja and naesten(c))}
    for k in sorted(huse):
        for j,v in R_[k].items():
            if f'{k}.{j}' in nej: continue
            for c in lys(v):
                if godkendt(c,True) and not (f'{k}.{j}' in ja and naesten(c)): continue
                ud.setdefault(k,{}).setdefault(j,[]).append(felt(c))
    for kj,valgt in sorted(bl.items()):
        if kj=='haand': continue
        k,j=kj.rsplit('.',1)
        for c in R_.get(k,{}).get(j) or []:
            if not c.get('ka') or not any(max(abs(p-q) for p,q in zip(c['x'],r))<=.3 for r in valgt): continue
            f=felt(c); F=ud.setdefault(k,{}).setdefault(j,[])
            if not any(g[0]==f[0] and max(0,min(g[2],f[2])-max(g[1],f[1]))*max(0,min(g[4],f[4])-max(g[3],f[3]))>.3*min((g[2]-g[1])*(g[4]-g[3]),(f[2]-f[1])*(f[4]-f[3])) for g in F): F.append(f)   # ikke oven i et felt, lysheden allerede har fundet
    for kj,felter in sorted(bl.get('haand',{}).items()): k,j=kj.rsplit('.',1); ud.setdefault(k,{}).setdefault(j,[]).extend(felter)
    return {k:{j:F for j,F in v.items() if F} for k,v in ud.items() if any(v.values())}
def ark_(R_,pr=36):   # ark til at se fundene efter: én tagdel pr. rude med firkanterne tegnet ind og "hus.del" over. Gul: tæller med i svaret.
    # Orange: reglen er i tvivl (kommer med, når delen står på ja-listen). Lyseblå: blåt fund, der ikke står på blå-listen. De lyseblå skrives også i en fil, så de rigtige kan kopieres over
    from PIL import Image,ImageDraw
    svar=afgoer(R_); nej=set(json.load(open(NEJ))) if os.path.exists(NEJ) else set(); Q=[]; fund={}; CW,CH=300,190
    for k in sorted(R_):
        for j,v in R_[k].items():
            F=[]
            for c in v or []:
                if felt(c) in svar.get(k,{}).get(j,[]): F.append((c['x'],'#ffff00'))
                elif c.get('ka') and not blaa(c): F.append((c['x'],'#00ffff')); fund.setdefault(f'{k}.{j}',[]).append(c['x'])
                elif not c.get('ka') and f'{k}.{j}' not in nej and naesten(c): F.append((c['x'],'#ff9900'))
            if F: Q.append((k,int(j),F))
    def rude(e):
        k,j,F=e; r=Image.new('RGB',(CW,CH),'#181818'); g=ImageDraw.Draw(r); g.text((2,2),f'{k}.{j}',fill='#ffff00')
        try: im,_,_=tagfoto(H[k]['dele'][j],st=ST,kant=0)
        except Exception: return r
        h,w=im.shape[:2]; f=min((CW-4)/w,(CH-18)/h,4); r.paste(Image.fromarray(im).resize((max(1,int(w*f)),max(1,int(h*f))),Image.BICUBIC),(2,16))
        for (x0,x1,y0,y1),fv in F: g.rectangle([2+x0/ST*f,16+(h-y1/ST)*f,2+x1/ST*f,16+(h-y0/ST)*f],outline=fv,width=1)
        return r
    with ThreadPoolExecutor(6) as ex: C=list(ex.map(rude,Q))
    for a in range(0,len(C),pr):
        b=C[a:a+pr]; bill=Image.new('RGB',(6*CW,((len(b)+5)//6)*CH),'#000')
        for i,c in enumerate(b): bill.paste(c,((i%6)*CW,(i//6)*CH))
        bill.save(f'{RAA}solceller_{OMR}_ark{a//pr}.jpg',quality=85)
    with open(f'{RAA}solceller_{OMR}_blaa_fund.json','w') as o: o.write('{\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,separators=(',',':')) for k,v in sorted(fund.items()))+'\n}\n')
    print(len(Q),'tagdele på',(len(C)+pr-1)//pr,'ark:',f'{RAA}solceller_{OMR}_ark*.jpg;',len(fund),'dele med lyseblå fund i',f'{RAA}solceller_{OMR}_blaa_fund.json')
if __name__=='__main__':
    if ARG[0]=='del':
        noegle()
        for k in ARG[1:]:
            r={}
            for j,d in enumerate(H[k]['dele']):
                if 'z' in d and d['t'] in('saddel','valm','ensidig','flad') and len(d['p'])==8 and Polygon(np.array(d['p']).reshape(-1,2)/10).area>=MINDST:
                    try: r[j]=kandidater(d)
                    except Exception as e: r[j]=None
            print(json.dumps([k,r]),flush=True)
    else:
        T=time.time(); os.makedirs(os.path.dirname(FIL),exist_ok=True); UD=json.load(open(RAAFIL)) if os.path.exists(RAAFIL) else {}
        sted=lambda k:(lambda p:(int((p.min(0)+p.max(0))[0]//500),int((p.min(0)+p.max(0))[1]//500),k))(np.concatenate([np.array(d['p']).reshape(-1,2)/10 for d in H[k]['dele']]))
        maalte=sorted([k for k,h in H.items() if all('z' in d for d in h['dele'])],key=sted); huse=[k for k in maalte if k not in UD] if ARG[0]=='alle' else [] if ARG[0] in('afgoer','ark') else [a for a in ARG if a in H]
        if huse:
            noegle(); n=max(1,min(6,(os.cpu_count() or 4)//2)) if NFIL else 1; B=[huse[i::n] for i in range(n) if huse[i::n]]; laas=threading.Lock()
            def koer(b):
                for i in range(0,len(b),30):
                    r=[json.loads(l) for l in subprocess.run([sys.executable,__file__,BY,OMR,'del',*b[i:i+30],*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout.splitlines() if l.startswith('[')]
                    with laas:
                        UD.update({q[0]:q[1] for q in r}); print(f'{time.time()-T:5.0f}s',len(UD),'huse',flush=True)
                        if b is B[0]:
                            try: json.dump(UD,open(RAAFIL+'.ny','w')); os.replace(RAAFIL+'.ny',RAAFIL); ryd()
                            except Exception as e: print('kunne ikke gemme undervejs:',e,flush=True)
            with ThreadPoolExecutor(n) as ex: list(ex.map(koer,B))
            json.dump(UD,open(RAAFIL,'w'))
        if ARG[0]=='ark': noegle(); ark_(UD)
        F=afgoer(UD)
        with open(FIL,'w') as o: o.write('{\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,separators=(',',':')) for k,v in sorted(F.items()))+'\n}\n')
        print('tage set efter på',len(UD),'huse; solceller på',len(F),'huse,',sum(len(v) for h in F.values() for v in h.values()),'felter;',round(time.time()-T),'s:',FIL)
