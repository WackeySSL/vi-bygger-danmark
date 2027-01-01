# Tjek af vejene: lægger det, kortet vil tegne, oven på luftfotoet (8 cm), så man kan se, om det passer.
# Kør: python vejtjek.py <by> <område> <x> <y> [bredde [højde]] --noegle <fil>     x, y er stedets midte i kortets meter, bredde og højde i meter (40 og 30, hvis de ikke står der)
# Billedet lægges i data/raa/<by>/felter/<område>_vejtjek_<x>_<y>.jpg. Mappen raa/ kommer ikke med i projektet, for luftfotos skal ikke lægges op.
#   rød     striber efter reglerne (data/veje/<område>_striber.json med rettelserne fra <område>_ret.json)
#   blå     kørebanens kant, som den er målt (statens kort)
#   gul     fortovets kant
#   prikker fortovets slags for hver 6 meter: gul = fliser, orange = asfalt, grøn = græs, grå = kunne ikke ses
#   lilla   heller.  hvid streg: foden af et bump.  lyseblå firkant: rist ved kantstenen
# Ligger en rød streg ved siden af den hvide maling på fotoet, er noget galt. Se data/VEJE.md.
import sys,gzip
from foto import *
import maerker as mk, vejflader
from PIL import ImageDraw
from shapely.geometry import Polygon,box
from shapely.ops import unary_union
def main():
    t=[float(a) for a in ARG if a.replace('.','').replace('-','').isdigit()]; cx,cy=t[:2]; bx=t[2] if len(t)>2 else 40.; by=t[3] if len(t)>3 else bx*.75; x0,y0=cx-bx/2,cy-by/2; bb=box(x0,y0,x0+bx,y0+by)
    liste(); noegle(); x,y,O=mk.paa_jorden(x0,y0,bx,by); sc=min(60.,1600/bx); B=Image.fromarray(np.median(O,0).clip(0,255).astype(np.uint8)[::-1]).resize((int(bx*sc),int(by*sc)),Image.BICUBIC).convert('RGB'); d=ImageDraw.Draw(B)
    pt=lambda c:[((a-x0)*sc,(y0+by-b)*sc) for a,b in np.asarray(c,float).reshape(-1,2)]
    def omrids(g,farve,w=2):
        for p in getattr(g,'geoms',[g]):
            if p.geom_type=='Polygon' and not p.is_empty:
                for r in (p.exterior,*p.interiors): d.line(pt(r.coords),fill=farve,width=w)
            elif p.geom_type=='LineString': d.line(pt(p.coords),fill=farve,width=w)
    J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); fl=lambda r:Polygon(np.array(r[0]).reshape(-1,2),[np.array(q).reshape(-1,2) for q in r[1:]]).buffer(0)
    for n,farve in(('asfalt',(40,90,255)),('fortov',(255,220,0))): omrids(unary_union([g for g in map(fl,J['vejnet'].get(n,[])) if g.intersects(bb)]).intersection(bb.buffer(3)),farve)
    fil=lambda n:json.load(open(f'{HER}/veje/{OMR}_{n}.json',encoding='utf8')) if os.path.exists(f'{HER}/veje/{OMR}_{n}.json') else None
    ting,st,_=vejflader.rettet(fil('ting'),fil('striber'),fil('ret'))
    for r in ting.get('heller',[]): omrids(Polygon(np.array(r).reshape(-1,2)),(210,0,210))
    for r in ting.get('bump',[]): d.line(pt(r),fill=(255,255,255),width=1)
    for a,b in ting.get('riste',[]): q=pt([[a,b]])[0]; d.rectangle([q[0]-3,q[1]-3,q[0]+3,q[1]+3],outline=(120,220,255))
    F={'f':(255,220,0),'a':(255,130,0),'g':(40,200,60),'?':(150,150,150)}
    for a,b,s in ting.get('fortov',[]): q=pt([[a,b]])[0]; d.ellipse([q[0]-5,q[1]-5,q[0]+5,q[1]+5],fill=F.get(s,(0,0,0)),outline=(0,0,0))
    n=0
    for flader,fod in vejflader.efter_reglen(st or {}):
        if fod.is_empty or not fod.intersects(bb): continue
        for p in flader: omrids(p,(255,0,0),1); n+=1
    ud=f'{RAA}felter/{OMR}_vejtjek_{round(cx)}_{round(cy)}.jpg'; os.makedirs(os.path.dirname(ud),exist_ok=True); B.save(ud,quality=90); print(ud,B.size,'striber efter reglerne:',n)
if __name__=='__main__': main()
