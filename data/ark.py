# Laver ét ark pr. hus, som et menneske eller en AI kan læse vinduer og døre af. Øverst huset ovenfra og fra fire sider, nedenunder hver væg rettet op med mål i meter.
# Kør: python ark.py <by> <område> <felt eller husnumre> --noegle <fil>     Arkene lægges i data/raa/<by>/ark/<felt>/ sammen med farver.json: væggenes farve målt i sol
# Sådan læses et ark: se data/OPSKRIFT.md
import sys,subprocess
from concurrent.futures import ThreadPoolExecutor
from foto import *
from PIL import ImageDraw,ImageFont
from shapely.geometry import Polygon,Point,LineString
from shapely import STRtree
H=json.load(open(f'{HER}/huse/{OMR}.json',encoding='utf8'))['huse']; FF=liste(); hoejde=lambda x,y:float(jord([x],[y])[0])
PP=[(k,j,Polygon(np.array(d['p']).reshape(-1,2)/10).buffer(0),d) for k,h in H.items() for j,d in enumerate(h['dele']) if len(d['p'])>5 and 'z' in d]; PT=STRtree([p[2] for p in PP])
def taghoejde(d,x,y):   # tagets højde over havet i et punkt af delen
    p=np.array(d['p']).reshape(-1,2)/10; z=d['z']/10; r=d.get('r',0)/10
    if d['t']=='flad': return z+.25
    a,b,c,e=p[:4]; L,W=np.hypot(*(b-a)),np.hypot(*(e-a)); s,u=((np.array([x,y])-a)@(b-a))/L,((np.array([x,y])-a)@(e-a))/W
    return z+r*(1-abs(2*u/W-1)) if d['t']=='saddel' else z+r*u/W if d['t']=='ensidig' else z+r*max(0,min(1,min(u,W-u,s,L-s)/(min(W,L)/2)))
def vaegge(k,mn=1.2):   # fri vægstykker: a,b set udefra fra venstre mod højre, normal ud, bund og top
    ud=[]; h=H[k]
    for j,d in enumerate(h['dele']):
        p=np.array(d['p']).reshape(-1,2)/10; n=len(p); jo=np.mean([hoejde(*q) for q in p])
        for i in range(n):
            a,b=p[i],p[(i+1)%n]; L=np.hypot(*(b-a))
            if L<mn: continue
            u=(b-a)/L; no=np.array([u[1],-u[0]]); s=np.arange(.1,L,.2); fri=[]
            for q in s:
                x=a+u*q+no*.25; pt=Point(*x); fri.append(not any(PP[m][2].contains(pt) and not(PP[m][0]==k and PP[m][1]==j) and PP[m][3]['z']/10>d['z']/10-1.2 for m in PT.query(pt)))
            fri=np.array(fri); m=0
            while m<len(s):
                if not fri[m]: m+=1; continue
                e=m
                while e+1<len(s) and fri[e+1]: e+=1
                if s[e]-s[m]+.2>=mn: A,B_=a+u*(s[m]-.1),a+u*(s[e]+.1); ud.append(dict(del_=j,kant=i,s0=float(s[m]-.1),L=float(np.hypot(*(B_-A))),a=A,b=B_,n=no,z0=jo,z1=d['z']/10,top=max(taghoejde(d,*(A+(B_-A)*w)) for w in(0,.25,.5,.75,1))))
                m=e+1
    return ud
def kandidater(v,mx=4):   # skråfotos, der ser væggen forfra
    c=(v['a']+v['b'])/2; E,N=hg.til(c[None])[0]; E2,N2=hg.til((c+v['n'])[None])[0]; nE=np.array([E2-E,N2-N]); ud=[]
    for f in FF:
        pc=f['properties']['pers:perspective_center']; r=np.array([pc[0]-E,pc[1]-N,pc[2]-v['z0']]); r/=np.linalg.norm(r); cs=r[0]*nE[0]+r[1]*nE[1]
        if f['properties']['direction']!='nadir' and cs>.33 and ser(f,E,N,v['z0'],250): ud.append((-cs,f['id'],f))
    return [(-c,f) for c,_,f in sorted(ud,key=lambda t:t[:2])[:mx]]
def ret_op(v,f,st=.05,dyb=0.,ned=.3,op=.35,kant=.5):   # væggen set lige forfra. dyb flytter væggen ind (+) eller ud (-)
    L=v['L']; u=(v['b']-v['a'])/L; s=np.arange(-kant,L+kant,st); z=np.arange(v['top']+op,v['z0']-ned,-st); S_,Z=np.meshgrid(s,z); X=v['a'][0]+u[0]*S_-v['n'][0]*dyb; Y=v['a'][1]+u[1]*S_-v['n'][1]*dyb
    q=hg.til(np.c_[X[0],Y[0]]); E,N=np.broadcast_to(q[:,0],X.shape),np.broadcast_to(q[:,1],X.shape); s_=foto(f); U,V_=s_.ret(E,N,Z); u0,v0=math.floor(U.min())-2,math.floor(V_.min())-2; a=s_.klip(u0,v0,math.ceil(U.max())+3,math.ceil(V_.max())+3).astype(np.float32); return np.stack([map_coordinates(a[...,c],[V_-v0,U-u0],order=3,mode='nearest') for c in range(3)],-1).clip(0,255).astype(np.uint8)
def skrift(n):   # en skrift med æ, ø og å. Findes ingen af dem, skrives der oe og aa
    for f in('/System/Library/Fonts/Supplemental/Arial.ttf','arial.ttf','DejaVuSans.ttf','/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf','LiberationSans-Regular.ttf'):
        try: return ImageFont.truetype(f,n),True
        except OSError: pass
    return ImageFont.load_default(n),False
(FT,DK),(FB,_)=skrift(15),skrift(19); tekst=lambda t:t if DK else t.replace('ø','oe').replace('å','aa').replace('æ','ae'); PX=36   # punkter pr. meter
def lys(a):   # træk lyset ud, så en væg i skygge kan ses, også når tagkanten eller jorden ved siden af er hvid af sol
    a=a.astype(float); g=a.mean(-1); lo,hi=np.percentile(g,2),min(np.percentile(g,97),2*np.median(g)+25); f=np.clip((g-lo)/max(25,hi-lo),0,1)**.62*235/np.maximum(g,1); return (a*f[...,None]).clip(0,255).astype(np.uint8)
def aabent(v,f):   # hvor stor en del af væggen er fri af andre huse på billedet
    c=(v['a']+v['b'])/2; E,N=hg.til(c[None])[0]; pc=f['properties']['pers:perspective_center']; q=hg.fra(np.array([pc[:2]],float))[0]; h0=pc[2]; ok=[]
    for t in(.15,.4,.65,.9):
        p=v['a']+(v['b']-v['a'])*t+v['n']*.35; d=q-p; L=np.hypot(*d); d=d/L; l=LineString([p,p+d*25]); z=v['z0']+1.3; fri=True
        for m in PT.query(l):
            k,j,pg,dl=PP[m]; g=pg.intersection(l)
            if g.is_empty: continue
            s=max(.2,Point(p).distance(g)); fri&=not(z+s*(h0-z)/L<dl['z']/10+(dl.get('r',0)/20))
        ok.append(fri)
    return np.mean(ok)
def bedste(v,n=2):
    K_=[(c*(.25+.75*aabent(v,f)),f) for c,f in kandidater(v,9)]; K_.sort(key=lambda t:-t[0]); ud=[]
    for c,f in K_:
        if all(np.hypot(*(np.array(f['properties']['pers:perspective_center'][:2])-g['properties']['pers:perspective_center'][:2]))>350 for _,g in ud): ud.append((c,f))
        if len(ud)==n: break
    return ud
def tagfoto(d,st=1/PX,kant=.6):   # taget set lige ovenfra: x langs side 0, y fra side 0 og op
    p=np.array(d['p']).reshape(-1,2)/10; a=p[0]; u=(p[1]-a)/np.hypot(*(p[1]-a)); n=np.array([-u[1],u[0]]); q=(p-a)@np.c_[u,n]; x=np.arange(q[:,0].min()-kant,q[:,0].max()+kant,st); y=np.arange(q[:,1].max()+kant,q[:,1].min()-kant,-st); X,Y=np.meshgrid(x,y); G=a+X[...,None]*u+Y[...,None]*n; z=d['z']/10; r=d.get('r',0)/10; L,W=q[:,0].max(),max(.1,q[:,1].max()); yy=Y.clip(0,W); xx=X.clip(0,L)
    Z=np.full(X.shape,z+.25) if d['t']=='flad' else z+r*(1-np.abs(2*yy/W-1)) if d['t']=='saddel' else z+r*yy/W if d['t']=='ensidig' else z+r*np.clip(np.minimum(np.minimum(yy,W-yy),np.minimum(xx,L-xx))/(min(W,L)/2),0,1)
    e=hg.til(G.reshape(-1,2)); E,N=e[:,0].reshape(X.shape),e[:,1].reshape(X.shape); k=min((np.hypot(E.mean()-c[0],N.mean()-c[1]),f['id'],f) for f in FF if f['properties']['direction']=='nadir' for c in[f['properties']['pers:perspective_center']]); s=foto(k[2]); U,V_=s.ret(E,N,Z); u0,v0=math.floor(U.min())-2,math.floor(V_.min())-2; a=s.klip(u0,v0,math.ceil(U.max())+3,math.ceil(V_.max())+3).astype(np.float32); return np.stack([map_coordinates(a[...,c],[V_-v0,U-u0],order=3,mode='nearest') for c in range(3)],-1).clip(0,255).astype(np.uint8),x[0],y[-1]
def ark(k,mappe):
    h=H[k]; d_=h['dele']; al=np.concatenate([np.array(d['p']).reshape(-1,2)/10 for d in d_]); c=(al.min(0)+al.max(0))/2; hv=max(9,np.ptp(al,0).max()/2+3.5); jo=hoejde(*c); E,N=hg.til(c[None])[0]; top=[]
    for r in('nadir','south','east','north','west'):
        kd=sorted([(np.hypot(E-f['properties']['pers:perspective_center'][0],N-f['properties']['pers:perspective_center'][1]),f['id'],f) for f in FF if f['properties']['direction']==r and ser(f,E,N,jo,400)])
        if not kd: continue
        s=foto(kd[0][2]); u,v=s.ret(np.array([E]),np.array([N]),np.array([jo+1.5])); m=hv/.1; a=Image.fromarray(s.klip(u[0]-m,v[0]-m,u[0]+m,v[0]+m)).resize((430,430),Image.LANCZOS); g=ImageDraw.Draw(a); f_=430/(2*m); pk=lambda x,y,z:[((q[0]-(u[0]-m))*f_,(w[0]-(v[0]-m))*f_) for x_,y_ in[hg.til(np.array([[x,y]]))[0]] for q,w in[s.ret(np.array([x_]),np.array([y_]),np.array([z]))]][0]
        for j,d in enumerate(d_):
            p=np.array(d['p']).reshape(-1,2)/10
            if r=='nadir': g.line([pk(*q,d['z']/10) for q in[*p,p[0]]],fill='#ff2020',width=1)
            o=pk(*p.mean(0),d['z']/10+d.get('r',0)/10); g.text(o,str(j),fill='#ffff00',font=FB,anchor='mm',stroke_width=2,stroke_fill='black')
        g.text((5,4),tekst({'nadir':'ovenfra','south':'set mod syd','east':'set mod øst','north':'set mod nord','west':'set mod vest'}[r]),fill='white',font=FT,stroke_width=2,stroke_fill='black'); top.append(a)
    rk=[]
    for w in vaegge(k):
        for t,(cs,f) in enumerate(bedste(w)[:1 if bedste(w)[0][0]>.45 else 2] if bedste(w) else []):
            a=ret_op(w,f,st=1/PX,ned=.2,op=.3,kant=.5); rk.append((w,t,Image.fromarray(lys(a)),cs,w['s0']-.5,-.2))
    for j,d in enumerate(d_): a,x0,y0=tagfoto(d); rk.append((j,0,Image.fromarray(a),1,x0,y0))
    b=2170; y=440; x=0; rh=0; pl=[]
    for w,t,a,cs,mx,my in rk:
        br=max(a.width+55,260)
        if x and x+br>b: x=0; y+=rh; rh=0
        pl.append((x+38,y+22,w,t,a,cs,mx,my)); x+=br; rh=max(rh,a.height+50)
    im=Image.new('RGB',(b,y+rh+4),'#202020'); [im.paste(a,(i*434,0)) for i,a in enumerate(top)]; g=ImageDraw.Draw(im)
    for x,y,w,t,a,cs,mx,my in pl:   # tallene er meter: vandret fra væggens venstre hjørne, lodret fra jorden
        im.paste(a,(x,y)); B_=y+a.height
        for m in range(math.ceil(mx),math.floor(mx+a.width/PX)+1): X=x+(m-mx)*PX; g.line([(X,B_),(X,B_+(9 if m%5==0 else 5))],fill='white'); g.text((X,B_+9),str(m),fill='white',font=FT,anchor='ma')
        for m in range(math.ceil(my),math.floor(my+a.height/PX)+1): Y=B_-(m-my)*PX; g.line([(x-6,Y),(x,Y)],fill='white'); g.text((x-9,Y),str(m),fill='white',font=FT,anchor='rm')
        g.text((x,y-20),tekst(f"del {w} taget ovenfra" if isinstance(w,int) else f"del {w['del_']} side {w['kant']}  bred {w['L']:.1f}  høj {w['z1']-w['z0']:.1f}"+('' if cs>.45 else ' delvis skjult')),fill='#80d0ff' if isinstance(w,int) else '#ffd040',font=FT)
    im.save(f'{mappe}/{k}.jpg',quality=86); return k,im.size,len(pl)
def murfarve(k):   # den lyseste væg på hver del, fra 0,4 til 1,9 meter over jorden
    r={}
    for w in vaegge(k):
        if w['L']<1.5: continue
        for _,f in bedste(w,1):
            a=ret_op(w,f,st=.1,ned=0,op=0,kant=-.3).astype(float); h=a.shape[0]; b=a[max(0,h-19):h-4]
            if b.size<90: continue
            b=b.reshape(-1,3); g=b.mean(1); c=np.median(b[(g>np.percentile(g,40))&(g<np.percentile(g,85))],0); r.setdefault(str(w['del_']),[]).append((float(c.mean())-60*(c[1]-max(c[0],c[2])>4),c))
    return {d:max(v,key=lambda t:t[0])[1].round().tolist() for d,v in r.items()}
def i_felt(navn):   # huse med midten i feltet
    x,y=felt(navn); ud=[]
    for k,h in H.items():
        if not all('z' in d for d in h['dele']): continue   # huse, der er bygget i hånden
        p=np.concatenate([np.array(d['p']).reshape(-1,2)/10 for d in h['dele']]); c=(p.min(0)+p.max(0))/2
        if x<=c[0]<x+FELT and y<=c[1]<y+FELT: ud.append(k)
    return sorted(ud)
if __name__=='__main__':
    if ARG[0]=='del':   # en del af arbejdet
        for k in ARG[2:]:
            try: ark(k,ARG[1]); print(json.dumps([k,murfarve(k)]),flush=True)
            except Exception as e: print(json.dumps([k,None,repr(e)[:200]]),flush=True)
    else:
        T=time.time(); navn=ARG[0] if ARG[0][0]!='g' else 'udvalg'; huse=i_felt(navn) if navn!='udvalg' else ARG; ud=f'{RAA}ark/{OMR}_{navn}'; os.makedirs(ud,exist_ok=True); noegle(); n=max(1,min(6,(os.cpu_count() or 4)//2)) if NFIL else 1; B=[huse[i::n] for i in range(n) if huse[i::n]]
        with ThreadPoolExecutor(n) as ex: R=[json.loads(l) for r in ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,'del',ud,*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.PIPE,text=True).stdout,B) for l in r.splitlines()]
        p=ud+'/farver.json'; FV=json.load(open(p)) if os.path.exists(p) else {}; FV.update({r[0]:r[1] for r in R if r[1] is not None}); json.dump(FV,open(p,'w')); [print('  kunne ikke tegnes:',*r[::2]) for r in R if r[1] is None]; print('ark',navn,len(R),'huse',round(time.time()-T),'s:',ud)
