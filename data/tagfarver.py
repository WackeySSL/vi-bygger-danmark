# Retter tagfarver, der mangler eller er tydeligt forkerte, og finder lyse hætter på tagene. Kør: python tagfarver.py <by> <område> [husnumre] --noegle <fil>
# Et hus, hvis tag ikke kunne måles, får en fælles gråbrun farve. Her måles farven på fotoet lige ovenfra, og på et tag med rejsning bruges den side, der ligger i sol.
# Resultatet lægges i data/tagfarver/<område>.json: {"hus":{"del":farve i kortet}}. Lyse hætter står i data/tagfarver/<område>_haetter.json: {"hus":{"del":[nr. i paa_taget]}}.
import sys,time,warnings,collections; warnings.simplefilter('ignore')
import ark as A,skaerm as sk,detaljer
from ark import *
from concurrent.futures import ThreadPoolExecutor
rgb=lambda c:np.array([int(c[i:i+2],16) for i in(1,3,5)],float)
FAELLES=collections.Counter(d['f'] for h in H.values() for d in h['dele'] if d.get('f')).most_common(1)[0][0]; DET=detaljer.alle(HER,[OMR])
def groent(a): return (a[...,1]>a[...,0]*1.06)&(a[...,1]>a[...,2]*1.08)
def maal(a):   # almindelig farve, hvis nok af fladen kan ses
    a=a.reshape(-1,3); g=groent(a); return None if len(a)<60 or g.mean()>.5 else np.median(a[~g],0)
def hus(k):
    ud={}; hæt={}; rettet=[]; tvivl=[]
    for j,d in enumerate(H[k]['dele']):
        if 'z' not in d or not d.get('f') or len(d['p'])!=8 or d['t'] not in('flad','saddel','valm','ensidig') or Polygon(np.array(d['p']).reshape(-1,2)/10).area<12: continue
        ting=[(i,q) for i,q in enumerate(DET.get(k,{}).get('dele',{}).get(str(j),{}).get('paa_taget',[])) if q[0]=='haette']; fæl=d['f']==FAELLES; a,x0,y0=A.tagfoto(d,st=.1,kant=0); a=a.astype(float); b=a[3:-3,3:-3]; n=b.shape[0]; flad=d['t']=='flad'
        S_=[c for q in([b] if d['t'] in('flad','ensidig') else [b[:int(n*.45)],b[int(n*.55):]]) for c in[maal(q)] if c is not None]
        if not S_: continue
        c=max(S_,key=lambda q:q.mean()); lys=1.04 if flad else 1.14; nu=sk.frem(rgb(d['f']),lys); D=c-nu; l=abs(D.mean()); kulør=np.abs(D-D.mean()).max(); uro=b.mean(-1).std()
        if c.mean()>62 and not(c[1]>c[0]*1.02 and c[1]>c[2]*1.02 and c.mean()<140) and (fæl and (l>5 or kulør>5) or uro<18 and (l>(15 if flad else 28) or kulør>12)): ud[str(j)]=sk.hx(sk.bag(c,lys)); rettet.append(c)
        elif c.mean()>62 and uro<32 and l>8: tvivl.append((j,c,lys))
        for i,q in ting:   # en hætte er lys, når der er en lys plet dér, hvor den er læst
            X,Y=int((q[1]-x0)/.1),a.shape[0]-int((q[2]-y0)/.1); r=a[max(0,Y-6):Y+7,max(0,X-6):X+7].mean(-1)
            if r.size>60 and (r>np.median(r)+38).sum()>=4: hæt.setdefault(str(j),[]).append(i)
    for j,c,lys in tvivl:   # taget følger et andet tag på huset, når de har samme farve på fotoet
        if any(np.abs(c-q).max()<14 for q in rettet): ud[str(j)]=sk.hx(sk.bag(c,lys))
    return k,ud,hæt
if __name__=='__main__':
    T=time.time(); noegle(); os.makedirs(f'{HER}/tagfarver',exist_ok=True); L=ARG or sorted(H)
    with ThreadPoolExecutor(6) as ex: R=list(ex.map(hus,L))
    for n,f in((1,f'{HER}/tagfarver/{OMR}.json'),(2,f'{HER}/tagfarver/{OMR}_haetter.json')):
        F=json.load(open(f)) if os.path.exists(f) and ARG else {}; [F.pop(r[0],None) for r in R]; F.update({r[0]:r[n] for r in R if r[n]}); open(f,'w').write('{\n'+',\n'.join(f'"{k}":'+json.dumps(x,separators=(',',':')) for k,x in sorted(F.items()))+'\n}\n'); print(os.path.basename(f),sum(len(x) for x in F.values()),'dele på',len(F),'huse')
    print('hætter i alt',sum(q[0]=='haette' for h in DET.values() for d in h['dele'].values() for q in d.get('paa_taget',[])),'lyse',sum(len(i) for r in R for i in r[2].values()))
    print('fælles farve',FAELLES,sum(d.get('f')==FAELLES for h in H.values() for d in h['dele']),'dele;',round(time.time()-T),'s')
