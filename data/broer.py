# Finder broerne i et målt område og måler, hvor de begynder og ender. Kør: python broer.py <by> <område>     (få sekunder, kræver ingen nøgle)
# Hvilke veje og stier der er en bro, står i OpenStreetMap (bridge). Broens kanter står i statens kort (GeoDanmark, bygvaerk): en streg på hver side, der knækker udad ved hver ende, hvor væggen fortsætter langs bredden.
# Det stykke af stregen, der ligger tættest på vejen, er selve åbningen. Dér skal der være hul under broen.
# Resultat: data/veje/<område>_broer.json. vejhoejde.py lader vejen på broen være med at løfte jorden, hul() her graver åbningen ud, og side/by.js (lavBroer) tegner dækket, væggene og rækværket.
# Hvordan en bro ser ud, kan ingen af kortene sige. Se den på et skråfoto, og skriv det i <område>_ret.json: "broer": {"<nummer i OpenStreetMap>": {"stil": "gitter"}}. Se data/VEJE.md.
import sys,os,json,gzip,math
import numpy as np
from shapely.geometry import Polygon,LineString,Point
from shapely.ops import unary_union
from shapely import contains_xy
HER=os.path.dirname(os.path.abspath(__file__))
ENDE=3.3   # meter: så langt rækker dækket ind over land i hver ende. Terrænet på siden har et punkt for hver 1,5 m og kan ikke være lodret, så skråningen gemmes under dækket
TYK=dict(beton=.95,gitter=.35,hvid=.5,trae=.18)
def find(BY,OMR):
    sys.argv=['hent_geo.py',BY]; import hent_geo as hg; import vejhoejde as vh
    br={e['id'] for e in json.load(gzip.open(f'{HER}/raa/{BY}/land.json.gz'))['elements'] if e.get('tags',{}).get('bridge','no')!='no'}; V=json.load(open(f'{HER}/veje/{OMR}.json',encoding='utf8'))['veje']; J=json.load(gzip.open(f'{HER}/jord/{OMR}.json.gz')); x0,y0,b=J['felt']
    p=f'{HER}/veje/{OMR}_ret.json'; R=(json.load(open(p,encoding='utf8')) if os.path.exists(p) else {}).get('broer',{}); BV=[np.array([c[:2] for c in e.coords]) for g,_ in hg.kortfil(OMR,'bygvaerk') for e in getattr(g,'geoms',[g]) if e.geom_type=='LineString']; L=[LineString(v['linje']) for v in V]; ud=[]
    for i,v in enumerate(V):
        if v['id'] not in br or v['type']=='steps': continue
        a,c=np.array(v['linje'][0],float),np.array(v['linje'][-1],float); l=np.hypot(*(c-a)); m=(a+c)/2
        if not(x0<m[0]<x0+b and y0<m[1]<y0+b) or l<2: continue
        u=(c-a)/l; n=np.array([-u[1],u[0]]); h=vh.halv(v); S={}
        for q in BV:   # broens kanter: den nærmeste streg på hver side
            d=(q-m)@n; s=(q-m)@u
            if abs(s).min()>l/2 or abs(d).min()>h+9 or np.sign(d).min()!=np.sign(d).max(): continue
            inde=abs(d)<abs(d).min()+.9; lag=np.flatnonzero(inde); sg=int(np.sign(d[0]))
            if len(lag)<2 or np.ptp(s[lag])<2: continue
            if sg not in S or abs(d).min()<S[sg][2]: S[sg]=[float(s[lag].min()),float(s[lag].max()),float(abs(d).min()),float(np.median(abs(d[lag])))]
        under=[j for j in range(len(V)) if j!=i and vh.slags(V[j]) in('vej','ind','sti') and L[j].crosses(L[i].buffer(.1)) and L[i].crosses(L[j]) and not {tuple(p) for p in v['linje']}&{tuple(p) for p in V[j]['linje']}]
        sti=vh.slags(v)=='sti'; r=dict(id=v['id'],vej=not sti,under='vej' if under else 'vand' if len(S)==2 else 'jord')
        if len(S)==2: vn,ho=S[1],S[-1]; r['halv']=[round(vn[3],2),round(ho[3],2)]; A=[[vn[0],vn[1]],[ho[0],ho[1]]]
        else: r['halv']=[.6,.6] if sti else [h+1,h+1]; A=[[-l/2,l/2]]*2
        if under:   # åbningen følger den nederste vej, også når den går skråt under broen
            j=under[0]; w=vh.halv(V[j])+2.2; pt=L[i].intersection(L[j]); pt=np.array((pt if pt.geom_type=='Point' else pt.centroid).coords[0]); s=L[j].project(Point(pt)); e=np.array(L[j].interpolate(s+2).coords[0])-np.array(L[j].interpolate(s-2).coords[0]); e/=np.hypot(*e); en=np.array([-e[1],e[0]]); g=abs(u@en); s0=(pt-m)@u; f=lambda d:s0+d*(e@u)/(e@n)
            A=[[f(d)-w/g,f(d)+w/g] for d in(r['halv'][0],-r['halv'][1])]; r['laas']=V[j]['id']
        r['stil']=R.get(str(v['id']),{}).get('stil') or ('trae' if r['under']=='jord' else 'gitter' if sti else 'beton'); P=lambda s,d:[round(float(t),2) for t in m+u*s+n*d]
        r['hul']=[P(A[0][0],r['halv'][0]),P(A[0][1],r['halv'][0]),P(A[1][1],-r['halv'][1]),P(A[1][0],-r['halv'][1])]   # venstre side fra start til slut, højre side tilbage
        t=ENDE if r['under']!='jord' else .2; dd=(r['halv'][0]-r['halv'][1])/2; r['p']=[*P(min(A[0][0],A[1][0])-t,dd),*P(max(A[0][1],A[1][1])+t,dd)]; r['b']=round(sum(r['halv'])/2,2); r['tyk']=TYK[r['stil']]; del r['halv']; ud.append(r)
    return ud
def flade(r,bag=1.7):   # åbningen under broen. Den går 1,7 m ind bag væggene, hvor dækket skjuler skråningen, og et stykke ud på hver side
    q=np.array(r['hul']); p=np.array(r['p']).reshape(2,2); u=(p[1]-p[0])/np.hypot(*(p[1]-p[0])); n=np.array([-u[1],u[0]]); b,d=bag,7. if r['under']=='vand' else 1.
    return Polygon([q[0]-u*b+n*d,q[1]+u*b+n*d,q[2]+u*b-n*d,q[3]-u*b-n*d])
def hul(br,X,Y,g,vand,jord0=None):   # graver åbningen ud i nettet og giver hver bro sin højde. vand: [(flade, vandets højde)]
    st=X[0,1]-X[0,0]; H=lambda x,y:float(g[min(g.shape[0]-1,max(0,round((y-Y[0,0])/st))),min(g.shape[1]-1,max(0,round((x-X[0,0])/st)))]); ud=[]
    for r in br:
        p=np.array(r['p']).reshape(2,2); u=(p[1]-p[0])/np.hypot(*(p[1]-p[0])); z=[max(H(*(q+s*u*.9)),H(*(q+s*u*2.4))) for q,s in((p[0],-1),(p[1],1))]; q=np.array(r['hul']); r=dict(r); n=np.array([-u[1],u[0]])
        if r['under']=='jord':   # en gangbro af træ ligger lige oven på det våde stykke
            s=np.linspace(0,1,40); top=max(H(*(p[0]+(p[1]-p[0])*t)) for t in s); z=[max(z[0],top)+.06,max(z[1],top)+.06]; r['bund']=round(min(z)-1,2)
        else:
            if r['under']=='vand':
                lv=min(vand,key=lambda w:w[0].distance(Polygon(q)))[1]; bund=lv-2.2
            else: c=q.mean(0); bund=min(H(*(c+n*t)) for t in np.linspace(-r['b'],r['b'],9))
            i=contains_xy(flade(r),X,Y); g[i]=np.minimum(g[i],bund); r['bund']=round(float(bund),2); r['vand']=round(float(lv),2) if r['under']=='vand' else None
        r['z']=[round(float(t),2) for t in z]; ud.append(r)
    return ud
if __name__=='__main__':
    BY,OMR=sys.argv[1:3]; R=find(BY,OMR); json.dump(dict(kilde='Hvilke veje der er en bro: OpenStreetMap (ODbL). Broernes kanter: GeoDanmark (CC BY 4.0).',broer=R),open(f'{HER}/veje/{OMR}_broer.json','w',encoding='utf8'),ensure_ascii=False,separators=(',',':'))
    for r in R: print(r)
