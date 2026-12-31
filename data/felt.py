# Måler felter fra ende til anden: højder, hække og striber. Kør: python felt.py <by> <område> <felt> [<felt> ...] --noegle <fil>
# Skriv "alle" i stedet for et felt, så tages alle felter med huse eller veje, der ikke er målt endnu. Det kan stoppes og startes igen. Et felt tager cirka et halvt minut.
import sys,time,subprocess,gzip,glob
from concurrent.futures import ThreadPoolExecutor
from foto import *
LOFT=3e9   # så meget må de hentede fotos fylde. De ældste slettes først
def ryd():
    F=[]
    for p in glob.glob(RAA+'fotolager/*.npy'):   # en fil kan nå at blive flyttet af en anden tråd, mens der ryddes
        try: F.append((os.path.getmtime(p),os.path.getsize(p),p))
        except OSError: pass
    F.sort(); n=sum(f[1] for f in F)
    for _,s,p in F:
        if n<LOFT: break
        try: os.remove(p); n-=s
        except FileNotFoundError: pass
def alle():   # felter med huse eller asfalt
    n=int(BRED//FELT); T=np.zeros((n,n)); H=json.load(open(f'{HER}/huse/{OMR}.json',encoding='utf8'))['huse']; J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz'))
    P=[(sum(d['p'][0]/10 for d in h['dele'])/len(h['dele']),sum(d['p'][1]/10 for d in h['dele'])/len(h['dele']),9) for h in H.values()]
    for r in J['vejnet'].get('asfalt',[]):
        p=np.array(r[0]).reshape(-1,2)
        for a,b in zip(p,np.roll(p,-1,0)): k=max(1,int(np.hypot(*(b-a))//5)); P+=[(*(a+(b-a)*t/k),1) for t in range(k)]
    for x,y,v in P:
        i,j=int((x-GX)//FELT),int((y-GY)//FELT)
        if 0<=i<n and 0<=j<n: T[i,j]+=v
    return [f'{i}_{j}' for i in range(n) for j in range(n) if T[i,j]>=9 and not faerdig(f'{i}_{j}')]
def faerdig(navn):
    p=f'{HER}/felter/{OMR}/{navn}.json'
    if not os.path.exists(p): return False
    d=json.load(open(p)); return 'haekke' in d and 'maerker' in d
def koer(script,navn,noegle_=True,**miljoe):
    r=subprocess.run([sys.executable,f'{HER}/{script}.py',BY,OMR,navn,*(['--noegle',NFIL] if noegle_ and NFIL else [])],capture_output=True,text=True,env={**os.environ,**miljoe}); ud=[l for l in (r.stdout+r.stderr).splitlines() if l.strip()]; return r.returncode==0,(ud or [''])[-1]
def rest(navn):
    a=koer('haekke',navn,False); b=koer('maerker',navn,SAMTIDIGE='3'); return a,b
if __name__=='__main__':
    navne=alle() if ARG==['alle'] else ARG; T=time.time(); fejl=[]; print(len(navne),'felter',flush=True); vent=None
    with ThreadPoolExecutor(1) as ex:   # mens ét felt får målt højder, får feltet før hække og striber
        for k,navn in enumerate(navne):
            ok,t=koer('hoejder',navn); ryd()
            if vent:
                for o,s in vent[1].result(): print('  ' if o else '  FEJL',s,flush=True); fejl+=[] if o else [vent[0]]
            vent=(navn,ex.submit(rest,navn)) if ok else None
            if not ok: print('  FEJL',navn,t,flush=True); fejl.append(navn)
            print(f'{k+1}/{len(navne)}',navn,round(time.time()-T),'s',flush=True)
        if vent:
            for o,s in vent[1].result(): print('  ' if o else '  FEJL',s,flush=True); fejl+=[] if o else [vent[0]]
    print('færdig',len(navne)-len(set(fejl)),'af',len(navne),'fejl:',sorted(set(fejl)))
