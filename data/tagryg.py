# Retter tage, der er målt som to smalle sadeltage ved siden af hinanden, men er ét tag med skæv tagryg. Kviste på rad og række kan narre målingen på den måde.
# Kør efter huse.py: python tagryg.py <by> <område> --noegle <fil>     Passer fotoene bedre med ét tag, rettes data/huse/<område>.json: to ensidige tage ryg mod ryg. Læste vinduer og døre flytter med over på de nye vægge.
import sys,glob
from kviste import *
rk=lambda d:np.array(d['p'],float).reshape(-1,2)/10
def par():   # to parallelle sadeltage, der ligger side om side i hele længden
    ud=[]
    for k,h in H.items():
        D=[(j,d) for j,d in enumerate(h['dele']) if d['t']=='saddel' and 'z' in d]
        for i,a in D:
            for j,b in D:
                if j<=i: continue
                p,q=rk(a),rk(b); L=np.hypot(*(p[1]-p[0])); u=(p[1]-p[0])/L; v=np.array([-u[1],u[0]]); w=(q[1]-q[0])/np.hypot(*(q[1]-q[0])); sa,sb,ta,tb=(p-p[0])@u,(q-p[0])@u,(p-p[0])@v,(q-p[0])@v
                if abs(w@u)<.995 or min(sa.max(),sb.max())-max(sa.min(),sb.min())<.85*max(np.ptp(sa),np.ptp(sb)) or max(ta.min(),tb.min())-min(ta.max(),tb.max())>.6: continue
                t0,t1=min(ta.min(),tb.min()),max(ta.max(),tb.max()); s0,s1=max(sa.min(),sb.min()),min(sa.max(),sb.max())
                if L>=6 and 5<t1-t0<11.5: ud.append((k,i,j,p[0]+u*s0+v*t0,u,v,s1-s0,t1-t0))
    return ud
def proev(k,i,j,o,u,v,L,T):
    a,b=H[k]['dele'][i],H[k]['dele'][j]; zb=min(a['z'],b['z'])/10-1.; s,t=np.arange(.2,L-.1,.15),np.arange(.15,T-.1,.15); S_,T_=np.meshgrid(s,t); O=o+S_[...,None]*u+T_[...,None]*v; C=enighed(O[...,0],O[...,1],np.full(S_.shape,zb),OF=np.arange(0,max(a['z']+a['r'],b['z']+b['r'])/10+1.8-zb,.15))
    if C is None: return None
    plade=0
    for m in(t<.3*T,t>.7*T):   # flade kvisttage: samme højde hele vejen ind. De stykker tælles ikke med i den halvdel af taget
        pl=uniform_filter(C[:,m].mean(1),(1,5)).max(0)>.55
        if .15<pl.mean()<.85: plade=1; h=t<T/2 if m[0] else t>=T/2; X=C[:,h]; X[:,:,pl]=np.sort(X[:,:,~pl],2)[:,:,-max(1,int((~pl).sum()*.3)):].mean(2,keepdims=True); C[:,h]=X
    Cs=np.sort(C,2)[:,:,int(C.shape[2]*.74):].mean(2); ii=np.arange(len(t)); f=lambda h:float(Cs[np.clip(np.rint((h-zb)/.15).astype(int),0,C.shape[0]-1),ii].mean())   # kviste kan fylde det meste af længden: brug de stykker, der passer bedst
    gl=np.max([np.where((t>=q.min()-.1)&(t<=q.max()+.1),d['z']/10+d['r']/10*(1-abs(2*(t-q.min())/np.ptp(q)-1)),-99) for d in(a,b) for q in[(rk(d)-o)@v]],0); bd=(-9,)
    for c in np.arange(.25*T,.76*T,.25):
        for zr in np.arange(zb+2,zb+(C.shape[0]-1)*.15,.15):
            for g1 in np.arange(.35,1.35,.1):
                for g2 in np.arange(.35,1.35,.1):
                    e1,e2=zr-g1*c,zr-g2*(T-c)
                    if min(e1,e2)<zb-.9 or abs(g1-g2)>.55: continue
                    q=f(np.where(t<c,zr-g1*(c-t),zr-g2*(t-c)))-.03*abs(g1-g2)
                    if q>bd[0]: bd=(q,c,zr,e1,e2)
    return f(gl),bd,plade
def skriv(fn,F): open(fn,'w',encoding='utf8').write('{\n'+',\n'.join(f'"{k}":'+json.dumps(v,ensure_ascii=False,separators=(',',':')) for k,v in F.items())+'\n}\n')   # ét hus pr. linje
def byt(k,i,j,o,u,v,L,T,bd):   # sæt de to nye tage ind, og flyt det læste over på de vægge, det nu sidder på
    _,c,zr,e1,e2=bd; P=lambda s,t:[int(round(10*q)) for q in o+u*s+v*t]; D=H[k]['dele']; gl={str(q):rk(D[q]) for q in(i,j)}; fa=D[i]['f']
    for q,(p,z) in zip((i,j),(([(0,0),(L,0),(L,c),(0,c)],e1),([(L,T),(0,T),(0,c),(L,c)],e2))): D[q]={**{a:b for a,b in D[q].items() if a not in('s',)},'p':[x for w in p for x in P(*w)],'t':'ensidig','z':int(round(z*10)),'r':int(round((zr-z)*10)),'f':fa,'ryg':1}
    for fn in glob.glob(f'{HER}/detaljer/{OMR}/*.json'):
        F=json.load(open(fn,encoding='utf8'))
        if k not in F: continue
        d=F[k]['dele']; ny={str(i):[],str(j):[]}
        for q in(str(i),str(j)):
            for a in d.get(q,{}).get('aabninger',[]):
                x,y=gl[q][a[0]],gl[q][(a[0]+1)%4]; l=np.hypot(*(y-x)); m=x+(y-x)*(a[1]+a[3]/2)/l; no=np.array([(y-x)[1],-(y-x)[0]])/l; b=None
                for w in(str(i),str(j)):
                    r=rk(D[int(w)])
                    for n in range(4):
                        if n==2: continue
                        e,f=r[n],r[(n+1)%4]; l2=np.hypot(*(f-e)); uu=(f-e)/l2; s=(m-e)@uu; af=abs((m-e)@np.array([uu[1],-uu[0]]))
                        if np.array([uu[1],-uu[0]])@no>.9 and -.1<s<l2+.1 and af<1.5 and (b is None or af<b[0]): b=(af,w,n,s,l2)
                if b and a[2]<2.6: s=float(np.clip(b[3]-a[3]/2,.05,max(.05,b[4]-a[3]-.05))); ny[b[1]].append([b[2],round(s,1),*a[2:]])   # det, der sad højere, er kvistenes vinduer
            if q in d: d[q]['paa_taget']=[]
        for q in ny:
            if q in d: d[q]['aabninger']=ny[q]
        skriv(fn,F)
if __name__=='__main__':
    noegle(); L=par(); print(len(L),'par'); ret=0
    with ThreadPoolExecutor(5) as ex: R=list(ex.map(lambda q:proev(*q),L))
    brugt=set(); SLUT='\n' if open(f'{HER}/huse/{OMR}.json',encoding='utf8').read()[-1]=='\n' else ''
    for q,r in sorted(((q,r) for q,r in zip(L,R) if r),key=lambda t:t[1][0]-t[1][1][0]):   # de sikreste først, og hvert tag kun én gang
        ja=not {(q[0],q[1]),(q[0],q[2])}&brugt and r[1][0]>r[0]+(.015 if r[2] else .04) and r[1][0]>.35; print(q[0],q[1],q[2],f'{q[6]:.1f} x {q[7]:.1f}  før {r[0]:.2f} efter {r[1][0]:.2f}','ryg',*[round(float(x),1) for x in r[1][1:]],'JA' if ja else '')
        if ja and '--proev' not in sys.argv: byt(*q,r[1]); ret+=1; brugt|={(q[0],q[1]),(q[0],q[2])}
    if ret: open(f'{HER}/huse/{OMR}.json','w',encoding='utf8').write('{"huse": {\n'+',\n'.join(f'"{k}": '+json.dumps(h,ensure_ascii=False,separators=(',',':')) for k,h in H.items())+'\n}}'+SLUT); print(ret,'tage rettet')
