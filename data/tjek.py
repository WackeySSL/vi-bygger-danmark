# Prøver, om de læste huse og de målte felter er i orden, og retter det, vi altid ved. Kør: python tjek.py <område> [felt] [ret]     Uden felt prøves alle felter
# Kør: python tjek.py <område> status     Viser, hvor mange huse der er i hvert felt, og hvad der er lavet
# Med "ret" til sidst gemmes rettelserne: døre står på jorden, og et vindue, der går op til tagkanten, slutter ved 2,1 m, fordi tagkanten skjuler toppen på fotoet.
import sys,os,json,glob,math
from detaljer import *
HER=os.path.dirname(os.path.abspath(__file__))
def tjek(ud,H):
    fejl=[]
    for k,h in ud.items():
        def f(t): fejl.append(f'{k}: {t}')
        if k not in H: f('huset findes ikke i området'); continue
        if not isinstance(h.get('dele'),dict): f('mangler "dele"'); continue
        if h.get('ramme','hvid') not in RAMME: f(f'ukendt farve på ramme: {h["ramme"]}')
        if set(h)-{'ramme','dele'}: f(f'ukendte felter: {sorted(set(h)-{"ramme","dele"})}. Skriv kun om bygningen')
        for j in range(len(H[k]['dele'])):
            if str(j) not in h['dele']: f(f'del {j} mangler')
        for j,d in h['dele'].items():
            if not j.isdigit() or int(j)>=len(H[k]['dele']): f(f'del {j} findes ikke'); continue
            if d.get('udgaar'): continue
            if d.get('stolper') and d.get('aabninger'): f(f'del {j}: et tag på stolper har ingen åbninger')
            m=H[k]['dele'][int(j)]; p=list(zip(m['p'][::2],m['p'][1::2])); L=[math.dist(p[i],p[(i+1)%len(p)])/10 for i in range(len(p))]
            for felt,liste in(('mur',MUR),('slags',MATERIALE),('tag',TAG)):
                if d.get(felt) not in liste: f(f'del {j}: {felt} skal være en af {", ".join(liste)}')
            for s,q in d.get('sider',{}).items():
                if not s.isdigit() or int(s)>=len(p) or len(q)!=2 or q[0] not in MUR or q[1] not in MATERIALE: f(f'del {j}: forkert side {s}: {q}')
            if 'gavl' in d and (len(d['gavl'])!=2 or d['gavl'][0] not in MUR or d['gavl'][1] not in MATERIALE): f(f'del {j}: forkert gavl: {d["gavl"]}')
            ny=[]
            for o in d.get('aabninger',[]):
                if len(o)<6 or o[5] not in AABNING or not all(isinstance(v,(int,float)) for v in o[:5]): f(f'del {j}: forkert åbning {o}'); continue
                s,x,y,b,hh,t=o[:6]; top=y+hh
                if s>=len(p): f(f'del {j}: side {s} findes ikke'); continue
                if x<-.6 or x+b>L[s]+.6: f(f'del {j} side {s}: {t} fra {x} til {x+b:.1f} m ligger uden for væggen, som er {L[s]:.1f} m')
                if not .25<=b<=(L[s]+.6) or not .25<=hh<=6: f(f'del {j} side {s}: {t} på {b} gange {hh} m')
                for q in ny:
                    if q[0]==s and min(q[1]+q[3],x+b)-max(q[1],x)>.5*min(b,q[3]) and min(q[2]+q[4],top)-max(q[2],y)>.5*min(hh,q[4]): f(f'del {j} side {s}: {t} ved {x} ligger oven i {q[5]} ved {q[1]}')
                if t!='vindue' and y<.75: y=0
                if 1.75<top<2.5 and y<1.7: top=2.1   # små, høje vinduer beholder deres mål
                x0,x1=max(.1,x),min(L[s]-.1,x+b); ny.append([s,round(x0,2),round(y,2),round(x1-x0,2),round(top-y,2),t,*o[6:]])
            d['aabninger']=ny
            for q in d.get('foran',[]):
                if len(q)!=8 or q[6] not in FORAN or q[7] not in MUR or not all(isinstance(v,(int,float)) for v in q[:6]) or not 0<=q[0]<len(p): f(f'del {j}: forkert ting foran væggen {q}')
                elif q[1]<-.6 or q[1]+q[3]>L[q[0]]+.6 or not .05<=q[4]<=3 or not .2<=q[5]<=4: f(f'del {j} side {q[0]}: {q[6]} ved {q[1]} passer ikke på væggen')
            for q in d.get('paa_taget',[]):
                if q[0] not in PAA_TAGET or len(q) not in(3,5) or not all(isinstance(v,(int,float)) for v in q[1:]) or (q[0]=='ventilation' and len(q)!=5): f(f'del {j}: forkert ting på taget {q}')
                elif len(p)==4 and not(-1<=q[1]<=L[0]+1 and -1<=q[2]<=L[1]+1): f(f'del {j}: {q[0]} ligger uden for taget')
    return fejl
def murfarve(ud,omr,navn):   # murens farve blandes af det læste ord og det målte: ordet giver kuløren, fotoet nuancen
    p=glob.glob(f'{HER}/raa/*/ark/{omr}_{navn}/farver.json')
    if not p: return
    F=json.load(open(p[0]))
    for k,h in ud.items():
        for j,d in h['dele'].items():
            c=F.get(k,{}).get(j); w=MUR.get(d.get('mur'))
            if not c or d.get('mur') not in('roed','gul','brun') or sum(c)<450: continue
            m=sum(c)/3; w=[int(w[i:i+2],16) for i in(1,3,5)]; d['farve']='#'+''.join('%02x'%max(0,min(255,int(.3*w[i]+.7*.8*(m+(c[i]-m)*1.9)))) for i in range(3))
def tjek_felt(J,H):   # hække, planter og striber i et felt
    from shapely.geometry import LineString,Polygon; from shapely import STRtree
    fejl=[]; x,y,b=J['felt']; P=[Polygon(list(zip(d['p'][::2],d['p'][1::2]))).buffer(0) for h in H.values() for d in h['dele'] if len(d['p'])>5]; T=STRtree(P); ude=lambda px,py:not(x-1<=px<=x+b+1 and y-1<=py<=y+b+1)
    for h in J.get('haekke',[]):
        p=h[3:7]; L=math.dist(p[:2],p[2:])
        if len(h)!=7 or ude(*p[:2]) or ude(*p[2:]): fejl.append(f'hæk uden for feltet: {h}'); continue
        if L>b*1.42 or not .3<=h[1]<=4 or not .3<=h[2]<=6: fejl.append(f'hæk på {L:.0f} m, {h[1]} m bred og {h[2]} m høj: {p}')
        l=LineString([[v*10 for v in p[:2]],[v*10 for v in p[2:]]]); g=sum(P[i].buffer(-5).intersection(l).length for i in T.query(l))/10
        if g>1.5: fejl.append(f'hæk går {g:.1f} m gennem et hus: {p}')
    fejl+=[f'plante uden for feltet: {t}' for t in J.get('traeer',[]) if ude(*t[:2])]+[f'stribe uden for feltet: {q[:4]}' for q in J.get('maerker',[]) if ude(sum(q[::2])/len(q[::2]),sum(q[1::2])/len(q[1::2]))]
    return fejl
def status(omr,H):
    N={}
    for h in H.values():
        X=[v for d in h['dele'] for v in d['p'][::2]]; Y=[v for d in h['dele'] for v in d['p'][1::2]]; L=[abs(sum(d['p'][i]*d['p'][(i+3)%len(d['p'])]-d['p'][(i+2)%len(d['p'])]*d['p'][i+1] for i in range(0,len(d['p']),2)))/200 for d in h['dele'] if len(d['p'])>5]; N.setdefault(((min(X)+max(X))/20,(min(Y)+max(Y))/20),[]).append(sum(L)>=30)
    by=next(c for c in (json.load(open(f,encoding='utf8')) for f in glob.glob(f'{HER}/byer/*.json')) if omr in c.get('maalt_jord',[])+c.get('maalte_huse',[])); x0=by['fint_terraen'][(by.get('maalt_jord') or by['maalte_huse']).index(omr)]; x0,y0,x1,y1=x0; F={}
    for (x,y),s in N.items():
        if not(x0<=x<x1 and y0<=y<y1): continue   # huse på kanten hører til naboområdet
        q=F.setdefault((int((x-x0)//250),int((y-y0)//250)),[0,0]); q[0]+=len(s); q[1]+=sum(s)
    print('felt   bygninger  over 30 m2  målt  læste huse')
    for (i,j),(a,b) in sorted(F.items()):
        n=f'{i}_{j}'; p=f'{HER}/detaljer/{omr}/{n}.json'; print(f'{n:6} {a:9} {b:11}  {"ja  " if os.path.exists(f"{HER}/felter/{omr}/{n}.json") else "nej "} {len(json.load(open(p,encoding="utf8"))) if os.path.exists(p) else 0:10}')
    print(len(F),'felter,',sum(a for a,_ in F.values()),'bygninger,',sum(b for _,b in F.values()),'over 30 m2')
if __name__=='__main__':
    if sys.argv[2:]==['status']: status(sys.argv[1],json.load(open(f'{HER}/huse/{sys.argv[1]}.json',encoding='utf8'))['huse']); sys.exit()
    a=[v for v in sys.argv[1:] if v!='ret']; omr=a[0]; H=json.load(open(f'{HER}/huse/{omr}.json',encoding='utf8'))['huse']; n=0; navne=a[1:] or sorted({os.path.basename(f)[:-5] for d in('detaljer','felter') for f in glob.glob(f'{HER}/{d}/{omr}/*.json')})
    for navn in navne:
        fil=f'{HER}/detaljer/{omr}/{navn}.json'
        if os.path.exists(fil):
            try: ud=json.load(open(fil,encoding='utf8'))
            except ValueError as e: print(f'{fil}: er ikke gyldig JSON: {e}'); n+=1; continue
            fejl=tjek(ud,H); n+=len(fejl); print(f'{navn}: {len(ud)} læste huse, {sum(len(d.get("aabninger",[])) for h in ud.values() for d in h.get("dele",{}).values())} åbninger, {len(fejl)} fejl'); [print('  '+e) for e in fejl]
            if 'ret' in sys.argv and not fejl: murfarve(ud,omr,navn); open(fil,'w',encoding='utf8').write('{\n'+',\n'.join(json.dumps(k)+':'+json.dumps(v,ensure_ascii=False,separators=(',',':')) for k,v in ud.items())+'\n}\n')
        fil=f'{HER}/felter/{omr}/{navn}.json'
        if os.path.exists(fil): J=json.load(open(fil)); fejl=tjek_felt(J,H); n+=len(fejl); print(f'{navn}: {len(J.get("haekke",[]))} hække, {len(J.get("traeer",[]))} planter, {len(J.get("maerker",[]))} striber, {len(fejl)} fejl'); [print('  '+e) for e in fejl]
    sys.exit(1 if n else 0)
