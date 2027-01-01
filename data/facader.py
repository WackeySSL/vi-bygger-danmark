# Finder facader, der står inde under taget: hvor langt inde de står, søjlerne ude ved tagkanten, og hvilke felter (plader, mur, døre) facaden er delt i.
# Kør: python facader.py <by> <område> <felt eller husnumre> --noegle <fil>     Forslagene lægges i data/raa/<by>/facader/ med et ark pr. væg.
# Se arkene igennem, og tag kun de gode med i kortet: python facader.py <by> <område> brug <hus>_<del>_<side> ...     De lægges i data/facader/<område>.json. Skygge, buske og lavere tage kan ligne en facade.
# Sådan virker det: væggen rettes op på 3-5 skråfotos, hver gang 20 cm længere inde. Dér, hvor fotoene viser det samme, står væggen. Solens stand er kendt fra fotoets klokkeslæt,
# så skyggen fra taget kan regnes ud og lysnes, før farverne læses. Uden det bliver skyggen læst som mørkt glas.
import datetime,warnings; warnings.simplefilter('ignore')
import ark as A
from ark import *
from scipy.ndimage import gaussian_filter,gaussian_filter1d,uniform_filter1d
import detaljer
CF=json.load(open(f'{HER}/byer/{BY}.json',encoding='utf8')); LATLON=CF.get('midte',(55.86,9.85)); DET=detaljer.alle(HER,[OMR]); DY=np.round(np.arange(-.6,4.01,.2),1); ST=.08; PM=25; INDE=.9   # en facade regnes for trukket ind, når den står mere end 0,9 m inde
def sol(f):   # solens højde og retning (grader fra nord) på fotoets tidspunkt
    t=datetime.datetime.fromisoformat(f['properties']['datetime'].replace('Z','+00:00')); n=t.timetuple().tm_yday+(t.hour+t.minute/60)/24; g=2*math.pi*(n-1)/365; br,ln=map(math.radians,LATLON)
    d=.006918-.399912*math.cos(g)+.070257*math.sin(g)-.006758*math.cos(2*g)+.000907*math.sin(2*g); q=229.18*(.000075+.001868*math.cos(g)-.032077*math.sin(g)-.014615*math.cos(2*g)-.040849*math.sin(2*g))
    h=math.radians((t.hour*60+t.minute+t.second/60+q+4*math.degrees(ln))/4-180); e=math.asin(math.sin(br)*math.sin(d)+math.cos(br)*math.cos(d)*math.cos(h)); return e,math.pi+math.atan2(math.sin(h),math.cos(h)*math.sin(br)-math.tan(d)*math.cos(br))
def skyggefald(v,f):   # så mange meter falder skyggen ned ad væggen for hver meter, den står inde. None: solen rammer ikke væggen
    e,a=sol(f); c=math.sin(a)*v['n'][0]+math.cos(a)*v['n'][1]; return math.tan(e)/c if c>.15 else None
def jaevn(g): m=gaussian_filter(g,7); return (g-m)/np.sqrt(gaussian_filter((g-m)**2,7)+16)
def dybde(v,kd):   # dybden for hvert stykke af væggen
    E,N=hg.til(((v['a']+v['b'])/2)[None])[0]; pc=[f['properties']['pers:perspective_center'] for f in kd]; el=float(np.median([(p[2]-v['z0'])/np.hypot(p[0]-E,p[1]-N) for p in pc])); H_=v['top']-v['z0']; C=[]; k=len(kd)
    for d in DY:
        I=np.stack([jaevn(A.ret_op(v,f,st=ST,dyb=d,ned=0,op=0,kant=0).astype(float).mean(-1)) for f in kd]); s=I.sum(0); c=(s*s-(I*I).sum(0))/(k*(k-1)); z=H_-np.arange(c.shape[0])*ST; m=(z>.35)&(z<min(2.6,v['z1']-v['z0']-.15-max(0,d)*el)); m=m if m.sum()>5 else (z>.35)&(z<.8); C.append(c[m].mean(0))
    C=uniform_filter1d(np.array(C),15,axis=1,mode='nearest'); D=C[:,0].copy(); B=[]; straf=1.2*np.minimum(1,np.abs(DY[:,None]-DY[None])*2)
    for i in range(1,C.shape[1]): q=D[None]-straf; b=q.argmax(1); B.append(b); D=q[np.arange(len(DY)),b]+C[:,i]
    j=int(D.argmax()); J=[j]
    for b in B[::-1]: j=int(b[j]); J.append(j)
    J=np.array(J[::-1]); return DY[J],float(C[J,np.arange(len(J))].mean()),el
def stykker(d):   # saml til få lige stykker
    S=[]; i=0
    while i<len(d):
        e=i
        while e+1<len(d) and abs(d[e+1]-np.median(d[i:e+1]))<.45: e+=1
        S.append([i*ST,(e+1)*ST,float(np.median(d[i:e+1]))]); i=e+1
    q=[]
    for s in S:
        if q and (s[1]-s[0]<1.3 or abs(s[2]-q[-1][2])<.35): a=q[-1]; l1,l2=a[1]-a[0],s[1]-s[0]; a[2]=a[2] if l2<1.3 else (a[2]*l1+s[2]*l2)/(l1+l2); a[1]=s[1]
        else: q.append(s)
    if len(q)>1 and q[0][1]-q[0][0]<1.3: q[1][0]=0.; q=q[1:]
    return q
graa=lambda f,k:f*(1-k)+f.mean()*k   # farver, der er læst i skygge, er usikre: gør dem mere grå
def midt(v,kd,dy,st):
    I=np.stack([A.ret_op(v,f,st=st,dyb=dy,ned=0,op=0,kant=0).astype(float) for f in kd]); return np.median(I*(np.median(I)/np.median(I,axis=(1,2,3),keepdims=True)),0)
def soejler(v,kd,H_):   # smalle lyse streger i tagkantens plan med nogenlunde ens afstand
    g=midt(v,kd,0,.05).mean(-1); z=H_-np.arange(g.shape[0])*.05; r=g[(z>1)&(z<v['z1']-v['z0']-.5)]
    if len(r)<8: return []
    t=np.percentile(r-np.maximum(np.roll(r,5,1),np.roll(r,-5,1)),25,axis=0); S=[]
    for i in np.argsort(-t):
        if t[i]>6 and 6<i<r.shape[1]-4 and all(abs(i*.05-s)>1. for s in S): S.append(round(float(i*.05),2))
    S.sort(); a=np.diff(S); return S if len(S)>2 and np.mean(np.abs(a-np.median(a))<.25*np.median(a))>.6 else []
def klip_op(Q,mn,straf):   # del en række i stykker, så hvert stykke er ens
    n=len(Q); c1=np.cumsum(np.r_[np.zeros((1,Q.shape[1])),Q],0); c2=np.r_[0,np.cumsum((Q**2).sum(1))]; B=np.full(n+1,1e18); B[0]=-straf; F=np.zeros(n+1,int)
    for e in range(mn,n+1): s=np.arange(0,e-mn+1); k=B[s]+straf+c2[e]-c2[s]-((c1[e]-c1[s])**2).sum(1)/(e-s); j=int(k.argmin()); B[e]=k[j]; F[e]=s[j]
    u=[n]
    while u[-1]>0: u.append(int(F[u[-1]]))
    return u[::-1]
def blik(v,f):   # så mange meter flytter et punkt sig til siden og ned for hver meter, det ligger længere inde, set fra fotoets kamera
    pc=f['properties']['pers:perspective_center']; q=hg.fra(np.array([pc[:2]],float))[0]; u=(v['b']-v['a'])/v['L']; r=np.r_[(v['a']+v['b'])/2-q,v['z0']+1.5-pc[2]]; c=-(r[:2]@v['n']); return float(r[:2]@u)/c,float(-r[2])/c
def tagkant(v):   # højden af tagkanten over jorden: på den høje side af et ensidigt tag er det toppen
    hoej=H[v['hus']]['dele'][v['del_']]['t']=='ensidig' and v['kant']==2; return v['top']-v['z0']-.35 if hoej else v['z1']-v['z0']+.05
def groen(a): return (a[...,1]>a[...,0]*1.045)&(a[...,1]>a[...,2]*1.07)
def laes(v,kd,flad=False):   # læs facaden på fotoene: dybde, søjler, skygge og felter
    K0=tagkant(v); H_=v['top']-v['z0']; n=int(v['L']*PM); u=(v['b']-v['a'])/v['L']
    if flad: SK=[[0.,v['L'],0.]]; en=0.; el=np.median([blik(v,f)[1] for f in kd]); SO=[]
    else:
        d,en,el=dybde(v,kd); SK=stykker(d); SO=soejler(v,kd,H_)
        if sum(b-a for a,b,q in SK if q>=INDE)<max(2.,.15*v['L']): return 'ikke trukket ind'
        if max(q for _,_,q in SK)>3.6: return 'for langt inde'
    I=[midt(v,kd,q,1/PM) for _,_,q in SK]; hh=min(i.shape[0] for i in I); W=np.zeros((hh,n,3)); dyb=np.zeros(n)
    for i,(a,b,q) in enumerate(SK): x0,x1=int(a*PM),min(n,int(b*PM) if i<len(SK)-1 else n); W[:,x0:x1]=I[i][:hh,x0:x1]; dyb[x0:x1]=q
    for s in SO:   # søjlen står foran facaden: brug det, der er ved siden af
        c=int(s*PM); w=5; l,r=W[:,max(0,c-w-2)].copy(),W[:,min(n-1,c+w+2)].copy(); W[:,max(0,c-w):c]=l[:,None]; W[:,c:min(n,c+w+1)]=r[:,None]
    Z=H_-(np.arange(hh)+.5)/PM; kant=K0-np.maximum(0,dyb)*el; fald=skyggefald(v,kd[0]); E=None; lk=1.
    if fald and fald<4 and not flad:   # skyggens kant: ét tal for hele væggen, E - fald x dybde
        g=np.log(W.mean(-1)+8); bd=(0,None)
        for e in np.arange(K0-1.1,K0+.15,.05):
            r=((H_-e+fald*dyb)*PM).astype(int); ok=(r>14)&(r<hh-14)
            if ok.sum()<.3*n: continue
            x=np.flatnonzero(ok); q=float(np.median(np.stack([g[r[x]+o,x]-g[r[x]-o,x] for o in range(4,12,2)]).mean(0)))
            if q>bd[0]: bd=(q,e)
        if bd[0]>.2: E,lk=float(bd[1]),max(.45,math.exp(-bd[0]))
    R=W/(.6 if fald is None else 1)
    if E is not None: R=W*(1+np.clip((Z[:,None]-(E-fald*dyb)[None])/.12+.5,0,1)[...,None]*(1/lk-1)*np.array([1.,1.05,.98]))
    FE=[]; set_=busk=0.; jo=0.; GR=groen(W)
    for a,b,q in SK:
        x0,x1=int(a*PM),min(n,int(round(b*PM))); jo=max(hoejde(*(v['a']+u*t-v['n']*q)) for t in(a+.3,(a+b)/2,b-.3))-v['z0']; lo=max(.15,jo+.3); hi=float(kant[x0:x1].min())-.12; B=x1-x0
        if not flad:   # taget når længere ned over billedet end beregnet, når udhænget er stort: følg tagets farve nedad
            ov=(Z>hi+.35)&(Z<hi+1.2); rk=lambda a,c:np.median(W[(Z>a)&(Z<c)][:,x0:x1],(0,1))
            if ov.sum()>5:
                tf=np.median(W[ov][:,x0:x1],(0,1)); h0=hi
                while hi>lo+.5 and h0-hi<1. and np.abs(rk(hi-.08,hi)-tf).mean()<14: hi-=.04
                if hi<h0: hi-=.12
        set_+=B*max(0,min(1,(hi-lo)/1.2)) ; straf=9000
        if hi-lo<.5: FE.append([round(a,2),round(b,2),0.,round(H_,2),round(q,1),None]); continue
        if E is not None:
            if E-fald*q-.15>lo+.9: hi=min(hi,E-fald*q-.15)
            else: straf=40000
        m=(Z>lo)&(Z<hi); Q=R[m][:,x0:x1].copy(); z=Z[m]; gr=GR[m][:,x0:x1]; busk+=B*gr.mean()
        if gr.any() and not gr.all():   # en busk foran væggen: brug væggens egen farve
            f=np.median(Q[~gr],0); Q[gr]=f
        X=Q[::2].transpose(1,0,2).reshape(B,-1)/np.sqrt(max(1,len(z)/2)); sn=klip_op(X,min(B,int(.55*PM)),straf)
        for c0,c1 in zip(sn,sn[1:]):
            y=np.median(Q[:,c0+2:max(c0+3,c1-2)],1); zs=klip_op(y,min(len(z),int(.4*PM)),straf)
            for t0,t1 in zip(zs,zs[1:]):
                k=graa(np.median(y[t0:t1],0),.6 if straf>2e4 else 0); p=Q[t0:t1,c0+2:c1-2].mean(-1); FE.append([round((x0+c0)/PM,2),round((x0+c1)/PM,2),0. if t1==len(z) else round(float(z[t1]),2),round(H_,2) if t0==0 else round(float(z[t0]),2),round(q,1),[int(o) for o in k],p])
    jf=np.median(W[(Z>-.1)&(Z<max(.25,jo+.1))],(0,1))   # jordens farve
    for i,q in enumerate(FE):   # en lav stribe nederst er jorden foran væggen: feltet over den går helt ned
        if q[2]==0 and (q[3]<max(.85,jo+.45) or q[3]<1.35 and q[5] and np.abs(np.array(q[5])-jf).mean()<20) and i and FE[i-1][0]==q[0] and FE[i-1][5]: FE[i-1][2]=0.; q[3]=0.
    FE=[q for q in FE if q[3]>0]; i=1
    while i<len(FE):   # naboer med samme farve og højde er ét felt
        p,q=FE[i-1],FE[i]
        if p[1]==q[0] and p[4]==q[4] and p[5] and q[5] and p[2]==q[2] and p[3]==q[3] and np.abs(np.array(p[5])-q[5]).max()<13: l=[p[1]-p[0],q[1]-q[0]]; p[5]=[round((a*l[0]+b*l[1])/sum(l)) for a,b in zip(p[5],q[5])]; p[1]=q[1]; p[6]=np.concatenate([p[6],q[6]],1) if p[6].shape[0]==q[6].shape[0] else p[6]; FE.pop(i)
        else: i+=1
    syn=[q for q in FE if q[5]]
    if not syn: return 'taget dækker'
    al=sorted((sum(q[5])/3,(q[1]-q[0])*(min(q[3],K0)-q[2])) for q in syn); t=0; halv=sum(a for _,a in al)/2
    for l,a in al:
        t+=a
        if t>=halv: break
    fa=[int(np.median([q[5][c] for q in syn if abs(sum(q[5])/3-l)<15])) for c in range(3)]; FE=[[*q[:5],q[5] or fa,*q[6:]] for q in FE]
    return dict(SK=SK,SO=SO,en=en,E=E,fald=fald,lk=lk,FE=FE,fa=fa,el=float(el),K0=K0,H_=H_,jo=jo,W=W,R=R,lys=l,set=set_/n,busk=busk/n)
def glas(M):   # hvilke felter er vinduer: mørke og uden kulør, eller mørke ruder med lyse sprosser imellem. Kanterne rettes ind efter hinanden
    G=[]
    for q in M['FE']:
        p=q[6] if len(q)>6 else None; w,hj=q[1]-q[0],min(q[3],M['K0'])-q[2]; f=q[5]; kul=(max(f)-min(f))/max(1,max(f)); q[:]=q[:6]
        if p is None or p.size<40 or not .65<w<4.2 or hj<.45: continue
        moerk=float((p<.72*M['lys']).mean()); lys_=float((p>1.08*M['lys']).mean())
        if kul<.2 and (sum(f)/3<.72*M['lys'] or moerk>.3 and lys_>.12):
            r=p.mean(0); r=r-gaussian_filter1d(r,8); nx=1+sum(1 for i in range(6,len(r)-6) if r[i]==r[i-5:i+6].max() and r[i]>7); q.append([min(4,max(1,nx if nx>1 else round(w/1.3))),1 if hj<1.5 else 2]); G.append(q)
    for a in(2,3):   # samme over- og underkant
        for q in sorted(G,key=lambda q:q[a]):
            k=[g[a] for g in G if abs(g[a]-q[a])<.22]; q.append(float(np.median(k)))
        for q in G: gl=q[a]; ny=round(q.pop(),2); q[a]=ny; [o.__setitem__(5-a,ny) for o in M['FE'] if o is not q and o[0]==q[0] and abs(o[5-a]-gl)<.02]
    return len(G)
def gaet(v,f,M,S_,Z_,foto_):   # sådan burde væggen se ud på fotoet f, når facaden er rigtig
    tx,el=blik(v,f); n=int(v['L']*PM); hh=int(M['H_']*PM)+1; T=np.zeros((hh,n,3))
    for q in M['FE']: T[int(q[2]*PM):int(q[3]*PM)+1,int(q[0]*PM):int(q[1]*PM)+1]=q[5]
    fald=skyggefald(v,f); ud=np.zeros(S_.shape+(3,)); fri=np.ones(S_.shape,bool); jord_=np.zeros(S_.shape,bool)
    for a,b,d in sorted(M['SK'],key=lambda s:s[2]):
        x,z=S_+tx*d,Z_-el*d; m=fri&(x>=(a if a>.1 else -9))&(x<(b if b<v['L']-.1 else 1e9)); k=T[(z[m]*PM).clip(0,hh-1).astype(int),(x[m]*PM).clip(0,n-1).astype(int)]
        k=k*(.6 if fald is None else np.where(z[m]>M['E']-fald*d,M['lk'],1)[:,None] if M['E'] is not None else 1); ud[m]=k; jord_[m]=z[m]<M['jo']+.1; fri&=~m
    if fri.any(): ud[fri]=np.median(ud[~fri],0)
    r=np.median(foto_.mean(-1)[~jord_])/max(1,np.median(ud.mean(-1)[~jord_])) if (~jord_).any() else 1; ud*=r
    if jord_.any(): ud[jord_]=np.median(foto_[jord_],0)
    for s in M['SO']: ud[np.abs(S_-s)<.09]=np.percentile(foto_,92,axis=(0,1))
    return ud
def proev(v,f,M,M0,aab):   # fejlen på et foto, scriptet ikke har læst: det gamle hus, den samme facade uden dybde, og den nye
    st=.06; a=A.ret_op(v,f,st=st,dyb=0,ned=0,op=0,kant=0).astype(float); z=v['top']-v['z0']-(np.arange(a.shape[0])+.5)*st; r=(z>max(.2,M['jo']+.1))&(z<M['K0']-.15); a=a[r]; S_,Z_=np.meshgrid((np.arange(a.shape[1])+.5)*st,z[r]); g=np.zeros_like(a)+np.median(a,(0,1)); m=np.zeros(S_.shape,bool)
    for q in aab: m|=(S_>q[1]-v['s0'])&(S_<q[1]-v['s0']+q[3])&(Z_>q[2])&(Z_<q[2]+q[4])
    if m.any(): g[m]=np.median(a[m],0)
    b=gaet(v,f,M,S_,Z_,a); c=gaet(v,f,M0,S_,Z_,a) if M0 else g; bl=lambda q:np.stack([gaussian_filter(q[...,i],1.5) for i in range(3)],-1); k=~groen(bl(a)); k=k if k.mean()>.2 else k|True; x=bl(a)
    def ens(q):   # hvor godt mønstret passer (0 til 1), med plads til 20 cm skævhed
        q=bl(q); u=[]
        for i in(-3,0,3):
            for j in(-3,0,3): w=np.roll(q,(i,j),(0,1))[3:-3,3:-3][k[3:-3,3:-3]]; y=x[3:-3,3:-3][k[3:-3,3:-3]]; w=w-w.mean(0); y=y-y.mean(0); u.append(float((w*y).sum()/np.sqrt((w*w).sum()*(y*y).sum()+1)))
        return max(u)
    return ens(g),ens(c),ens(b),(a,g,b)
def vaeg(v,billede=None,let=False):   # let: en anden væg på samme del er sikker, så kravene er mindre
    kd=[f for _,f in A.kandidater(v,9) if A.aabent(v,f)>=.75][:6]
    if len(kd)<4: return 'for få fotos'
    t=[blik(v,f)[0] for f in kd]; alle_=kd[:]; pr=kd.pop(max(range(1,len(kd)),key=lambda i:abs(t[i]-np.mean(t[:i]+t[i+1:])))); M=laes(v,kd)   # ét foto gemmes til prøven
    if isinstance(M,str): return M
    if M['set']<.55: return 'taget dækker'
    if M['busk']>.2: return 'buske foran'
    M0=laes(v,kd,True); M0=None if isinstance(M0,str) else M0; aab=[q for q in DET.get(v['hus'],{}).get('dele',{}).get(str(v['del_']),{}).get('aabninger',[]) if q[0]==v['kant']]
    if any(q[5]=='aaben' for q in aab): return 'åben carport'
    ng=glas(M); M0 and glas(M0); e0,e1,e2,bi=proev(v,pr,M,M0,aab); bedre=e2-e0; dy=e2-e1
    ok=M['en']>=.45 and e2>.5 and bedre>.12 and dy>(-.15 if M['E'] is not None or len(M['SO'])>2 else .05)   # uden søjler eller skygge skal dybden selv vise, at den er rigtig
    if ok:   # bestået: læs facaden igen med alle fotos
        M2=laes(v,alle_)
        if not isinstance(M2,str): glas(M2); M=M2
    if billede:
        o=lambda a:Image.fromarray((a*(190/np.percentile(a,90))).clip(0,255).astype(np.uint8)); B=max(260,int(v['L']*50)); pl=[(t,o(a).resize((int(v['L']*50),max(8,round(a.shape[0]/a.shape[1]*v['L']*50))),Image.LANCZOS)) for t,a in(('facaden i den fundne dybde',M['W']),('skyggen lysnet',M['R']),('foto til prøven',bi[0]),('det gamle hus',bi[1]),('scriptets gæt',bi[2]))]; hf=int(M['H_']*50); g=Image.new('RGB',(B,sum(i.height+18 for _,i in pl)+hf+18),'#333'); t=ImageDraw.Draw(g); y=0
        for s,i in pl: t.text((2,y),tekst(s),fill='white',font=FT); g.paste(i,(0,y+18)); y+=i.height+18
        t.text((2,y),f"felter  ligner {e2:.2f} (før {e0:.2f}, uden dybde {e1:.2f})  enig {M['en']:.2f} {'JA' if ok else 'nej'}",fill='yellow',font=FT); y+=18
        for q in M['FE']: t.rectangle((q[0]*50,y+(M['H_']-q[3])*50,q[1]*50,y+(M['H_']-q[2])*50),fill=tuple(q[5]),outline='#111'); len(q)>6 and t.line((q[0]*50,y+(M['H_']-q[3])*50,q[1]*50,y+(M['H_']-q[2])*50),fill='#00e0ff')
        for i in range(0,int(v['L'])+1,2): t.text((i*50,y+hf-16),str(i),fill='red',font=FT)
        g.save(billede,quality=88)
    return dict(ok=bool(ok),ligner=round(e2,2),foer=round(e0,2),flad=round(e1,2),stykker=[[round(a,2),round(b,2),round(q,1)] for a,b,q in M['SK']],soejler=M['SO'],enig=round(M['en'],2),skygge=[round(M['E'],2),round(M['fald'],2),round(M['lk'],2)] if M['E'] is not None else None,hoejde=round(M['H_'],2),jord=round(M['jo'],2),ned=round(M['el'],2),farve=M['fa'],skygge_helt=M['fald'] is None,felter=M['FE'])
NEJ=[]   # vægge, der ikke kunne læses, og hvorfor
def hus(k,mappe=None):
    ud={}; L=[]
    for v in A.vaegge(k,6.):
        b=A.bedste(v)
        v['hus']=k
        if b and b[0][0]>=.45: L.append(v)
    for let in(False,True):
        for v in L:
            d,i=str(v['del_']),str(v['kant'])
            if let and (not any(w['ok'] for l in ud.get(d,{}).values() for w in l) or any(abs(w['s0']-v['s0'])<.1 for w in ud[d].get(i,[]))): continue
            r=vaeg(v,mappe and f"{mappe}/{k}_{d}_{i}_{round(v['s0'])}.jpg",let)
            if isinstance(r,str): NEJ.append([f"{k}_{d}_{i}",r]); continue
            if r: ud.setdefault(d,{}).setdefault(i,[]).append({'s0':round(v['s0'],2),'L':round(v['L'],2),**r})
    return ud
if __name__=='__main__':
    ud=f'{RAA}facader'; os.makedirs(ud,exist_ok=True)
    if ARG[0]=='del':
        for k in ARG[1:]:
            NEJ.clear()
            try: r=hus(k,ud); print(json.dumps([k,r,NEJ]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    elif ARG[0]=='brug':
        os.makedirs(f'{HER}/facader',exist_ok=True); p=f'{HER}/facader/{OMR}.json'; F=json.load(open(p)) if os.path.exists(p) else {}; R=json.load(open(f'{ud}/{OMR}_forslag.json'))
        for a in ARG[1:]: k,d,i=a.split('_')[:3]; F.setdefault(k,{}).setdefault(d,{})[i]=R[k][d][i]
        json.dump(dict(sorted(F.items())),open(p,'w'),separators=(',',':')); print(len(ARG)-1,'facader lagt ind')
    else:
        T=time.time(); huse=[k for a in ARG for k in ([a] if a[0]=='g' else A.i_felt(a))]; noegle(); n=max(1,min(5,(os.cpu_count() or 4)//2)); B=[huse[i::n] for i in range(n) if huse[i::n]]
        with ThreadPoolExecutor(n) as ex: R=[json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,'del',*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,B) for l in r.splitlines()]
        p=f'{ud}/{OMR}_forslag.json'; F=json.load(open(p)) if os.path.exists(p) else {}
        for r in R:
            if r[1] is None: print('  kunne ikke læses:',*r[::2])
            elif r[1]: F[r[0]]=r[1]
            else: F.pop(r[0],None)
        json.dump(dict(sorted(F.items())),open(p,'w'),separators=(',',':')); from collections import Counter; W_=[(k,d,i,w) for k,x,*_ in R if x for d,q in x.items() for i,l in q.items() for w in l]; print(dict(Counter(n[1] for r in R if r[1] is not None for n in r[2]))); [print(f'{k}_{d}_{i}',round(w['L'],1),'m  ligner',w['ligner'],'før',w['foer'],'uden dybde',w['flad'],'enig',w['enig'],'søjler',len(w['soejler']),'skygge' if w['skygge'] else '','JA' if w['ok'] else 'nej') for k,d,i,w in sorted(W_,key=lambda t:-t[3]['ligner'])]; print(len(R),'huse,',sum(w['ok'] for *_,w in W_),'facader bestod prøven,',round(time.time()-T),'s')
