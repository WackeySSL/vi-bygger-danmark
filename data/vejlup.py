# Lup til vejene: se nærmere på ét sted, før du tror på en stribe. Tre måder at se på:
#   python vejlup.py <by> <område> foto   <x> <y> [bredde [højde]] --noegle <fil>   de lodrette fotos hver for sig. Lagt oven på hinanden bliver linjer smallere, end de er, og svage streger forsvinder
#   python vejlup.py <by> <område> profil <x> <y> --noegle <fil>                    lyset på tværs af den nærmeste målte linje, ét foto ad gangen: linjens bredde, og hvad der ligger ved siden af den
#   python vejlup.py <by> <område> langs  <x> <y> --noegle <fil>                    lyset i ni spor på langs af den nærmeste punkterede linje: er det én linje eller to side om side?
# x, y er stedet i kortets meter. Linjerne er dem, striber.py har målt (data/raa/<by>/striber_<område>.json), så kør striber.py først.
# Billedet fra "foto" lægges i data/raa/<by>/felter/<område>_vejlup_<x>_<y>.jpg. Mappen raa/ kommer ikke med i projektet, for luftfotos skal ikke lægges op.
# Sådan læses tallene og tegnene står i data/VEJE.md under "Se nærmere på ét sted".
import sys,json
from foto import *
import maerker as mk
from shapely.geometry import LineString,Point
hvad=ARG[0]; tal=[float(a) for a in ARG[1:]]; px,py=tal[:2]; liste(); noegle()
def spor(g,s,T):   # fotoet langs linjen g, ét billede pr. foto: række = sted på langs (s), kolonne = sted på tværs (T, plus er til venstre for linjens retning)
    p=np.array([g.interpolate(x).coords[0] for x in s]); q=np.array([g.interpolate(min(g.length,x+.4)).coords[0] for x in s])-np.array([g.interpolate(max(0,x-.4)).coords[0] for x in s]); q/=np.maximum(np.hypot(*q.T),1e-6)[:,None]; n=np.c_[-q[:,1],q[:,0]]
    cx=p[:,0][:,None]+n[:,0][:,None]*T[None]; cy=p[:,1][:,None]+n[:,1][:,None]*T[None]; x0,y0=np.floor(cx.min())-1,np.floor(cy.min())-1; x,y,O=mk.paa_jorden(x0,y0,np.ceil(cx.max())+1-x0,np.ceil(cy.max())+1-y0)
    return [map_coordinates(o.mean(-1),[(cy-y[0])/mk.ST,(cx-x[0])/mk.ST],order=1) for o in O]
if hvad=='foto':
    bx,by=(tal[2:4]+[12.,8.])[:2] if len(tal)>=4 else (tal[2] if len(tal)>2 else 12.,8.); x,y,O=mk.paa_jorden(px-bx/2,py-by/2,bx,by); sk=max(1,int(min(10,1500/(bx/mk.ST))))
    B=[Image.fromarray(o.clip(0,255).astype(np.uint8)[::-1]).resize((O.shape[2]*sk,O.shape[1]*sk),Image.BICUBIC) for o in O]; W=Image.new('RGB',(B[0].width,sum(b.height for b in B)+8*(len(B)-1)),(255,0,0)); yy=0
    for b in B: W.paste(b,(0,yy)); yy+=b.height+8
    ud=f'{RAA}felter/{OMR}_vejlup_{px:.0f}_{py:.0f}.jpg'; W.save(ud,quality=92); print(ud,W.size,len(O),'fotos under hinanden, nord er op')
elif hvad in('profil','langs'):
    R=[l for l in json.load(open(f'{RAA}striber_{OMR}.json',encoding='utf8')) if hvad=='profil' or not l['ubrudt']]; l=min(R,key=lambda l:LineString(l['punkter']).distance(Point(px,py))); g=LineString(l['punkter']); s0=g.project(Point(px,py))
    print(f"nærmeste linje: {g.distance(Point(px,py)):.1f} m fra stedet, vej {l['vej']}, {l['side']} m fra vejens midte (plus er til venstre), {'ubrudt' if l['ubrudt'] else 'streg %s m for hver %s m'%(l['streg'],l['takt'])}, målt bredde {l.get('bredde_foto')} m, lys over asfalten {l.get('lys_foto')}")
    if hvad=='profil':
        T=np.arange(-1.2,1.2001,.08); print('meter på tværs '+' '.join(f'{e:5.2f}' for e in T))
        for pr in spor(g,np.arange(max(.2,s0-3),min(g.length-.2,s0+3),.1),T): print('lys (0-255)   '+' '.join(f'{e:5.0f}' for e in np.median(pr,0)))
    else:
        T=np.arange(-.32,.3201,.08); print('ét tegn er 0,25 m hen ad linjen. # er maling, + er halvt så lyst, . er asfalt')
        for pr in spor(g,np.arange(max(.2,s0-24),min(g.length-.2,s0+24),.25),T)[:2]:
            b=np.median(pr[:,[0,-1]]); h=np.percentile(pr.max(1),90)-b
            for k in range(len(T)): print(f'{T[k]:6.2f} m  '+''.join('#' if e>b+.5*h else '+' if e>b+.25*h else '.' for e in pr[:,k]))
            print()
else: print('skriv foto, profil eller langs')
