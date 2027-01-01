# Læste huse (data/detaljer/*.json): vinduer, døre, porte og tag, som er læst på skråfoto efter data/OPSKRIFT.md. Bruges af byg.py og tjek.py.
import os,json,glob
MUR=dict(roed='#9c6b5a',gul='#bba27a',brun='#80675a',hvid='#e4e1da',graa='#9b9a96',sort='#303234',blaa='#93a6b6',groen='#6d7c69')
RAMME=dict(hvid='#ecebe6',sort='#26282a',graa='#8b8e90',brun='#5b4031',roed='#7e3529')
MATERIALE=dict(sten=1,puds=2,trae=3); TAG=dict(tegl=1,plader=2,pap=3,staal=4,straa=5,glas=4)
AABNING=dict(vindue=0,doer=1,glasdoer=2,port=3,aaben=4); PAA_TAGET=dict(skorsten=0,haette=1,ovenlys=2,ventilation=3,lys_haette=4,koeler=5,raekvaerk=6)
FORAN=dict(altan=0,baldakin=1,svalegang=2,glastag=3)
def alle(her,omraader):   # alle læste huse i de målte områder
    ud={}
    for o in omraader:
        for f in sorted(glob.glob(f'{her}/detaljer/{o}/*.json')): ud.update(json.load(open(f,encoding='utf8')))
    return ud
def aab(q):   # felter vandret og lodret, og en egen farve på rammen
    f=[v for v in q if isinstance(v,str)]; n=[v for v in q if not isinstance(v,str)]
    return [*n,*[0]*(2-len(n)),RAMME.get(f[0],MUR.get(f[0]))] if f else n
def kort(hus,d):   # det, siden skal bruge, i korteste form
    r=lambda q:[round(float(v),2) for v in q]
    ud=dict(m=MATERIALE.get(d.get('slags'),2),k=TAG.get(d.get('tag'),1),r=RAMME.get(hus.get('ramme'),'#ecebe6'),v=[[q[0],*r(q[1:5]),AABNING[q[5]],*aab(q[6:])] for q in d.get('aabninger',[])])
    if d.get('stolper'): ud['o']=MUR.get(d.get('mur'),'#e4e1da')   # tag på stolper: farven på stolper og tagkant
    if d.get('paa_taget'): ud['t']=[[PAA_TAGET[q[0]],*r(q[1:])] for q in d['paa_taget']]
    if d.get('foran'): ud['a']=[[q[0],*r(q[1:6]),FORAN[q[6]],MUR[q[7]]] for q in d['foran']]   # altaner og baldakiner: [side, venstre kant, bund, bredde, højde, dybde, slags, farve]
    if d.get('inde'): ud['n']=[r(q) for q in d['inde']]
    if d.get('gavl'): ud['g']=[MUR[d['gavl'][0]],MATERIALE[d['gavl'][1]]]
    if d.get('sider'): ud['s']={k:[MUR[f],MATERIALE[m]] for k,(f,m) in d['sider'].items()}
    return ud

def carporte(det,huse,C):   # små bygninger, hvor carporte.py har set, hvilke sider der er åbne: [siderne, vægfarve]. De lægges ind, som om huset var læst
    for n,(sider,farve) in C.items():
        k,j=n.split('_'); m=huse.get(k)
        if not m or int(j)>=len(m['dele']) or sider=='x': continue
        h=det.setdefault(k,{'ramme':'hvid','dele':{}}); x=h['dele'].get(j)
        if x and (x.get('udgaar') or x.get('stolper') or x.get('aabninger')): continue   # er den læst på et ark, gælder det
        p=m['dele'][int(j)]['p']; L=[((p[i*2]-p[(i*2+2)%len(p)])**2+(p[i*2+1]-p[(i*2+3)%len(p)])**2)**.5/10 for i in range(len(p)//2)]; x=h['dele'][j]={**dict(slags='trae',tag='tegl' if m['dele'][int(j)]['t'] in('saddel','valm') else 'pap'),**(x or {}),**({'mur':farve} if farve else {})}
        if sider=='alle': x['stolper']=True; x.setdefault('mur','brun')
        elif sider: x['aabninger']=[[int(i),.16,0,round(L[int(i)]-.32,2),9,'aaben'] for i in sider if int(i)<len(L) and L[int(i)]>1]

def udhaeng(det,huse,U):   # steder, hvor man kan gå ind under taget (udhaeng.py): {"hus_del":[[x0,x1,y0,y1,højde],...]} i meter, x langs side 0 og y ind over huset. De kanter af firkanten, der ligger i en ydervæg, er åbne
    for n,F in U.items():
        k,j=n.split('_'); m=huse.get(k)
        if not m or int(j)>=len(m['dele']) or len(m['dele'][int(j)]['p'])!=8: continue
        p=m['dele'][int(j)]['p']; af=lambda a,b:((p[a]-p[b])**2+(p[a+1]-p[b+1])**2)**.5/10; L,W=af(0,2),af(0,6); x=det.setdefault(k,{'ramme':'hvid','dele':{}})['dele'].setdefault(j,{}); x['inde']=F
        for x0,x1,y0,y1,h in F:
            for s,å,a,b in((0,y0<.1,x0,x1),(1,x1>L-.1,y0,y1),(2,y1>W-.1,L-x1,L-x0),(3,x0<.1,W-y1,W-y0)):
                if å: a,b=(0 if a<.1 else a),(b+.1 if b>(W if s%2 else L)-.1 else b)   # helt ud til hjørnet, så der ikke står en strimmel væg tilbage
                if å: x['aabninger']=[q for q in x.get('aabninger',[]) if q[0]!=s or q[5]=='aaben' or not a-.1<q[1]+q[3]/2<b+.1]+[[s,round(a,2),0,round(b-a,2),h,'aaben']]   # det, der var læst som vindue eller dør her, er hullet

def kuloer(M,det):   # målte murfarver (mure.py) holdt op mod den farve, der er læst. En mur, der er læst som rød, gul eller brun, men målt næsten grå, er målt i skygge eller på noget foran muren. Den får kulør fra en anden del af huset eller fra de tydeligste af områdets mure med samme farve
    rgb=lambda c:[int(c[i:i+2],16) for i in(1,3,5)]; styrke=lambda c:(c[0]-c[2])/max(1,sum(c)/3); G={}; ud={k:dict(v) for k,v in M.items()}; n=0
    for k,h in det.items():
        for j,d in h['dele'].items():
            if d.get('mur') in('roed','gul','brun') and j in M.get(k,{}): G.setdefault(d['mur'],[]).append((k,j,rgb(M[k][j])))
    for q in G.values():
        q.sort(key=lambda t:styrke(t[2])); mid=styrke(q[len(q)//2][2]); top=q[len(q)*3//4][2]; L=sorted(sum(t[2])/3 for t in q); lo,ml=L[len(L)//4],L[len(L)//2]
        for k,j,c in q:
            hvid=sum(c)/3>L[len(L)*19//20] and styrke(c)<mid   # lysere end næsten alle andre: målt på hvide vinduer
            if styrke(c)>=mid/2 and not hvid: continue
            if any(sum(c)<.75*sum(t[2]) and styrke(t[2])>=mid/2 for t in q if t[0]==k): continue   # tydeligt mørkere end resten af huset: et trappetårn eller en mørk tilbygning, ikke en målefejl
            egne=[t[2] for t in q if t[0]==k and styrke(t[2])>=mid]; f=max(egne or [top],key=styrke); l=sum(f if egne else c)/3; l=ml if l<lo or hvid and not egne else l; ud[k][j]='#'+''.join('%02x'%min(255,round(v*l*3/sum(f))) for v in f); n+=1
    for k,h in det.items():
        for j,d in h['dele'].items():
            if d.get('mur')=='roed' and d.get('slags')=='sten' and j in ud.get(k,{}): ud[k][j]=mursten(ud[k][j])
    return ud,n
def mursten(c):   # en rød murstensmur uden fotoets grå slør, ligesom tegl() for tagene. Styrken løftes, også på mure, der er målt næsten grå, for de er læst som røde
    v=[int(c[i:i+2],16) for i in(1,3,5)]; m=sum(v)/3; s=max(0,(v[0]-v[2])/m); a=(max(1.7*s,.16+.9*s)-s)/.56; u=[q+m*a*r for q,r in zip(v,(.325,-.09,-.235))]
    return '#'+''.join('%02x'%max(0,min(255,round(q*.9))) for q in u)
ind=lambda q:q if q>=.35 else 0   # mindre end 35 cm er ikke til at se: lad væggen stå, hvor taget slutter
def tegl(c):   # et rødt tegltag uden fotoets grå slør. Skråfotos farver er blege; kortets græs er gjort friskere end fotoets, og uden det samme løft ser røde tage udvaskede ud ved siden af. Løftet vokser jævnt fra brune til røde tage, og farven holdes rød, ellers bliver den orange
    v=[int(c[i:i+2],16) for i in(1,3,5)]; m=sum(v)/3; op=lambda t,a,b:max(0,min(1,(t-a)/(b-a))); w=op((v[0]-v[2])/m,.06,.18)*op((v[0]-v[1])/m,.01,.06); k=1+.7*w
    u=[m+(q-m)*k for q in v]; u[1]-=.035*m*w; l=(1-.05*w)*(.2126*v[0]+.7152*v[1]+.0722*v[2])/(.2126*u[0]+.7152*u[1]+.0722*u[2]); return '#'+''.join('%02x'%max(0,min(255,round(q*l))) for q in u)
def tegltage(dele,laest):   # {del: farve} for husets tegltage. Fløje med næsten samme farve har samme slags tegl og får én farve: forskellen er solen og målingen
    rgb=lambda c:[int(c[i:i+2],16) for i in(1,3,5)]; T=[(j,rgb(d['f'])) for j,d in enumerate(dele) if d.get('f') and laest.get(str(j),{}).get('tag')=='tegl']; ud={}
    def fl(j): p=dele[j]['p']; n=len(p)//2; return abs(sum(p[2*i]*p[2*((i+1)%n)+1]-p[2*((i+1)%n)]*p[2*i+1] for i in range(n)))
    T.sort(key=lambda t:-fl(t[0])); grp=[]
    for j,c in T:
        g=next((g for g in grp if max(abs(a-b) for a,b in zip(g[0][1],c))<28),None); g.append((j,c)) if g else grp.append([(j,c)])
    for g in grp:
        A=sum(fl(j) for j,_ in g) or 1; f=tegl('#'+''.join('%02x'%round(sum(c[i]*fl(j) for j,c in g)/A) for i in range(3))); ud.update({j:f for j,_ in g})
    return ud
def facade(F,d,lys):   # facader, der står inde under taget (facader.py), i korteste form: stykker [x0,x1,dybde], søjler og felter [x0,x1,bund,top,dybde,farve,ruder]. lys: gør fotoets farve til kortets
    ud={}
    for side,vs in F.items():
        aab=[q for q in d.get('aabninger',[]) if q[0]==int(side)]
        if any(q[5]=='aaben' for q in aab): continue   # en åben carport: væggen derinde er ikke facaden
        ud[side]=[]
        for w in vs:
            f=[]; fa=w.get('farve')
            for q in w['felter']:
                c=lys(q[5]); ru=q[6:7] if not aab else []   # åbninger, der er læst på arket, er sikrere end scriptets ruder
                if w.get('skygge_helt') and fa:   # en væg i skygge: husets egen murfarve, og kun felter, der skiller sig tydeligt ud i lys
                    k=sum(q[5])/max(1,sum(fa)); over=sum(max(0,min(a[1]+a[3]-w['s0'],q[1])-max(a[1]-w['s0'],q[0])) for a in aab)>.3*(q[1]-q[0]); c=None if .6<k<1.5 or over else round(k,2)
                f.append([*q[:4],ind(q[4]),c,*ru])
            ud[side].append(dict(s=w['s0'],L=w['L'],d=[[a,b,ind(t)] for a,b,t in w['stykker']],o=w['soejler'],j=w.get('jord',0),f=f))
    return ud
def flyt(F,v):   # åbninger, der er læst som om væggen stod ved tagkanten, får deres rigtige plads inde på facaden
    for a in v[:]:
        for w in F.get(str(a[0]),[]):
            x0,x1=a[1]-w['s0'],a[1]+a[3]-w['s0']; m=(x0+x1)/2
            if not 0<m<w['L']: continue
            k=max(((min(x1,q[1])-max(x0,q[0]),q) for q in w['felter'] if q[2]<1 or len(q)>6),key=lambda t:t[0]); q=k[1]; y=max(0,w.get('jord',0))
            if a[5] in(AABNING['doer'],AABNING['glasdoer']):
                if k[0]>.6*a[3] and q[1]-q[0]<2*a[3]: a[1]=round(w['s0']+q[0]+.06,2); a[3]=round(q[1]-q[0]-.12,2); a[4]=min(q[3],y+2.3)-y
                a[2]=round(y,2); a[4]=round(a[4],2)
            else: a[2]=round(max(y+.1,a[2]-w.get('ned',0)*next((ind(d) for p,r,d in w['stykker'] if p<=m<=r),0)),2)   # et vindue ligger lavere, end det ser ud til, når væggen står længere inde
