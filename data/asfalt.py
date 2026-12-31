# Mørk asfalt. Kør: python asfalt.py <by> <område>      (efter tegn.py; bruger luftfotoet fra orto.py)
# Grå belægning har én farve i kortet, men en stor p-plads med asfalt er meget mørkere end fliser og gamle indkørsler.
# Her måles farven på luftfotoet for hver grå flade over 150 m2, uden skygge. De mørke, blålige flader får klassen "moerk".
# Små flader måles ikke: tæt på huse er det mørke på fotoet oftest skygge eller et tag, der hælder ind over.
# Gullige mørke flader er lavt vand, jord eller kunstgræs og tages ikke med.
# Resultat: data/felter/<område>_asfalt.json med et punkt inde i hver mørk flade, og fladernes farve på fotoet.
import sys,json,math,os
import numpy as np
BY,OMR=sys.argv[1:3]; sys.argv=['tegn.py',BY,OMR]
import tegn
from shapely.geometry import Polygon
MINDST,MOERK,SKYGGE_L,BLAA=150,146,100,2
def farve(b):   # fladens farve på fotoet: de midterste lysheder, uden skygge
    g=Polygon(np.array(b[1]).reshape(-1,2),[np.array(h).reshape(-1,2) for h in b[2:]]).buffer(0); i=g.buffer(-.6)
    if g.area<MINDST or i.is_empty or i.area<4: return None
    x0,y0,x1,y1=i.bounds; x0=math.floor(x0/.2)*.2-.4; y0=math.floor(y0/.2)*.2-.4; W=math.ceil((max(x1-x0,y1-y0)+.8)/.2)*.2
    f,_,L=tegn.billede(x0,y0,x0+W,y0+W); n=L.shape[0]; z=tegn.raster(i,x0,y0,W)[:n,:n]&((tegn.klas(x0,y0,W)[:n,:n]&tegn.SKYGGE)==0)&(L>74)
    if z.sum()<40: return None
    q=f[z][:,:3]; l=q.mean(1); lo,hi=np.percentile(l,[25,75]); c=np.median(q[(l>=lo)&(l<=hi)],0); p=i.representative_point(); return [round(p.x,1),round(p.y,1),round(g.area)],c
if __name__=='__main__':
    ud=[]; C=[]
    for b in tegn.JO['belaegning']:
        if b[0]!='graa': continue
        r=farve(b)
        if r is None: continue
        p,c=r
        if SKYGGE_L<=c.mean()<MOERK and c[2]-c[0]>=BLAA: ud.append(p); C.append(c)
    if not ud: sys.exit('ingen store flader med mørk asfalt')
    a=np.array([p[2] for p in ud],float); C=np.array(C); foto=[round(float(np.average(C[:,k],weights=a))) for k in range(3)]
    json.dump(dict(foto=foto,punkter=ud),open(f'{tegn.HER}/felter/{OMR}_asfalt.json','w'),indent=0); print(len(ud),'flader med mørk asfalt,',round(a.sum()),'m2, farve på fotoet',foto,' gemt felter/'+OMR+'_asfalt.json')
    x0,y0,_=tegn.JO['felt']; print('mål striberne igen i felterne:',' '.join(sorted({f'{int((x-x0)//250)}_{int((y-y0)//250)}' for x,y,_ in ud})),' (maerker.py; en stor plads kan række ind i nabofeltet)')
