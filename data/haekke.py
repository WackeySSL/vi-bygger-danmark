# Finder hække, buske og træer i et felt ud fra højdekortet. En hæk er grøn, mellem 0,65 og 4,4 meter høj, smal og lige. Først ledes der langs skellene, så efter resten.
# Kør: python haekke.py <by> <område> <felt>     Resultat: data/felter/<område>/<felt>.json og et billede at kontrollere efter i data/raa/<by>/felter/
# "graes" er steder, hvor kortet siger vej eller fortov, men fotoet viser græs.
# I filen er en hæk [farve,bredde,højde,x1,y1,x2,y2] og en plante [x,y,højde,radius,farve,art]. Alt er i meter fra byens midte.
import sys,os,json,gzip,time,math,numpy as np
from PIL import Image,ImageDraw
from scipy import ndimage as nd
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,linemerge
from shapely import contains_xy
from contourpy import contour_generator
HER=os.path.dirname(os.path.abspath(__file__))
def udtynd(m):   # tynder en flade ud til en streg på ét punkt (Zhang-Suen)
    a=np.pad(m.astype(np.uint8),1)
    while True:
        v=0
        for t in(0,1):
            p=[np.roll(a,d,(0,1)) for d in((-1,0),(-1,1),(0,1),(1,1),(1,0),(1,-1),(0,-1),(-1,-1))]; n=sum(p); s=sum(((p[i]==0)&(p[(i+1)%8]==1)).astype(int) for i in range(8)); c=(p[0]*p[2]*p[4]==0)&(p[2]*p[4]*p[6]==0) if t==0 else (p[0]*p[2]*p[6]==0)&(p[0]*p[4]*p[6]==0); f=(a==1)&(n>=2)&(n<=6)&(s==1)&c; v+=f.sum(); a[f]=0
        if not v: return a[1:-1,1:-1].astype(bool)
def loeb(v,luk,mn):   # sammenhængende stykker; huller op til luk lukkes, stykker under mn droppes
    i=np.flatnonzero(np.diff(np.r_[0,v.astype(int),0])); R=[list(q) for q in zip(i[::2],i[1::2])]; ud=[]
    for a,b in R:
        if ud and a-ud[-1][1]<=luk: ud[-1][1]=b
        else: ud.append([a,b])
    return [q for q in ud if q[1]-q[0]>=mn]
def rette(L,tol=.35):   # linjer -> rette stykker
    ud=[]
    for l in L:
        c=np.array(l.simplify(tol).coords); ud+=[(c[i],c[i+1]) for i in range(len(c)-1)]
    return [(a,b) for a,b in ud if np.hypot(*(b-a))>.8]
def find(H,gr,hm,x,y,skel,hus,vej=None,st=.25):
    Hs=nd.median_filter(H,5); m=(Hs>.65)&(Hs<4.4)&gr&~hm; tr=(Hs>=4.2)&gr&~hm; m=nd.binary_opening(nd.binary_closing(m,iterations=2)&~hm); fri=m|tr; S=lambda A,p,o=1:nd.map_coordinates(A.astype(np.float32),[(p[...,1]-y[0])/st,(p[...,0]-x[0])/st],order=o,mode='constant'); ud=[]; brugt=np.zeros(m.shape,bool); X,Y=np.meshgrid(x,y)
    def proev(a,b,ud_=2.,forl=1.2):
        L=np.hypot(*(b-a)); u=(b-a)/L; n=np.array([-u[1],u[0]]); s=np.arange(-forl,L+forl,.25); o=np.arange(-ud_-1.5,ud_+1.51,.125); G=a+u*s[:,None,None]+n*o[None,:,None]; F=S(m,G)>.5; T=S(tr,G)>.5; W=S(Hs,G); best=None
        def baand(k0,k1):   # bedste midte for et stykke
            f=(F|T)[k0:k1].mean(0); c=nd.uniform_filter1d(f,7,mode='constant')-.25*np.abs(o)/ud_; c[np.abs(o)>ud_]=-1; return int(c.argmax())
        k=baand(0,len(s)); pr=(F|T)[:,max(0,k-3):k+4].mean(1)>.6; R=loeb(pr,5,9)
        for p,q in R:
            if F[p:q,max(0,k-2):k+3].mean()<.35: continue   # kun træer
            kk=baand(p,q); br=[]
            for i in range(p,q):
                if not F[i,kk]: continue
                l=kk; 
                while l>0 and F[i,l-1]: l-=1
                h=kk
                while h<len(o)-1 and F[i,h+1]: h+=1
                br.append((o[l],o[h]))
            if len(br)<6: continue
            br=np.array(br); l,h=np.percentile(br[:,0],60),np.percentile(br[:,1],40); 
            if h-l<.5: continue
            if h-l>2.6:   # vokset sammen med buske: hold hækken ved linjen
                c=np.clip(o[kk],l+.8,h-.8); l,h=c-.8,c+.8
            c=(l+h)/2; w=float(np.clip(h-l,.7,2.4)); hv=W[p:q,max(0,int(np.abs(o-c).argmin())-2):int(np.abs(o-c).argmin())+3]; hh=np.percentile(np.where(hv<4.4,hv,np.nan)[np.isfinite(np.where(hv<4.4,hv,np.nan))],70) if (hv<4.4).any() else 1.8
            ud.append(dict(a=a+u*s[p]+n*c,b=a+u*s[q-1]+n*c,w=w,h=float(np.clip(hh,.8,3.6)),kilde='skel' if forl else 'fri'))
    for a,b in sorted(skel,key=lambda t:-np.hypot(*(t[1]-t[0]))):
        if np.hypot(*(b-a))<2.5: continue
        n0=len(ud); proev(a,b)
        for e in ud[n0:][:]:   # allerede dækket af en anden linje?
            l=LineString([e['a'],e['b']]); d=l.buffer(.6)
            if any(LineString([f['a'],f['b']]).buffer(max(.6,f['w']/2)).intersection(l).length>.6*l.length for f in ud[:n0]): ud[:]=[g for g in ud if g is not e]
    lag=lambda U:unary_union([LineString([e['a'],e['b']]).buffer(e['w']/2+.35,cap_style='square') for e in U]) if U else Point(0,0).buffer(.01)
    rest=m&~contains_xy(lag(ud),X,Y); rest=nd.binary_opening(rest,iterations=1); lb,n=nd.label(rest,np.ones((3,3)))
    dt=nd.distance_transform_edt(rest)*st
    for i,sl in enumerate(nd.find_objects(lb),1):
        q=lb[sl]==i
        if q.sum()*st*st<2.2: continue
        q=np.pad(q,2); sk=udtynd(q); jj,ii=np.nonzero(sk)
        if len(ii)*st<3: continue
        p0=(x[0]+(sl[1].start-2)*st,y[0]+(sl[0].start-2)*st); PK={(a,b) for a,b in zip(ii,jj)}; E=[]
        for a,b in PK:
            for d in((1,0),(0,1)): 
                if (a+d[0],b+d[1]) in PK: E.append(((a,b),(a+d[0],b+d[1])))
            for d in((1,1),(-1,1)):
                if (a+d[0],b+d[1]) in PK and (a+d[0],b) not in PK and (a,b+d[1]) not in PK: E.append(((a,b),(a+d[0],b+d[1])))
        if not E: continue
        M=linemerge([LineString([(p0[0]+a*st,p0[1]+b*st) for a,b in e]) for e in E]); M=[M] if M.geom_type=='LineString' else list(M.geoms)
        for a,b in rette([l for l in M if l.length>2.5],.45):
            k=np.linspace(0,1,12)[:,None]; bw=2*np.median(S(dt,a+(b-a)*k)); L=np.hypot(*(b-a))
            if L<2.8 or bw>2.4 or L<2.2*bw: continue
            n0=len(ud); proev(a,b,.4,0.)
    n1=[e for e in ud if e['kilde']=='skel']   # løse stykker klods op ad en anden hæk er den samme hæk
    for e in [e for e in ud if e['kilde']=='fri']:
        l=LineString([e['a'],e['b']]); g=np.array([e['a']+(e['b']-e['a'])*t for t in np.linspace(0,1,9)]); nt=(nd.map_coordinates(nd.binary_dilation(tr,iterations=6).astype(np.float32),[(g[:,1]-y[0])/st,(g[:,0]-x[0])/st],order=0)>.5).mean()
        if l.length>3.8 and nt<.4 and not any(LineString([f['a'],f['b']]).buffer(f['w']/2+1.1).intersection(l).length>.5*l.length for f in n1): n1.append(e)
    ud=n1
    # hjørner: ender, der næsten rører en anden hæk, forlænges til den
    ud=[e for e in ud if np.hypot(*(e['b']-e['a']))>.3]
    for r_ in range(2):
        for e in ud:
            for k,v in(('a','b'),('b','a')):
                p,q=e[k],e[v]
                if np.hypot(*(p-q))<.01: continue
                u=(p-q)/np.hypot(*(p-q)); bed=None
                for f in ud:
                    if f is e: continue
                    fu=(f['b']-f['a']); fl=max(.01,np.hypot(*fu)); fu=fu/fl; kr=u[0]*fu[1]-u[1]*fu[0]
                    if abs(kr)<.35: continue
                    d=f['a']-p; t=(d[0]*fu[1]-d[1]*fu[0])/kr; s=(d[0]*u[1]-d[1]*u[0])/kr
                    if -1.6<t<1.8 and -1.3<s<fl+1.3 and (bed is None or abs(t)<abs(bed)): bed=t
                if bed is not None: e[k]=p+u*bed
    ud=[e for e in ud if np.hypot(*(e['b']-e['a']))>1.6]
    HB=unary_union(hus).buffer(1.2) if len(hus) else Point(0,0).buffer(.01); ud=[e for e in ud if e['kilde']=='skel' or LineString([e['a'],e['b']]).intersection(HB).length<.6*np.hypot(*(e['b']-e['a']))]   # kanten af et tag er ikke en hæk
    H_=unary_union([h for h in hus]).buffer(.15) if len(hus) else None; ny=[]   # aldrig gennem huse eller kørebane
    for e in ud:
        l=LineString([e['a'],e['b']]); g=l.difference(H_) if H_ else l
        if vej is not None: g=g.difference(vej)
        for c in(getattr(g,'geoms',[g])):
            if c.length>1.6: c=np.array(c.coords); ny.append({**e,'a':c[0],'b':c[-1]})
    rest=m&~contains_xy(lag(ny),X,Y); rest=nd.binary_opening(rest,iterations=2); lb,n=nd.label(rest); bu=[]
    d2=nd.distance_transform_edt(rest); 
    while True:   # buske: største runde plet først
        k=d2.argmax(); j,i=np.unravel_index(k,d2.shape); r=d2[j,i]*st
        if r<.45: break
        r=min(r,2.2); bu.append((float(x[i]),float(y[j]),float(Hs[j,i]),float(r*1.12))); d2[(X-x[i])**2+(Y-y[j])**2<(r*1.55)**2]=0
    T_=np.where(tr,nd.gaussian_filter(np.minimum(Hs,14),2),0); td=[]; lt,n=nd.label(nd.binary_opening(tr,iterations=2)); dt=nd.distance_transform_edt(nd.binary_closing(tr,iterations=3))
    while True:
        j,i=np.unravel_index(dt.argmax(),dt.shape); r=dt[j,i]*st
        if r<1.1: break
        r=min(r,4.5); td.append((float(x[i]),float(y[j]),float(np.percentile(Hs[max(0,j-3):j+4,max(0,i-3):i+4],70)),float(r*1.15))); dt[(X-x[i])**2+(Y-y[j])**2<(r*1.5)**2]=0
    return ny,bu,td
flade=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0)
HAEK=['#495a3a','#5d7435','#5f6b41','#7e8e4a','#4a3a34']; PLANTE=['#4d6138','#66803f','#7d9150','#3b4a34','#5a3a3c']   # bruges kun, hvis området ikke har målte farver endnu
def farver(om):   # de farver, området allerede har til hække og planter
    F=om.get('farver',[]); h=[F[i] for i in sorted({q[0] for q in om.get('haekke',[])})]; p=[F[i] for i in sorted({q[4] for q in om.get('traeer',[])})]; return h or HAEK,p or PLANTE
def main(by,omr,navn):
    T=time.time(); RAA=f'{HER}/raa/{by}/'; r=np.load(RAA+f'felter/{omr}_{navn}.npz'); H,O,x,y=r['H'],r['O'].astype(float),r['x'],r['y']; X,Y=np.meshgrid(x,y); st=x[1]-x[0]; bb=box(x[0],y[0],x[-1],y[-1]); kn=12.; kasse=box(x[0]+kn-st/2,y[0]+kn-st/2,x[-1]-kn+st/2,y[-1]-kn+st/2)
    G=json.load(gzip.open(RAA+'geo.json.gz','rt')); hus=[Polygon(b['r'][0]).buffer(0) for b in json.load(open(RAA+f'bygninger_{omr}.json'))['huse']]; hus=[h for h in hus if h.intersects(bb)]; hm=contains_xy(unary_union(hus).buffer(.4),X,Y) if hus else np.zeros(X.shape,bool)
    nv=(O[...,3]-O[...,0])/(O[...,3]+O[...,0]+1); gr=nd.uniform_filter(nv,3)>.04; sk=[]   # planter kaster meget infrarødt lys tilbage
    for q in G['skel']+G['vejskel']:
        p=np.array(q,float).reshape(-1,2)
        if len(p)>1 and p[:,0].max()>x[0]-2 and p[:,0].min()<x[-1]+2 and p[:,1].max()>y[0]-2 and p[:,1].min()<y[-1]+2: sk.append(LineString(p))
    M=linemerge(unary_union(sk)) if sk else LineString(); sk=rette([M] if M.geom_type=='LineString' and not M.is_empty else list(getattr(M,'geoms',[])),.25)
    p=f'{HER}/jord/{omr}.json.gz'; om=json.load(gzip.open(p)) if os.path.exists(p) else {}; vej=unary_union([g for k in('asfalt','fortov','sti') for g in map(flade,om.get('vejnet',{}).get(k,[])) if g.intersects(bb)]); hk,bu,tr=find(H,gr,hm,x,y,sk,hus,vej.buffer(-.4))
    # græs på det, kortet kalder kørebane og fortov: statens kant følger nogle steder skellet og ikke kantstenen
    vn=unary_union([g for k in('asfalt','fortov') for g in map(flade,om.get('vejnet',{}).get(k,[])) if g.intersects(bb)]); vm=contains_xy(vn,X,Y); lyst=O[...,:3].mean(-1); groen=(2*O[...,1].astype(np.float32)-O[...,0]-O[...,2])/np.maximum(O[...,:3].sum(-1,dtype=np.float32),1); gm=nd.gaussian_filter(((nv>-.055)&(nd.median_filter(H,5)<.9)&(lyst>85)&(groen>0)).astype(np.float32),1.5)>.5; gm=nd.binary_opening(gm&vm,iterations=3); gm=nd.binary_opening(nd.binary_closing(np.pad(gm,9),iterations=8)[9:-9,9:-9]&vm,iterations=3); gs=[]   # tørt græs kaster mindre infrarødt lys, men altid mere end asfalt. Skygger på vejen gør det også, men de er mørke og ikke grønne
    def aegte(q): i=contains_xy(q,X,Y); k=contains_xy(q.buffer(1.5),X,Y)&~i; return i.any() and lyst[i].mean()>95 and groen[i].mean()>.03 and (H[k]>1.5).mean()<.5
    for l in contour_generator(x,y,nd.gaussian_filter(gm.astype(np.float32),1.2)).lines(.45) if gm.any() else []:
        g=Polygon(l).buffer(0).buffer(.25).simplify(.2).intersection(kasse) if len(l)>4 else Polygon()
        gs+=[np.round(np.array(q.exterior.coords)[:-1],2).ravel().tolist() for q in getattr(g,'geoms',[g]) if q.geom_type=='Polygon' and q.area>7 and aegte(q)]
    FH,FP=farver(om); hx=lambda L:np.array([[int(f[i:i+2],16) for i in(1,3,5)] for f in L],float)
    def maal(px,py,r_): i,j=np.meshgrid(np.arange(-r_,r_+.1,st),np.arange(-r_,r_+.1,st)); a=np.clip(((px+i-x[0])/st).round().astype(int),0,len(x)-1).ravel(); b=np.clip(((py+j-y[0])/st).round().astype(int),0,len(y)-1).ravel(); return np.median(O[b,a,:3],0)
    def vaelg(C,F):   # den nærmeste af områdets farver. Lyset er forskelligt fra foto til foto, så lysstyrken måles i forhold til resten af feltet
        P=hx(F); C=np.array(C).reshape(-1,3); ly=np.median(P.mean(1))/max(1,np.median(C.mean(1))) if len(C) else 1; ud=[]
        for c in C: ok=(P[:,0]>P[:,1]*1.1)==(c[0]>c[1]*1.1); ud.append(int((np.abs(P/P.sum(1,keepdims=True)-c/max(1,c.sum())).sum(1)*300+np.abs(P.mean(1)-c.mean()*ly)*.6+(~ok)*500*ok.any()).argmin()))   # kun rødbladede planter må blive røde
        return ud
    hs=[]
    for e in hk:
        c=LineString([e['a'],e['b']]).intersection(kasse)
        if c.geom_type=='LineString' and c.length>1.5 and np.isfinite(c.length): hs.append((c,e))
    fh=vaelg([maal(*c.interpolate(.5,normalized=True).coords[0],.4) for c,_ in hs],FH); hs=[[f,round(e['w'],2),round(e['h'],2),*np.round(np.array(c.coords).ravel(),2).tolist()] for f,(c,e) in zip(fh,hs)]
    gl=[t for t in om.get('traeer',[])]; GP=np.array([t[:2] for t in gl]) if gl else np.zeros((1,2))-1e6; pl=[(a,b,h,r_,k) for k,L in enumerate((bu,tr)) for a,b,h,r_ in L if kasse.contains(Point(a,b))]; fp=vaelg([maal(a,b,.6) for a,b,*_ in pl],FP); ud=[]
    for (a,b,h,r_,stor),f in zip(pl,fp):
        if not stor: h=max(.6,min(h,3.5)); art=6 if r_<1.3 else 7
        else: d=np.hypot(GP[:,0]-a,GP[:,1]-b); q=gl[int(d.argmin())] if gl else None; h=max(h,3.6); art=q[5] if gl and d.min()<3 and q[5]<6 else (0 if r_>2.2 else 5)
        ud.append([round(float(v),2) for v in(a,b,h,r_)]+[f,art])
    fil=f'{HER}/felter/{omr}/{navn}.json'; os.makedirs(os.path.dirname(fil),exist_ok=True); J=json.load(open(fil)) if os.path.exists(fil) else {}; J.update(felt=[round(v,1) for v in(kasse.bounds[0],kasse.bounds[1],kasse.bounds[2]-kasse.bounds[0])],farver=dict(haekke=FH,traeer=FP),haekke=hs,traeer=ud,graes=gs); json.dump(J,open(fil,'w'),separators=(',',':'))
    f=5; im=Image.fromarray(O[::-1,:,:3].astype(np.uint8)).resize((int(len(x)*st*f),int(len(y)*st*f))); d=ImageDraw.Draw(im); q=lambda c:((c[0]-x[0]+st/2)*f,im.height-(c[1]-y[0]+st/2)*f)
    for a,b in sk: d.line([q(a),q(b)],fill='#ffe000')
    for h in hs: d.line([q(h[3:5]),q(h[5:7])],fill='#ff2020',width=int(h[1]*f*.4)+1)
    for a,b,h,r_,_,art in ud: c=q((a,b)); d.ellipse([c[0]-r_*f,c[1]-r_*f,c[0]+r_*f,c[1]+r_*f],outline='#40e0ff' if art>5 else '#ff9000',width=2)
    for g in gs: d.polygon([q(c) for c in np.array(g).reshape(-1,2)],outline='#ff40ff',width=2)
    im.save(RAA+f'felter/{omr}_{navn}_haekke.jpg',quality=88); print('hække',navn,len(hs),round(sum(math.dist(h[3:5],h[5:7]) for h in hs)),'m,',sum(t[5]>5 for t in ud),'buske,',sum(t[5]<6 for t in ud),'træer,',len(gs),'pletter græs på vejen',round(time.time()-T),'s')
if __name__=='__main__':
    for navn in sys.argv[3:]: main(*sys.argv[1:3],navn)
