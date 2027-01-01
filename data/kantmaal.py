# Måler kantstenene i Danmarks Højdemodel: hvor meget springer jorden op lige uden for kørebanen?
# Kør: python kantmaal.py <by> <område>     Kræver ingen nøgle. Første gang hentes cirka 50 MB for 3 x 3 km, og de gemmes i data/raa/<by>/
# Højdemodellen er målt med laser fra fly og har ét punkt for hver 40 cm. Den ser jorden under de fleste træer, så den kan svare dér, hvor fotos ikke kan.
# For hver 1,5 m langs kørebanens kant måles springet fra kørebanen (0,5-1,5 m inde på vejen, med vejens fald lagt til) og op til 0,5-0,8 m bag kanten. Hvert sted får midterværdien af de nærmeste 1,5 m til hver side.
# Resultatet er data/veje/<område>_kant.json: [x, y, spring i cm]. vejflader.py bruger det. Filen skrives forfra ved hver kørsel. Se data/VEJE.md.
import sys,os,io,json,gzip,math,time,urllib.request
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from shapely.geometry import Polygon
from shapely.ops import unary_union
A=sys.argv[:]; BY,OMR=A[1:3]; sys.argv=['hent_geo.py',BY]; import hent_geo as hg; sys.argv=A
HER=os.path.dirname(os.path.abspath(__file__)); Z=17; N_=2**Z*512; LA0,LO0=hg.C['midte']; FIL=f'{HER}/raa/{BY}/hoejde17_{OMR}.npz'
px=lambda x:(LO0+np.asarray(x)/hg.KX+180)/360*N_; py=lambda y:(1-np.arcsinh(np.tan(np.radians(LA0+np.asarray(y)/hg.KY)))/np.pi)/2*N_
def hent(x0,y0,b):
    a,c,d,e=int(px(x0-10))//512,int(px(x0+b+10))//512,int(py(y0+b+10))//512,int(py(y0-10))//512; M=np.zeros(((e-d+1)*512,(c-a+1)*512),np.int16)
    def g(t):
        for i in range(4):
            try: return t,np.array(Image.open(io.BytesIO(urllib.request.urlopen(urllib.request.Request(f'https://tiles.mapterhorn.com/{Z}/{t[0]}/{t[1]}.webp',headers={'User-Agent':'vi-bygger-danmark'}),timeout=30).read())).convert('RGB')).astype(np.float32)
            except Exception as ex: fejl=ex; time.sleep(1+i)
        sys.exit(f'Kunne ikke hente højder {t}: {fejl}')
    T=[(x,y) for x in range(a,c+1) for y in range(d,e+1)]
    with ThreadPoolExecutor(6) as ex:
        for (x,y),q in ex.map(g,T): M[(y-d)*512:(y-d+1)*512,(x-a)*512:(x-a+1)*512]=np.round((q[...,0]*256+q[...,1]+q[...,2]/256-32768)*100)
    np.savez_compressed(FIL,M=M,a=a*512,d=d*512); print('hentet',len(T),'fliser',os.path.getsize(FIL)//2**20,'MB')
def hoejder(x0,y0,b):   # højden i cm på vilkårlige steder
    if not os.path.exists(FIL): hent(x0,y0,b)
    q=np.load(FIL); M=q['M'].astype(np.float32); a,d=int(q['a']),int(q['d']); return lambda x,y:map_coordinates(M,[py(y)-d-.5,px(x)-a-.5],order=1,mode='nearest')
def main():
    T0=time.time(); J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); x0,y0,b=J['felt']; H=hoejder(x0,y0,b); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); V=unary_union([fl(r) for r in J['vejnet']['asfalt']]); ud=[]
    for p in getattr(V,'geoms',[V]):
        for n_,r in enumerate((p.exterior,*p.interiors)):
            c=np.array(r.coords) if r.is_ccw==(n_==0) else np.array(r.coords)[::-1]; d=np.r_[0,np.cumsum(np.hypot(*np.diff(c,axis=0).T))]; n=int(d[-1]/.5)   # kørebanen til venstre
            if n<20: continue
            s=np.arange(n)*d[-1]/n; f=lambda s:np.c_[np.interp(s%d[-1],d,c[:,0]),np.interp(s%d[-1],d,c[:,1])]; q=f(s); u=f(s+.6)-f(s-.6); u/=np.maximum(np.hypot(*u.T),1e-6)[:,None]; ude=np.c_[u[:,1],-u[:,0]]
            z=lambda t:H(q[:,0]+ude[:,0]*t,q[:,1]+ude[:,1]*t); i1,i2=(z(-.5)+z(-.7)+z(-.9))/3,(z(-1.1)+z(-1.3)+z(-1.5))/3; h=(z(.5)+z(.65)+z(.8))/3-(i1+(i1-i2)/.6*1.35)
            k=3; w=np.r_[h[-k:],h,h[:k]]; m=np.median(np.lib.stride_tricks.sliding_window_view(w,2*k+1),1)
            ud+=[[round(float(x),1),round(float(y),1),int(round(float(v)))] for x,y,v in np.c_[q,m][::3] if x0<x<x0+b and y0<y<y0+b]
    json.dump(dict(kilde='Danmarks Højdemodel, Klimadatastyrelsen (CC BY 4.0), via Mapterhorn.',kant=ud),open(f'{HER}/veje/{OMR}_kant.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':')); v=np.array([q[2] for q in ud]); print(len(ud),'steder målt; spring over 4 cm',round(float((v>4).mean()*100)),'%;',round(time.time()-T0),'s')
if __name__=='__main__': main()
