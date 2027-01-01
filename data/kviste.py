# Finder og måler kviste på skrå tage. Der er tre trin:
#   python kviste.py <by> <område> find [felter eller husnumre] --noegle <fil>     finder de tage, der kan have kviste, og laver ark i data/raa/<by>/kviste/ark_<nr>.jpg
#   Læs arkene, og skriv kvistene i data/kviste/<område>_laest.json:  {"g1038014258_0":[[1.0,2.9,0.4,1.7],[3.6,5.5,0.4,1.7]]}     hver kvist er [x0,x1,y0,y1] i meter, som tallene på arket står
#   python kviste.py <by> <område> maal --noegle <fil>     måler kvistenes højde og form og lægger dem i data/kviste/<område>.json
# Sådan virker det: taget er fotograferet ovenfra fra flere steder. Et punkt ligger i den højde, hvor fotoene viser det samme. Scriptet prøver kviste i mange højder
# og måler, om fotoene passer bedre sammen med kvisten end med det glatte tag. En kvist er [tagside, s0, s1, t0, h, form, rejsning]: s er meter langs taget, t0 er fronten målt ind fra tagkanten,
# h er højden af kvistens tagkant over husets tagkant, form 0 er fladt tag og 1 er sadeltag, og rejsning er sadeltagets højde.
import sys
import ark as A
from ark import *
from scipy.ndimage import uniform_filter,label,binary_opening,find_objects
import glob
from shapely import contains_xy
from shapely.geometry import Polygon
ST,DO=.1,.15; OF=np.round(np.arange(-.45,3.,DO),2); N0=int(np.argmin(abs(OF)))
def enighed(X,Y,Z,n=7,OF=OF):   # (højde over taget, t, s): hvor ens fotoene er
    q=hg.til(np.c_[X.ravel(),Y.ravel()]); E,N=q[:,0].reshape(X.shape),q[:,1].reshape(X.shape); c=(E.mean(),N.mean()); K=sorted((np.hypot(c[0]-p[0],c[1]-p[1]),f['id'],f) for f in FF if f['properties']['direction']=='nadir' for p in[f['properties']['pers:perspective_center']] if ser(f,c[0],c[1],float(Z.mean()),300))[:n]
    if len(K)<3: return None
    B=[]
    for _,_,f in K:
        s=foto(f); u0,v0=s.ret(E,N,Z+OF[0]); u1,v1=s.ret(E,N,Z+OF[-1]); a,b=math.floor(min(u0.min(),u1.min()))-3,math.floor(min(v0.min(),v1.min()))-3; g=s.klip(a,b,math.ceil(max(u0.max(),u1.max()))+4,math.ceil(max(v0.max(),v1.max()))+4).astype(np.float32).mean(-1); B.append((uniform_filter(g,2),u0-a,u1-a,v0-b,v1-b,np.array(f['properties']['pers:perspective_center'][:2])))
    P=[(i,j) for i in range(len(B)) for j in range(i) if np.hypot(*(B[i][5]-B[j][5]))>300]; ud=np.zeros((len(OF),*X.shape),np.float32); w=9
    for k in range(len(OF)):
        q=k/(len(OF)-1); g=[map_coordinates(a,[v0+q*(v1-v0),u0+q*(u1-u0)],order=1,mode='nearest') for a,u0,u1,v0,v1,_ in B]; m=[uniform_filter(h,w) for h in g]; d=[np.sqrt(np.maximum(uniform_filter(h*h,w)-o*o,0)+9.) for h,o in zip(g,m)]
        for i,j in P: ud[k]+=(uniform_filter(g[i]*g[j],w)-m[i]*m[j])/(d[i]*d[j])
    return ud/len(P)
def hoejde(d,Q):   # tagets højde over havet i punkterne Q, og -99 uden for taget
    p=np.array(d['p']).reshape(-1,2)/10
    if len(p)!=4: return np.where(contains_xy(Polygon(p),Q[...,0],Q[...,1]),d.get('z',-990)/10,-99.)
    L,W=np.hypot(*(p[1]-p[0])),np.hypot(*(p[3]-p[0])); x,y=(Q-p[0])@((p[1]-p[0])/L),(Q-p[0])@((p[3]-p[0])/W); r=d.get('r',0)/10; f=1-abs(2*y/W-1) if d['t']=='saddel' else y/W if d['t']=='ensidig' else np.clip(np.minimum(np.minimum(x,L-x),np.minimum(y,W-y))/(min(L,W)/2),0,1) if d['t']=='valm' else 0*y
    return np.where((x>-.3)&(x<L+.3)&(y>-.3)&(y<W+.3),d.get('z',-990)/10+r*f,-99.)
def bedste_stykke(g,mn,mx):   # det sammenhængende stykke med størst sum
    c=np.r_[0,np.cumsum(g)]; n=len(g); b=(0,0,0)
    for w in range(mn,min(mx,n)+1,1):
        v=c[w:]-c[:-w]; i=int(v.argmax())
        if v[i]>b[0]: b=(float(v[i]),i,i+w)
    return b
def find(d,billede=None,andre=()):
    p=np.array(d['p']).reshape(-1,2)/10; a=p[0]; L,W=np.hypot(*(p[1]-a)),np.hypot(*(p[3]-a)); r=d['r']/10; u,v=(p[1]-a)/L,(p[3]-a)/W; g=2*r/W
    if W<4.5 or L<3.5 or r<1.1 or g<.3: return []
    s,t=(np.arange(int(L/ST))+.5)*ST,(np.arange(int(W/2/ST))+.5)*ST; ud=[]; bi=[]; f_,fx,fy=A.tagfoto(d,st=ST,kant=.3)
    for si in(0,1):
        S_,T_=np.meshgrid(s,t); O=a+S_[...,None]*u+(W-T_ if si else T_)[...,None]*v; C=enighed(O[...,0],O[...,1],d['z']/10+g*T_)
        if C is None: return []
        spaer=np.max([hoejde(q,O) for q in andre]+[np.full(S_.shape,-99.)],0)>d['z']/10+g*T_-.15   # her ligger et af husets andre tage øverst
        fa=np.stack([map_coordinates(f_[...,c].astype(np.float32),[f_.shape[0]-((W-T_ if si else T_)-fy)/ST,(S_-fx)/ST],order=1,mode='nearest') for c in range(3)],-1); fri=~spaer; anden=np.zeros(S_.shape) if fri.sum()<50 else (np.abs(uniform_filter(fa,(3,3,1))-np.median(fa[fri],0)).max(-1)>24).astype(float)   # en anden farve end resten af taget tæller med
        k0=int(np.argmax([np.median(C[N0+i]) for i in(-2,-1,0,1,2)]))-2; G0=np.maximum(C[N0+k0],C[np.clip(N0+k0+1,0,99)]); nt=len(t); brugt=np.zeros(len(s),bool); off=lambda h:np.clip(np.rint((h-OF[0])/DO).astype(int)+k0,0,len(OF)-1); hit=[]
        F=[]
        for t0 in np.arange(0,W/2-1.5,.2):
            i0=int(t0/ST)
            for h in np.arange(g*t0+.9,min(r+.35,g*t0+2.75),.15):
                o=h-g*t[i0:]; m=o>.25; n=int(m.sum())
                if n<9: continue
                F.append((t0,h,i0,n,(C[off(o[:n]),np.arange(i0,i0+n)]-G0[i0:i0+n]+.1*anden[i0:i0+n]-.6*spaer[i0:i0+n]).sum(0)*ST*ST,(C[off(o[:n]),np.arange(i0,i0+n)]).mean(0)))
        while len(hit)<8:
            b=(0,)
            for q in F:
                x=q[4]-.11*q[3]*ST*ST; x=np.where(brugt,-9,x); k=bedste_stykke(x,10,90)
                if k[0]>b[0]: b=(k[0],k[1],k[2],q)
            if b[0]<.35: break
            _,x0,x1,q=b; t0,h,i0,n,_,en=q; gevinst=float(q[4][x0:x1].mean()/(n*ST*ST)); e=float(en[x0:x1].mean()); form,rej=0,0.
            if x1-x0<48:   # har den sadeltag i stedet?
                c=(x0+x1)/2; w=x1-x0; b1=(0,)
                for w_ in range(max(10,w-4),w+9,2):
                    for c_ in(c-3,c,c+3):
                        y0,y1=int(c_-w_/2),int(c_+w_/2)
                        if y0<0 or y1>len(s) or brugt[y0:y1].any(): continue
                        for rj in np.arange(.35,1.1,.15)*w_*ST/2:
                            for hv in np.arange(h-rj*.8,h+.16,.15):
                                if hv<g*t0+.6: continue
                                o=hv+rj*(1-abs(np.arange(y0,y1)+.5-c_)*2/w_)[None]-g*t[i0:,None]; m=o>.2; v_=((C[off(o),np.arange(i0,nt)[:,None],np.arange(y0,y1)[None]]-G0[i0:,y0:y1]+.1*anden[i0:,y0:y1]-.6*spaer[i0:,y0:y1]-.11)*m).sum()*ST*ST
                                if v_>b1[0]: b1=(float(v_),y0,y1,hv,rj)
                if b1[0]>b[0]*1.12+.05: _,x0,x1,h,rej=b1; form=1
            hit.append([si,round(x0*ST,2),round(x1*ST,2),round(float(t0),2),round(float(h),2),form,round(float(rej),2),round(max(b[0],b1[0] if form else 0),2),round(gevinst,2),round(e,2)]); brugt[max(0,x0-2):x1+2]=True
        if billede: bi.append((OF[np.clip(C.argmax(0)-k0,0,len(OF)-1)],hit))
        ud+=hit
    if billede:
        a_,x0,y0=A.tagfoto(d,st=.05,kant=.3); im=Image.fromarray(a_); dr=ImageDraw.Draw(im); px=lambda s_,t_:((s_-x0)/.05,im.height-(t_-y0)/.05)
        for q in ud: y=lambda t_:W-t_ if q[0] else t_; dr.polygon([px(q[1],y(q[3])),px(q[2],y(q[3])),px(q[2],y(min(W/2,(q[4]+q[6])/g))),px(q[1],y(min(W/2,(q[4]+q[6])/g)))],outline='#ff2020' if not q[5] else '#20ff20'); dr.text(px(q[1]+.1,y(q[3]+.9)),f'{q[7]}',fill='yellow',font=FT)
        h=[Image.fromarray((np.clip((m+.3)/3,0,1)*255).astype(np.uint8)).resize((m.shape[1]*2,m.shape[0]*2)) for m,_ in bi]; g_=Image.new('RGB',(im.width,im.height*2+4),'#222'); g_.paste(im,(0,0)); x=round(-x0/.05); g_.paste(h[1],(x,im.height+4+6)); g_.paste(h[0].transpose(Image.FLIP_TOP_BOTTOM),(x,im.height+4+6+h[1].height)); g_.save(billede,quality=88)
    return ud
HALV=lambda d,W:W/2 if d['t']=='saddel' else W   # et sadeltag har to sider, et ensidigt har én
def skraa(k):   # de tage på huset, der er stejle nok til kviste
    return [(j,d) for j,d in enumerate(H[k]['dele']) if (d['t']=='saddel' or d.get('ryg')) and 'z' in d for w in[HALV(d,np.hypot(d['p'][6]-d['p'][0],d['p'][7]-d['p'][1])/10)] if d['r']/10/w>=.45 and w>=2.5]
def pletter(d):   # har taget lodrette eller anderledes felter på størrelse med en kvist?
    a,x0,y0=A.tagfoto(d,st=.1,kant=0.); a=uniform_filter(a.astype(np.float32),(5,5,1)); n=a.shape[0]//2
    for h in(a[:n-6],a[n+6:]):
        M=np.abs(h-np.median(h.reshape(-1,3),0)).max(-1)>26; lab,m=label(binary_opening(M,np.ones((8,10))))
        for y,x in find_objects(lab):
            if 10<=x.stop-x.start<=70 and y.stop-y.start>=9 and (lab[y,x]>0).mean()>.55: return True
    return False
def foerst(k):   # de tage, der skal læses
    ud=[]
    for j,d in skraa(k):
        if d.get('ryg') or pletter(d) or find(d,None,[e for i,e in enumerate(H[k]['dele']) if i!=j and 'z' in e]): ud.append(j)
    return ud
def arkene(L,mappe,n=24):   # tagene set ovenfra med et tal for hver anden meter
    for g in glob.glob(f'{mappe}/ark_*.jpg'): os.remove(g)
    for f in range(0,len(L),n):
        W_=Image.new('RGB',(1800,1480),'#181818'); dr=ImageDraw.Draw(W_)
        for i,(k,j) in enumerate(L[f:f+n]):
            a,x0,y0=A.tagfoto(H[k]['dele'][j],st=.04,kant=.5); im=Image.fromarray(a); m=min(1,278/im.width,335/im.height); im=im.resize((round(im.width*m),round(im.height*m)),Image.LANCZOS); X,Y=i%6*300+20,i//6*368+16; W_.paste(im,(X,Y)); q=m/.04; dr.text((X-18,Y-15),f'{k}_{j}',fill='yellow',font=FT)
            for v in range(0,int(im.width/q)+1,2): dr.line([(X+(v-x0)*q,Y+im.height),(X+(v-x0)*q,Y+im.height+4)],fill='white'); dr.text((X+(v-x0)*q-3,Y+im.height+3),str(v),fill='white',font=FT)
            for v in range(0,int(im.height/q)+1,2): yy=Y+im.height-(v-y0)*q; dr.line([(X-4,yy),(X,yy)],fill='white'); dr.text((X-18,yy-7),str(v),fill='white',font=FT)
        W_.save(f'{mappe}/ark_{f//n:02}.jpg',quality=90)
def farven(d,x0,x1,y0,y1):   # kvistens egen farve set ovenfra. None, når den ligner resten af taget
    a,fx,fy=A.tagfoto(d,st=.1,kant=0.); n=a.shape[0]; q=lambda p0,p1,r0,r1:a[max(0,n-int((r1-fy)/.1)):max(1,n-int((r0-fy)/.1)),max(0,int((p0-fx)/.1)):max(1,int((p1-fx)/.1))].reshape(-1,3).astype(float); k=q(x0+.3,x1-.3,y0+.3,y1-.3)
    if len(k)<6: return None
    h=a[n//2:] if (y0+y1)/2<n*.05 else a[:n//2]; k,t=np.median(k,0),np.median(h.reshape(-1,3),0); return [int(v) for v in k] if np.abs(k-t).max()>18 else None
def maal(k,j,B):   # højde og form for de læste kviste
    d=H[k]['dele'][j]; p=np.array(d['p']).reshape(-1,2)/10; a=p[0]; L,W=np.hypot(*(p[1]-a)),np.hypot(*(p[3]-a)); r=d['r']/10; u,v=(p[1]-a)/L,(p[3]-a)/W; hw=HALV(d,W); g=r/hw; ud=[]
    for x0,x1,y0,y1 in B:
        si=int(y0+y1>W and hw<W); t0,t1=(W-y1,W-y0) if si else (y0,y1); t0,t1=max(0.,t0),min(hw,t1); s,t=np.arange(x0+.15,x1-.1,ST),np.arange(t0+.25,t1-.1,ST)
        if len(s)<6 or len(t)<4: continue
        S_,T_=np.meshgrid(s,t); O=a+S_[...,None]*u+(W-T_ if si else T_)[...,None]*v; C=enighed(O[...,0],O[...,1],d['z']/10+g*T_)
        if C is None: continue
        w=x1-x0; hm=g*t0+1.3; b=(-9,)   # en kvist er omkring 1,3 m høj foran
        for rj in(0,*(np.arange(.3,1.15,.14)*w/2 if w<7.5 else ())):
            for h in np.arange(g*t0+.7,min(r+.3,g*t0+2.6),.1):
                o=h+rj*(1-abs(S_-(x0+x1)/2)*2/w)-g*T_; m=o>.1; i=np.clip(np.rint((o-OF[0])/DO).astype(int),0,len(OF)-1); q=float(np.where(m,np.take_along_axis(C,i[None],0)[0],C[N0]).mean())-.05*abs(h-hm)-(.06 if rj else 0)
                if q>b[0]: b=(q,h,rj)
        flad=float(C[N0].mean()); ud.append([si,round(x0,1),round(x1,1),round(t0,1),round(float(b[1] if b[0]>.15 else min(hm,r)),2),int(b[2]>0 and b[0]>.15),round(float(b[2]) if b[0]>.15 else 0,2),round(b[0],2),round(flad,2),farven(d,x0,x1,y0,y1)])
    return ud
if __name__=='__main__':
    ud=f'{RAA}kviste'; os.makedirs(ud,exist_ok=True); os.makedirs(f'{HER}/kviste',exist_ok=True); LAEST=f'{HER}/kviste/{OMR}_laest.json'; trin=ARG.pop(0) if ARG else 'find'
    def delt(huse,hvad):
        n=max(1,min(6,(os.cpu_count() or 4)//2)); B=[huse[i::n] for i in range(n) if huse[i::n]]
        with ThreadPoolExecutor(n) as ex: R=[json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,hvad,*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,B) for l in r.splitlines()]
        for r in R:
            if r[1] is None: print('  kunne ikke læses:',*r[::2])
        return {r[0]:r[1] for r in R if r[1]}
    if trin in('_find','_maal'):
        q=json.load(open(LAEST)) if trin=='_maal' else 0
        for k in ARG:
            try: print(json.dumps([k,foerst(k) if trin=='_find' else maal(k.split('_')[0],int(k.split('_')[1]),q[k])]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    elif trin=='find':
        T=time.time(); huse=[k for a in ARG for k in([a] if a[0]=='g' else A.i_felt(a))] or list(H); huse=[k for k in huse if skraa(k)]; noegle(); R=delt(huse,'_find'); L=[(k,j) for k in sorted(R) for j in R[k]]; arkene(L,ud); print(len(huse),'huse med stejlt tag,',len(L),'tage at læse på',math.ceil(len(L)/24),'ark i',ud,round(time.time()-T),'s')
    else:
        q=json.load(open(LAEST)); noegle(); R=delt([k for k in q if q[k]],'_maal'); F={}
        for k in sorted(R): F.setdefault(k.split('_')[0],{})[k.split('_')[1]]=R[k]
        json.dump(F,open(f'{HER}/kviste/{OMR}.json','w'),separators=(',',':')); print(sum(len(v) for v in R.values()),'kviste på',len(F),'huse')
