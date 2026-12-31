# Kronernes og hækkenes farve på fotoet. Kør: python loev.py <by> <område>     (efter felt.py; bruger de rå felter i data/raa/<by>/felter/)
# Hver plante har én af områdets farver. Her måles, hvilken farve planterne med hver farve har på fotoet: medianen af alle træer og buske med den
# farve, og af alle hække med den farve. byg.py regner farven om, så kronen og hækken får fotoets farve på skærmen (skaerm.py).
# Farver med under 25 planter får farven fra en ret linje gennem de andre. Resultat: data/felter/<område>_loev.json
import sys,os,json,glob,collections
from concurrent.futures import ProcessPoolExecutor
import numpy as np
import skaerm
BY,OMR=sys.argv[1:3]; HER=os.path.dirname(os.path.abspath(__file__)); RAA=f'{HER}/raa/{BY}/felter/'; KANT=48; ST=.25
rgb=lambda h:np.array([int(h[i:i+2],16) for i in(1,3,5)],float)
def felt(fil):
    J=json.load(open(fil)); p=RAA+f"{OMR}_{os.path.basename(fil)[:-5]}.npz"
    if 'traeer' not in J or not os.path.exists(p): return []
    f=np.load(p); O=f['O'][KANT:-KANT,KANT:-KANT].astype(float); n=len(O); x0,y0=f['x'][KANT]-ST/2,f['y'][KANT]-ST/2; plante=((O[...,3]-O[...,0])/(O[...,3]+O[...,0]+8)>.12)&(O[...,:3].mean(-1)>45); yy,xx=np.mgrid[0:n,0:n]; ud=[]
    for x,y,h,r,c,a in J['traeer']:   # kronens midte
        i,j=(x-x0)/ST,(y-y0)/ST; q=max(2.,.5*r/ST)
        if not(q<i<n-q and q<j<n-q): continue
        s=(slice(int(j-q),int(j+q)+1),slice(int(i-q),int(i+q)+1)); m=((xx[s]-i)**2+(yy[s]-j)**2<=q*q)&plante[s]
        if m.sum()>=8: ud.append(('trae',J['farver']['traeer'][c],np.median(O[s][m][:,:3],0)))
    for c,w,h,x1,y1,x2,y2 in J['haekke']:   # langs hækkens midte
        k=max(2,int(np.hypot(x2-x1,y2-y1)/.5)); t=(np.arange(k)+.5)/k; px,py=((x1+(x2-x1)*t-x0)/ST).astype(int),((y1+(y2-y1)*t-y0)/ST).astype(int); ok=(px>1)&(px<n-2)&(py>1)&(py<n-2); px,py=px[ok],py[ok]; m=plante[py,px] if len(px) else np.zeros(0,bool)
        if m.sum()>=3: ud.append(('haek',J['farver']['haekke'][c],np.median(O[py,px][m][:,:3],0)))
    return ud
if __name__=='__main__':
    F=sorted(glob.glob(f'{HER}/felter/{OMR}/*.json')); G=collections.defaultdict(list)
    with ProcessPoolExecutor(5) as ex:
        for l in ex.map(felt,F):
            for s,f,c in l: G[s,f].append(c)
    alle=sorted({f for _,f in G}|{f for p in F for q in json.load(open(p)).get('farver',{}).values() for f in q}); ud=dict(antal={},trae={},haek={})
    for s in('trae','haek'):
        M={f:(np.median(G[s,f],0),len(G[s,f])) for f in alle if len(G[s,f])>=25}
        if not M: continue
        X=skaerm.lin(np.array([rgb(f) for f in M])/255); Y=skaerm.lin(np.array([m for m,_ in M.values()])/255); W=np.array([n for _,n in M.values()],float)**.5; ab=[np.polyfit(X[:,c],Y[:,c],1,w=W) if len(M)>2 else (1.,0.) for c in range(3)]
        for f in alle: ud[s][f]=skaerm.hx(M[f][0] if f in M else 255*skaerm.srgb(np.clip([np.polyval(ab[c],skaerm.lin(rgb(f)/255)[c]) for c in range(3)],0,1))); ud['antal'][f]=ud['antal'].get(f,0)+len(G[s,f])
        print(s,sum(len(G[s,f]) for f in alle),'målt;',len(M),'af',len(alle),'farver har 25 planter eller flere')
    json.dump(ud,open(f'{HER}/felter/{OMR}_loev.json','w'),indent=0); print('gemt',f'felter/{OMR}_loev.json')
