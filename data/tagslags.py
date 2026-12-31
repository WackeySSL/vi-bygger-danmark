# Finder ud af, hvad de skrå tage er lagt med, ved at se efter mønster på fotoet lige ovenfra. Kør: python tagslags.py <by> <område> <alle|husnumre> --noegle <fil>
# Et rødt eller rødbrunt tag er tegl. Et gråt eller sort tag er tegl, hvis fotoet viser ribber eller rækker, stål eller bølgeplader, hvis det kun viser
# ribber på langs af faldet, og ellers glat (pap, skifer, glatte plader). Flade tage er pap og måles ikke.
# Mønstret måles i felter på 1,2 x 1,2 meter, og medianen over felterne bestemmer, så ovenlys, skorstene og solceller ikke tæller med.
# Det rå resultat ligger i data/raa/<by>/tagslags_<område>.json og svaret i data/tagslags/<område>.json {hus: {del: tal}}: 1 tegl, 4 stål, 6 glat.
import sys,subprocess,glob,threading
from concurrent.futures import ThreadPoolExecutor
from ark import *
FIL=f'{HER}/tagslags/{OMR}.json'; RAAFIL=f'{RAA}tagslags_{OMR}.json'; MINDST=40; LOFT=3e9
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
def moenster(d):   # [ribber på langs af tagfoden, rækker op ad taget, lyshed, rød, grøn, blå, antal felter]
    im,x0,y0=tagfoto(d,st=.1,kant=0); g=im.astype(float).mean(-1); h,w=g.shape; W=h*.1; ud=[]
    for s0,s1 in ((.5,W-.5),) if d['t']=='ensidig' else ((.5,W/2-.5),(W/2+.5,W-.5)):
        for yy in np.arange(s0,s1-1.2,1.2):
            for xx in np.arange(.6,w*.1-1.8,1.2):
                a=g[int(h-(yy+1.2)*10):int(h-yy*10),int(xx*10):int(xx*10)+12]
                if a.shape!=(12,12): continue
                m=max(a.mean(),1); dx=a[:,2:]-2*a[:,1:-1]+a[:,:-2]; dy=a[2:]-2*a[1:-1]+a[:-2]; ud.append((dx.std()/m*100,dy.std()/m*100,m,(a>238).mean(),*im[int(h-(yy+1.2)*10):int(h-yy*10),int(xx*10):int(xx*10)+12].reshape(-1,3).mean(0)))
    if len(ud)<4: return None
    u=np.array(ud); ok=u[:,3]<.05; u=u[ok] if ok.sum()>=4 else u; return [round(float(v),1) for v in np.median(u[:,[0,1,2,4,5,6]],0)]+[len(u)]
def slags(m):   # fra måltal til tag
    x,y,_,r,g,b,_=m
    if r>b*1.13 and r-b>12: return 1
    return 1 if max(x,y)>=6 else 4 if x>=3.4 and y<.75*x else 6   # prøvet mod 54 grå tage set efter i nærbillede: cirka 8 af 10 rigtige; fejlene er mest tegl med svagt mønster, der bliver glat
def afgoer(R_):
    ud={}
    for k,h in H.items():
        if k not in R_: continue
        m={int(j):v for j,v in R_[k].items() if v}; a=[Polygon(np.array(d['p']).reshape(-1,2)/10).area for d in h['dele']]; s={j:slags(v) for j,v in m.items()}; stor=max(s,key=lambda j:a[j],default=None)
        for j,d in enumerate(h['dele']):
            if d['t'] in('saddel','valm','ensidig'): ud.setdefault(k,{})[str(j)]=s[j] if j in s else s[stor] if stor is not None and a[j]>=15 else 6   # små skure og tilbygninger uden måling: glat
    return ud
if __name__=='__main__':
    if ARG[0]=='del':
        noegle()
        for k in ARG[1:]:
            r={}
            for j,d in enumerate(H[k]['dele']):
                if d['t'] in('saddel','valm','ensidig') and Polygon(np.array(d['p']).reshape(-1,2)/10).area>=MINDST:
                    try: r[j]=moenster(d)
                    except Exception as e: r[j]=None
            print(json.dumps([k,r]),flush=True)
    else:
        T=time.time(); os.makedirs(os.path.dirname(FIL),exist_ok=True); UD=json.load(open(RAAFIL)) if os.path.exists(RAAFIL) else {}
        sted=lambda k:(lambda p:(int((p.min(0)+p.max(0))[0]//500),int((p.min(0)+p.max(0))[1]//500),k))(np.concatenate([np.array(d['p']).reshape(-1,2)/10 for d in H[k]['dele']]))
        maalte=sorted([k for k,h in H.items() if all('z' in d for d in h['dele']) and any(d['t'] in('saddel','valm','ensidig') for d in h['dele'])],key=sted); huse=[k for k in maalte if k not in UD] if ARG[0]=='alle' else [] if ARG[0]=='afgoer' else [a for a in ARG if a in H]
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
        F=afgoer(UD); import collections
        with open(FIL,'w') as o: o.write('{\n'+',\n'.join(json.dumps(k)+': '+json.dumps(v,separators=(',',':')) for k,v in sorted(F.items()))+'\n}\n')
        print('tage set efter på',len(UD),'huse;',dict(collections.Counter(v for h in F.values() for v in h.values())),round(time.time()-T),'s:',FIL)
