# Vejens ting fra statens kort, og fortovets belægning målt på luftfotoet.
# Kør: python vejting.py <by> <område>
# Læser statens kortfil (GeoDanmark, hentet af bygninger.py): heller, riste ved kantstenen, lygtemaster og foden af bump. Læser også den målte jord (data/jord/<område>.json.gz) og luftfotoet (data/raa/<by>/orto).
# Fortovets slags måles for hver 6 meter langs kantstenen: lyse fliser (f), asfalt som kørebanen (a) eller græs (g: en rabat, ikke et fortov).
# Skriver data/veje/<område>_ting.json. vejflader.py bruger den. Filen skrives forfra ved hver kørsel: rettelser i hånden skrives i data/veje/<område>_ret.json. Se data/VEJE.md.
import sys,os,json,gzip,math,collections
import numpy as np
BY,OMR=sys.argv[1:3]; _a=sys.argv; sys.argv=['tegn.py',BY,OMR]; import tegn,hent_geo as hg; sys.argv=_a
from shapely.geometry import Polygon,LineString,Point,box
from shapely.ops import unary_union,linemerge,polygonize
from shapely import contains_xy
from scipy.ndimage import map_coordinates,median_filter
HER=os.path.dirname(os.path.abspath(__file__)); ST=tegn.ST
def kantsten(F,A):   # fortovets kant mod kørebanen som linjer med fortovet til venstre
    K=F.boundary.intersection(A.buffer(.25)); K=linemerge([e for e in getattr(K,'geoms',[K]) if e.geom_type=='LineString' and e.length>0]); ud=[]
    for l in getattr(K,'geoms',[K]):
        if l.geom_type!='LineString' or l.length<3: continue
        c=np.array(l.coords); m=l.interpolate(l.length/2); q=l.interpolate(min(l.length,l.length/2+.3)); n=np.array([-(q.y-m.y),q.x-m.x]); n/=max(np.hypot(*n),1e-6)
        ud.append(c if F.contains(Point(m.x+n[0]*.4,m.y+n[1]*.4)) else c[::-1])
    return ud
def farver(P):   # fotoets farve i en række punkter: rød, grøn, blå, og fotoets klasse i punktet (tegn.SKYGGE, tegn.PLANTE, tegn.HUS)
    x0,y0=np.floor(P.min(0))-2; x1,y1=np.ceil(P.max(0))+2; W=math.ceil(max(x1-x0,y1-y0)/ST)*ST; f=tegn.hent(x0,y0,x0+W,y0+W).astype(np.float32); k=tegn.klas(x0,y0,W); i,j=((P[:,1]-y0)/ST).astype(int),((P[:,0]-x0)/ST).astype(int)
    return f[i.clip(0,f.shape[0]-1),j.clip(0,f.shape[1]-1),:3],k[i.clip(0,k.shape[0]-1),j.clip(0,k.shape[1]-1)]
def fortov(K,F):   # slags for hver 6 meter langs kantstenen: f = lyse fliser, a = asfalt som kørebanen, g = græs (en rabat, ikke et fortov), ? = skjult af skygge eller træer
    ud=[]; skjult=tegn.SKYGGE|tegn.HUS
    for c in K:
        l=LineString(c); ud_=[]
        for s in np.arange(3,max(3.1,l.length-2),6):
            p=np.array(l.interpolate(s).coords[0]); a,b=np.array(l.interpolate(max(0,s-2.5)).coords[0]),np.array(l.interpolate(min(l.length,s+2.5)).coords[0]); u=(b-a)/max(np.hypot(*(b-a)),1e-6); n=np.array([-u[1],u[0]]); la=np.arange(-2.4,2.5,.2)
            ind=np.array([p+u*x+n*y for x in la for y in np.arange(.5,1.81,.2)]); ind=ind[contains_xy(F,ind[:,0],ind[:,1])]; ude=np.array([p+u*x-n*y for x in la for y in np.arange(.6,1.61,.25)])
            if len(ind)<12: continue
            fi,ki=farver(ind); fu,ku=farver(ude); si,su=(ki&(skjult|tegn.PLANTE))>0,(ku&(skjult|tegn.PLANTE))>0; groen=float(((ki&tegn.PLANTE)>0)[(ki&skjult)==0].mean()) if ((ki&skjult)==0).sum()>10 else -1
            if groen>.5: ud.append([round(float(p[0]),1),round(float(p[1]),1),'g',0,0,round(groen,2)]); continue
            if (~si).sum()<10 or (~su).sum()<10: ud.append([round(float(p[0]),1),round(float(p[1]),1),'?',0,0,round(groen,2)]); continue
            fu=fu[~su]; gu=fu.mean(1); fu=fu[gu<np.median(gu)+8]   # hvide striber på kørebanen (kantlinje, cykelbane) tæller ikke med, ellers ser kørebanen lysere ud, end den er
            mi,mu=np.median(fi[~si],0),np.median(fu,0); lys=float(mi.mean()-mu.mean()); roed=float((mi[0]-mi[2])-(mu[0]-mu[2]))
            ud.append([round(float(p[0]),1),round(float(p[1]),1),'a' if lys<3 else 'f',round(lys),round(roed),round(groen,2),len(ud_),float(s)]); ud_.append(len(ud)-1)
        # lysheden svinger fra punkt til punkt (biler, slid, striber). Belægningen skifter sjældent midt på en strækning, så hvert punkt får midterværdien af punkterne 30 m til hver side på samme kantsten
        m=[ud[i] for i in ud_ if ud[i][2] in('a','f')]
        for e,v in zip(m,[float(np.median([q[3] for q in m if abs(q[7]-e[7])<=30])) for e in m]): e[2]='a' if v<3 else 'f'
    return ud
def main():
    J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0); F=unary_union([fl(r) for r in J['vejnet'].get('fortov',[])]); A=unary_union([fl(r) for r in J['vejnet'].get('asfalt',[])]); x0,y0,br=tegn.X0,tegn.Y0,tegn.BR; R=box(x0,y0,x0+br,y0+br)
    lag=lambda n:[e for g,_ in hg.kortfil(OMR,n) for e in getattr(g,'geoms',[g]) if e.intersects(R)]
    he=[p for l in lag('helle') for p in (polygonize([l]) if l.is_ring else [Polygon(l.coords)] if len(l.coords)>3 and Point(l.coords[0]).distance(Point(l.coords[-1]))<1.5 else []) if 2<p.area<2500 and A.buffer(.5).contains(p.representative_point())]   # kun heller, der ligger i kørebanen
    pk=lambda n:[[round(g.x,2),round(g.y,2)] for g in lag(n) if g.geom_type=='Point']; K=kantsten(F,A); fo=fortov(K,F)
    ud=dict(kilde='Heller, riste, master og bump: GeoDanmark (CC BY 4.0). Fortovets slags er målt på Skråfotos lodrette billeder (Skråfoto 2025, DMI, Kort og Grunddata, CC BY 4.0).',heller=[np.round(np.array(p.exterior.coords)[:-1],2).ravel().tolist() for p in he],riste=pk('nedloebsrist'),master=pk('mast'),
        bump=[np.round(np.array(l.coords),2).ravel().tolist() for l in lag('chikane') if l.geom_type=='LineString'],fortov=[q[:3] for q in fo])
    json.dump(ud,open(f'{HER}/veje/{OMR}_ting.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':')); print('heller',len(ud['heller']),'riste',len(ud['riste']),'master',len(ud['master']),'bump',len(ud['bump']),'fortov-punkter',len(fo),collections.Counter(q[2] for q in fo)); return fo
if __name__=='__main__': main()
