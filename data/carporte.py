# Finder åbne carporte og halvtage blandt de små bygninger. Statens omrids siger kun, at der står noget; fotoene viser, om der er vægge. Der er to trin:
#   python carporte.py <by> <område> ark [felter eller husnumre] --noegle <fil>     laver ark i data/raa/<by>/carporte/ark_<nr>.jpg med hver lille bygning set ovenfra og fra fire sider
#   Læs arkene, og skriv svarene i data/carporte/<område>.json:  {"g1038009228_0":"02","g1038009252_0":"alle","g1038009223_0":""}     de sider, man kan se ind under taget fra. Tallene står på arket
# Sidste trin er python byg.py <by>. En side, der er åben, tegnes uden væg, og er alle sider åbne, står taget på stolper.
import sys
import ark as A
from ark import *
import detaljer
DET=detaljer.alle(HER,[OMR]); RK=('nadir','south','north','east','west'); CP=132
def areal(d): return Polygon(np.array(d['p']).reshape(-1,2)/10).area
def smaa(k): return [j for j,d in enumerate(H[k]['dele']) if 'z' in d and len(d['p'])==8 and 11<areal(d)<65 and d.get('r',0)<=12]
def skal(k,j):   # er bygningen aldrig læst, eller læst uden en eneste åbning?
    x=(DET.get(k) or {}).get('dele',{}).get(str(j)); return x is None or not(x.get('udgaar') or x.get('stolper') or x.get('aabninger'))
def rude(k,j):   # fem små billeder ved siden af hinanden
    d=H[k]['dele'][j]; p=np.array(d['p']).reshape(-1,2)/10; c=p.mean(0); E,N=hg.til(c[None])[0]; jo=hoejde(*c); m=max(np.hypot(*(p[2]-p[0])),np.hypot(*(p[3]-p[1])))/2+1.6; B=Image.new('RGB',(CP*5+8,CP),'#181818')
    for i,r in enumerate(RK):
        kd=sorted([(np.hypot(E-f['properties']['pers:perspective_center'][0],N-f['properties']['pers:perspective_center'][1]),f['id'],f) for f in FF if f['properties']['direction']==r and ser(f,E,N,jo,120)])
        if not kd: continue
        s=foto(kd[0][2]); u,v=s.ret(np.array([E]),np.array([N]),np.array([jo+1.3])); q=m/.1; a=s.klip(u[0]-q,v[0]-q,u[0]+q,v[0]+q).astype(float); g=a.mean(-1); lo,hi=np.percentile(g,1),np.percentile(g,98); a=((np.clip((a-lo)/max(30,hi-lo),0,1)**.7)*245).astype(np.uint8); a=Image.fromarray(a).resize((CP,CP),Image.LANCZOS); t=ImageDraw.Draw(a); F=CP/(2*q)
        pk=lambda x,y,z:[((g_[0]-(u[0]-q))*F,(w[0]-(v[0]-q))*F) for e in[hg.til(np.array([[x,y]]))[0]] for g_,w in[s.ret(np.array([e[0]]),np.array([e[1]]),np.array([z]))]][0]; cam=np.array(kd[0][2]['properties']['pers:perspective_center'][:2])
        if r=='nadir': t.line([pk(*w,d['z']/10) for w in[*p,p[0]]],fill='#ff3030')
        for o in range(4):   # sidens nummer: på billedet ovenfra, og på de sider, der vender mod kameraet
            x,y=p[o],p[(o+1)%4]; n=np.array([y[1]-x[1],x[0]-y[0]])/np.hypot(*(y-x)); z_=hg.fra(cam[None])[0]-c; mid=(x+y)/2
            if r=='nadir' or n@z_/np.hypot(*z_)>.45: w=pk(*(mid+n*(.5 if r=='nadir' else .2)),d['z']/10 if r=='nadir' else jo-.1); t.text(w,str(o),fill='#ffff00',font=FT,anchor='mm',stroke_width=2,stroke_fill='black')
        B.paste(a,(i*(CP+2),0))
    return B
if __name__=='__main__':
    ud=f'{RAA}carporte'; os.makedirs(ud,exist_ok=True); trin=ARG.pop(0) if ARG else 'ark'; nr=24
    if trin=='_ark':
        for a in ARG:
            f,*L=a.split(':'); W=Image.new('RGB',(1360,1800),'#181818'); dr=ImageDraw.Draw(W)
            for i,q in enumerate(L):
                k,j=q.split('_'); X,Y=i%2*684,i//2*150; dr.text((X+2,Y),f'{q}     ovenfra        mod syd        mod nord         mod øst        mod vest',fill='yellow',font=FT)
                try: W.paste(rude(k,int(j)),(X,Y+17))
                except Exception as e: print('  kunne ikke læses:',q,repr(e)[:120],file=sys.stderr)
            W.save(f'{ud}/ark_{int(f):02}.jpg',quality=90); print(f,flush=True)
    else:
        T=time.time(); L=[a for a in ARG if '_' in a] or [f'{k}_{j}' for k in ([k for a in ARG for k in([a] if a[0]=='g' else A.i_felt(a))] or sorted(H)) for j in smaa(k) if skal(k,j)]; noegle(); S_=[':'.join([str(f//nr),*L[f:f+nr]]) for f in range(0,len(L),nr)]; n=max(1,min(6,(os.cpu_count() or 4)//2))
        with ThreadPoolExecutor(n) as ex: list(ex.map(lambda b:subprocess.run([sys.executable,__file__,BY,OMR,'_ark',*b,*(['--noegle',NFIL] if NFIL else [])],stdout=subprocess.DEVNULL),[S_[i::n] for i in range(n) if S_[i::n]]))
        print(len(L),'små bygninger på',len(S_),'ark i',ud,round(time.time()-T),'s')
