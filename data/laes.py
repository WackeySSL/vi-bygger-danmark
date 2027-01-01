# Læser selv vinduer og døre på husenes vægge ud fra skråfotos. Kør: python laes.py <by> <område> <husnumre> --noegle <fil>     Måling mod huse, der er læst i forvejen: python laes.py <by> <område> maal <antal> <frø> --noegle <fil>
# Forslagene lægges i data/raa/<by>/laes_<område>.json med billeder i data/raa/<by>/laes/. Se data/OPSKRIFT.md.
# Sådan virker det: hvert foto af væggen rettes op. Væggens egen farve findes, også hvor den skifter mellem sol og skygge. Det, der afviger fra væggen på de fleste af fotoene, er en åbning. Et træ eller en bil foran flytter sig fra foto til foto og falder fra.
import sys,subprocess,time,warnings,random,glob; warnings.simplefilter('ignore')
import ark as A
from ark import *
from scipy.ndimage import binary_closing,median_filter,gaussian_filter,label,find_objects,binary_fill_holes,binary_opening,zoom
ST=.05   # meter pr. punkt
def vaegfarve(I):   # væggens farve i hvert punkt (log): et stort medianfilter, hvor åbningerne tages ud anden gang
    g=I[::4,::4]; w=(max(3,int(1.6/ST/4)|1),max(3,int(5/ST/4)|1)); m=np.stack([median_filter(g[...,c],w,mode='nearest') for c in range(3)],-1)
    for _ in range(2):
        x=np.where((np.abs(g-m).mean(-1)>.16)[...,None],m,g); m=np.stack([median_filter(x[...,c],w,mode='nearest') for c in range(3)],-1)
    return np.stack([zoom(m[...,c],(I.shape[0]/m.shape[0],I.shape[1]/m.shape[1]),order=1,mode='nearest',grid_mode=True)[:I.shape[0],:I.shape[1]] for c in range(3)],-1)
def afvig(v,n=6):   # hvor meget hvert punkt afviger fra væggen på hvert foto
    kd=[f for _,f in A.kandidater(v,9) if A.aabent(v,f)>=.75][:n]
    if not kd: return None
    d=[]; gr=[]
    for f in kd: i=ret_op(v,f,st=ST,ned=0,op=0,kant=0).astype(float); a=np.log(i+12); d.append(a-vaegfarve(a)); gr.append((i[...,1]>i[...,0]*1.04)&(i[...,1]>i[...,2]*1.06))
    d=np.stack(d); l=d.mean(-1); E=np.median(np.abs(l)+1.6*np.abs(d-l[...,None]).mean(-1),0); return dict(E=gaussian_filter(E,.6),l=np.stack([gaussian_filter(x,.6) for x in l]),L=np.median(l,0),C=np.median(d,0),G=np.mean(gr,0),kd=kd)
TR=(.045,.07,.1,.15,.22,.32,.5)   # så meget skal et punkt afvige: hver grænse giver sine forslag
def forslag(R):   # firkanter, der kan være en åbning [x0,x1,y0,y1] i punkter
    E,L=R['E'],R['L']; h,w=E.shape; ud=[]
    def tag(M,luk=0):
        if luk: M=binary_closing(np.pad(M,luk),np.ones((luk,luk)))[luk:-luk,luk:-luk]   # sprosser deler ruden i små stykker: luk hullerne
        M=binary_opening(binary_fill_holes(np.pad(M,1))[1:-1,1:-1],np.ones((4,4))); lb,_=label(M)
        for i,s in enumerate(find_objects(lb)):
            m=lb[s]==i+1; c0,c1=m.sum(0),m.sum(1)
            for k in(.25,.6):
                c=np.flatnonzero(c0>=k*c0.max()); r=np.flatnonzero(c1>=k*c1.max()); q=(s[1].start+c[0],s[1].start+c[-1]+1,s[0].start+r[0],s[0].start+r[-1]+1); b_,h_=(q[1]-q[0])*ST,(q[3]-q[2])*ST
                if .3<=b_<=9 and .3<=h_<=3.2: ud.append(q)
    for t in TR: tag(E>t); t>.08 and(tag(L<-t),tag(L>t)); .06<t<.3 and tag(E>t,7)
    X=sorted(set(ud)); ny=[]
    for q in X:
        b_,h_=(q[1]-q[0])*ST,(q[3]-q[2])*ST; to,bu=(h-q[2])*ST,(h-q[3])*ST
        if .65<=b_<=5 and 1.75<to<2.6 and .15<bu<1.6: ny.append((q[0],q[1],q[2],h))   # en dør, hvor kun ruden skiller sig ud: prøv den helt ned til jorden
        for o in X:   # to stykker ved siden af hinanden i samme højde er måske ét vindue
            if 0<=o[0]-q[1]<=.35/ST and abs(o[2]-q[2])<5 and abs(o[3]-q[3])<5 and (o[1]-q[0])*ST<6: ny.append((q[0],o[1],min(q[2],o[2]),max(q[3],o[3])))
    X=np.array(sorted(set(X)|set(ny))); beh=[]
    for q in X:   # næsten ens forslag er ét
        if not beh or max(ov(q,np.array(beh)))<.85: beh.append(q)
    return np.array(beh) if beh else np.zeros((0,4),int)
def ov(q,B):   # overlap mellem én firkant og mange
    i=np.clip(np.minimum(q[1],B[:,1])-np.maximum(q[0],B[:,0]),0,None)*np.clip(np.minimum(q[3],B[:,3])-np.maximum(q[2],B[:,2]),0,None); return i/((q[1]-q[0])*(q[3]-q[2])+(B[:,1]-B[:,0])*(B[:,3]-B[:,2])-i)
def tal(R,B,v):   # det, der skal til for at bedømme hvert forslag
    E,L,C,G,l=R['E'],R['L'],R['C'],R['G'],R['l']; h,w=E.shape; I=lambda a:np.pad(a.astype(float).cumsum(0).cumsum(1),((1,0),(1,0))); iE,iL,iG,iE2,iA=I(E),I(L),I(G),I(E**2),I(np.ones_like(E)); iC=[I(C[...,c]-L) for c in(0,2)]
    par_=[(I(l[a]*l[b]),) for a in range(len(l)) for b in range(a)][:6]; i2=[I(x**2) for x in l]; i1=[I(x) for x in l]; pr=[(a,b) for a in range(len(l)) for b in range(a)][:6]
    def s(i,x0,x1,y0,y1): x0,x1,y0,y1=[int(q) for q in(max(0,x0),min(w,x1),max(0,y0),min(h,y1))]; return (i[y1,x1]-i[y0,x1]-i[y1,x0]+i[y0,x0]) if x1>x0 and y1>y0 else 0.
    def m(i,*q): n=s(iA,*q); return s(i,*q)/n if n else 0.
    stoej=float(np.percentile(E,30)); andel=float((E>.15).mean()); ud=[]; bu,to=h-B[:,3],h-B[:,2]
    for n,(x0,x1,y0,y1) in enumerate(B):
        q=(x0,x1,y0,y1); k=3; r=5; bx,by=x1-x0,y1-y0; e=m(iE,*q); al=(x0-r,x1+r,y0-r,y1+r); na=s(iA,*al)-s(iA,*q); ring=(s(iE,*al)-s(iE,*q))/max(1,na)
        kv=[m(iE,x0,x0+k,y0,y1)-m(iE,x0-k-1,x0-1,y0,y1),m(iE,x1-k,x1,y0,y1)-m(iE,x1+1,x1+k+1,y0,y1),m(iE,x0,x1,y0,y0+k)-m(iE,x0,x1,y0-k-1,y0-1),m(iE,x0,x1,y1-k,y1)-m(iE,x0,x1,y1+1,y1+k+1)]
        ko=[]
        for (a,b),(p,) in zip(pr,par_):
            ma,mb=m(i1[a],*al),m(i1[b],*al); ko.append((m(p,*al)-ma*mb)/np.sqrt(max(1e-4,m(i2[a],*al)-ma**2)*max(1e-4,m(i2[b],*al)-mb**2)))
        mid=m(iE,x0+bx//4,x1-bx//4,y0+by//4,y1-by//4); sp=np.sqrt(max(0,m(iE2,*q)-e*e))
        ud.append([bx*ST,by*ST,bx/by,(h-y1)*ST,y0*ST,min(x0,w-x1)*ST,w*ST,h*ST,e,ring,e-ring,e/(stoej+.02),*sorted(kv),kv[2],kv[3],sp/(e+.02),mid,m(iL,*q),m(iG,*q),m(iG,*al),m(iC[0],*q),m(iC[1],*q),np.mean(ko) if ko else -.5,min(ko) if ko else -.5,len(l),stoej,andel,float(((np.abs(bu-bu[n])<3)&(np.abs(to-to[n])<3)).sum()),m(iE,x0,x1,y1+2,y1+14),m(iE,x0,x1,y0-14,y0-2)])
    return np.array(ud,np.float32).reshape(len(B),33)
def doem(X,T):   # træerne (laes_model.json) lægger hver lidt til: hvor godt passer firkanten
    y=np.full(len(X),T['start'])
    for f,t,w in T['traer']:   # hvert træ er fuldt med dybde D: f og t i niveauer, w i bladene
        i=np.zeros(len(X),int)
        for d in range(T['dybde']): j=2**d-1+i; i=2*i+(X[np.arange(len(X)),np.array(f)[j]]>np.array(t)[j])
        y+=np.array(w)[i]
    return y
MF=f'{HER}/laes_model.json'; MODEL=json.load(open(MF)) if os.path.exists(MF) else None; KRAV=.22
def vaelg(B,p,krav=KRAV):   # de bedste, uden at de ligger oven i hinanden
    ud=[]
    for i in np.argsort(-p):
        if p[i]<krav: break
        if not ud: ud.append(i); continue
        b=B[ud]; x=np.clip(np.minimum(B[i][1],b[:,1])-np.maximum(B[i][0],b[:,0]),0,None)*np.clip(np.minimum(B[i][3],b[:,3])-np.maximum(B[i][2],b[:,2]),0,None); a=(B[i][1]-B[i][0])*(B[i][3]-B[i][2]); ab=(b[:,1]-b[:,0])*(b[:,3]-b[:,2])
        if (x/np.minimum(a,ab)).max()<.25: ud.append(i)
    return ud
def kryds(B,sik,E):   # etagehuse har vinduer i rækker og søjler: hvor en række og en søjle mødes, og der mangler et vindue, ses der efter med et lavere krav
    S=B[sik]; ud=[]
    def snit(x0,x1,y0,y1): a=E[max(0,y0):y1,max(0,x0):x1]; return float(a.mean()) if a.size else 0.
    def kon(q):
        x0,x1,y0,y1=[int(round(c)) for c in q]; i=snit(x0,x1,y0,y1); k=4; a=E[max(0,y0-k):y1+k,max(0,x0-k):x1+k]; n=a.size-(x1-x0)*(y1-y0); return i-(a.sum()-i*(x1-x0)*(y1-y0))/max(1,n)
    K_=[kon(q) for q in S]
    for a in S:
        ra=[i for i,o in enumerate(S) if abs(o[2]-a[2])<4 and abs(o[3]-a[3])<5]
        if len(ra)<3: continue
        kr=max(.018,.3*float(np.median([K_[i] for i in ra])))
        for b in S:   # samme bredde i en anden etage
            if abs(b[2]-a[2])<20 or abs((b[3]-b[2])-(a[3]-a[2]))>7: continue
            q=np.array([b[0],b[1],np.median([S[i][2] for i in ra]),np.median([S[i][3] for i in ra])])
            x=np.clip(np.minimum(q[1],S[:,1])-np.maximum(q[0],S[:,0]),0,None)*np.clip(np.minimum(q[3],S[:,3])-np.maximum(q[2],S[:,2]),0,None)
            if x.max()>0 or any(ov(q,np.array([u]))[0]>.1 for u in ud): continue
            if kon(q)>kr: ud.append(q)
    return ud
def raekker(B,p,h,krav=KRAV,lav=.09,E=None):   # vinduer står i rækker: ens vinduer får samme størrelse, og et svagt forslag tæller med, når det ligner to sikre i samme række. Giver [x0,x1,y0,y1,p]
    if not len(B): return []
    sik=vaelg(B,p,krav); B=B.astype(float); q=p.copy(); t,w,hj=B[:,2],B[:,1]-B[:,0],B[:,3]-B[:,2]
    for i in range(len(B)):
        n=sum(1 for j in sik if j!=i and abs(t[j]-t[i])<4 and abs(hj[j]-hj[i])<5 and abs(w[j]-w[i])<5 and ov(B[i],B[[j]])[0]<.1)
        if n>=1 and not(h-B[i,3]<1.3/ST and hj[i]<1.05/ST): q[i]+=.05*min(3,n)
    q[(h-B[:,3]<1.3/ST)&(hj<1.05/ST)&(w>1.2/ST)|(h-B[:,3]<.4/ST)&(hj<1.5/ST)]-=.12   # lavt ved jorden: oftest en busk eller en bænk
    ud=[i for i in vaelg(B,q,krav) if p[i]>lav]; F=[[*B[i],float(p[i])] for i in ud]
    if E is not None and len(ud)>=6: F+=[[*q,.2] for q in kryds(B,ud,E)]
    for a,b,m in((2,3,5),(0,1,0)):   # ret toppen og højden ind efter de andre i rækken, og bredden efter dem af samme slags
        G=[list(f) for f in F]
        for f,g in zip(F,G):
            l=[o for o in F if abs(o[2]-f[2])<5 and abs((o[3]-o[2])-(f[3]-f[2]))<6 and abs((o[1]-o[0])-(f[1]-f[0]))<6]
            if len(l)<2: continue
            if m: g[2],g[3]=float(np.median([o[2] for o in l])),float(np.median([o[3] for o in l]))
            else: c,w_=(f[0]+f[1])/2,float(np.median([o[1]-o[0] for o in l])); g[0],g[1]=c-w_/2,c+w_/2
        F=G
    return F
def slags(b,w,h):
    if b<.1 and h>1.5: return 'glasdoer' if w>1.25 else 'doer'
    if b>1.5 and h>1.75 and w<1.6: return 'glasdoer'   # altandør
    return 'vindue'
def felt_(v,q,h): x0,x1,y0,y1=q; return [v['kant'],round(float(v['s0']+x0*ST),2),round(float((h-y1)*ST),2),round(float((x1-x0)*ST),2),round(float((y1-y0)*ST),2)]
def vaeg(v):
    R=afvig(v)
    if R is None: return None
    B=forslag(R); h=R['E'].shape[0]; ud=[]
    if len(B) and MODEL:
        p=doem(tal(R,B,v),MODEL)
        for *b,pi in raekker(B,p,h,E=R['E']):
            q=felt_(v,b,h)
            if q[2]<.45 and q[4]>1.4 or q[2]<.85 and q[4]>1.3 and .65<q[3]<1.4:   # en dør går til jorden, også når dens fod er skjult
                q[4]=round(q[4]+q[2],2); q[2]=0.
            ud.append([*q,slags(*q[2:]),round(pi,2)])
    return ud,R['E'],R['kd']
DET={}
for o in glob.glob(f'{HER}/detaljer/{OMR}/*.json'): DET.update(json.load(open(o)))
def iou(a,b):
    x=min(a[1]+a[3],b[1]+b[3])-max(a[1],b[1]); y=min(a[2]+a[4],b[2]+b[4])-max(a[2],b[2]); i=max(0,x)*max(0,y); return i/(a[3]*a[4]+b[3]*b[4]-i)
def par(F,G,mi=.25):   # hvilke fund svarer til facit
    q=sorted(((iou(a,b),i,j) for i,a in enumerate(F) for j,b in enumerate(G)),reverse=True); A_,B_=set(),set(); ud=[]
    for s,i,j in q:
        if s>=mi and i not in A_ and j not in B_: A_.add(i); B_.add(j); ud.append((i,j,s))
    return ud
def hus(k,mappe=None):
    ud={}; rk=[]
    for v in A.vaegge(k,2.5):
        r=vaeg(v)
        if r is None: continue
        ud.setdefault(str(v['del_']),[]).append([v['kant'],v['s0'],v['L'],r[0]])
        if mappe: rk.append((v,r))
    if mappe and rk:
        p=30; B=1900; x=y=rh=0; W=Image.new('RGB',(B,9000),'#222'); g=ImageDraw.Draw(W)
        for v,(Q,E,kd) in rk:
            a=Image.fromarray(lys(ret_op(v,kd[0],st=1/p,ned=0,op=0,kant=0))); d=ImageDraw.Draw(a); e=Image.fromarray((E*400).clip(0,255).astype(np.uint8)).resize(a.size).convert('RGB')
            for q in Q: d.rectangle([(q[1]-v['s0'])*p,a.height-(q[2]+q[4])*p,(q[1]-v['s0']+q[3])*p,a.height-q[2]*p],outline={'vindue':'#00ffff','doer':'#ff40ff','glasdoer':'#ffff00'}[q[5]],width=2)
            b=max(a.width,150)
            if x and x+b>B: x=0; y+=rh; rh=0
            if y+2*a.height+30>9000: break
            g.text((x,y),f"{v['del_']}_{v['kant']} {len(kd)} fotos",fill='yellow',font=FT); W.paste(a,(x,y+18)); W.paste(e,(x,y+22+a.height)); x+=b+10; rh=max(rh,2*a.height+34)
        W.crop((0,0,B,y+rh)).save(f'{mappe}/{k}.jpg',quality=86)
    return ud
def data(k):   # alle forslag på husets vægge med tal og facit, til oplæringen
    ud=[]
    for v in A.vaegge(k,2.5):
        x=DET[k]['dele'].get(str(v['del_']))
        if not x or x.get('udgaar') or x.get('stolper'): continue
        G=[q for q in x.get('aabninger',[]) if q[0]==v['kant'] and v['s0']-.2<q[1]+q[3]/2<v['s0']+v['L']+.2]
        if any(q[5]=='aaben' for q in G): continue
        R=afvig(v)
        if R is None: continue
        B=forslag(R); h=R['E'].shape[0]; F=[felt_(v,b,h) for b in B]; Y=np.array([[iou(f,g) for g in G] for f in F],np.float32).reshape(len(F),len(G)); ud.append((k,v['del_'],v['kant'],v['s0'],h,B,tal(R,B,v),Y,np.array([[*q[1:5],q[5]!='vindue'] for q in G],np.float32).reshape(-1,5)))
    return ud
def maal(k):   # fund, facit og rigtige på vægge, der kan ses
    r=hus(k); t=[0,0,0]; sl=0; fe=[]
    for d,l in r.items():
        x=DET[k]['dele'].get(d)
        if not x or x.get('udgaar') or x.get('stolper'): continue
        for i,s0,L,F in l:
            G=[q for q in x.get('aabninger',[]) if q[0]==i and s0-.2<q[1]+q[3]/2<s0+L+.2]
            if any(q[5]=='aaben' for q in G): continue
            p=par(F,G); t[0]+=len(F); t[1]+=len(G); t[2]+=len(p); sl+=sum((F[a][5]=='vindue')==(G[b][5]=='vindue') for a,b,_ in p); fe+=[s for *_,s in p]
    return t,sl,fe
if __name__=='__main__':
    from concurrent.futures import ThreadPoolExecutor
    ud=f'{RAA}laes'; os.makedirs(ud,exist_ok=True)
    def kør(m,L):
        n=min(8,max(1,(os.cpu_count() or 4)-2))
        with ThreadPoolExecutor(n) as ex: return [json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,m,*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,[L[i::n] for i in range(n) if L[i::n]]) for l in r.splitlines()]
    if ARG[0]=='_data':
        import pickle; R=[]
        for k in ARG[2:]:
            try: R+=data(k)
            except Exception as e: print(json.dumps([k,repr(e)[:200]]),flush=True)
        pickle.dump(R,open(ARG[1],'wb'))
    elif ARG[0] in('_hus','_maal'):
        for k in ARG[1:]:
            try: print(json.dumps([k,hus(k,ud) if ARG[0]=='_hus' else maal(k)]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    elif ARG[0]=='maal':   # huse med mindst 8 åbninger, trukket tilfældigt
        T=time.time(); noegle(); random.seed(int(ARG[2])); L=sorted(k for k,h in DET.items() if k in H and all('z' in d for d in H[k]['dele']) and sum(len(x.get('aabninger',[])) for x in h['dele'].values())>=8); L=random.sample(L,int(ARG[1])); R=kør('_maal',L); R=[r for r in R if r[1] or print('fejl',r)]
        t=np.sum([r[1][0] for r in R],0); s=sum(r[1][1] for r in R); f=[q for r in R for q in r[1][2]]; print(f'{len(R)} huse: fandt {t[2]/t[1]:.0%} af {t[1]}, {t[2]/t[0]:.0%} af {t[0]} fund er rigtige, F {2*t[2]/(t[0]+t[1]):.3f}, rigtig slags {s/t[2]:.0%}, overlap {np.mean(f):.2f}, {time.time()-T:.0f} s')
        json.dump({r[0]:r[1][0] for r in R},open(f'{ud}/maal.json','w'))
    elif ARG[0]=='kladde':   # fundene skrevet som en læsning, der skal ses efter: laes.py <by> <område> kladde <fil> <huse>. Murens farve, materialet og taget kan scriptet ikke se. De står som ?, og tjek.py klager, til de er skrevet
        F=json.load(open(f'{RAA}laes_{OMR}.json')); ud={}
        for k in ARG[2:]:
            ud[k]={'ramme':'hvid','dele':{}}
            for j in range(len(H[k]['dele'])):
                A=[]
                for i,_,_,Q in F.get(k,{}).get(str(j),[]):
                    for _,x,b,w,h,t,p in Q:
                        if b<.8 and w>1.9 and t=='glasdoer' or t=='vindue' and b<1.15 and h<1.2 and w>1.15: continue   # havemøbler, bede og hække ved jorden
                        if t=='vindue' and b<1.3 and h>1.5 and w<1.2: h+=b; b=0; t='glasdoer'   # en havedør, hvis fod er skjult
                        A.append([i,round(x,1),round(b,1),round(w,1),round(h,1),t,max(1,round(w/.95)),1])
                ud[k]['dele'][str(j)]={'mur':'?','slags':'?','tag':'?','aabninger':A}
        json.dump(ud,open(ARG[1],'w',encoding='utf8'),ensure_ascii=False,indent=1); print(len(ud),'huse i',ARG[1])
    else:
        noegle(); p=f'{RAA}laes_{OMR}.json'; F=json.load(open(p)) if os.path.exists(p) else {}; R=kør('_hus',ARG); [print('fejl',*r) for r in R if r[1] is None]; F.update({r[0]:r[1] for r in R if r[1]}); json.dump(F,open(p,'w')); [print(r[0],sum(len(w[3]) for l in r[1].values() for w in l),'åbninger') for r in R if r[1]]
