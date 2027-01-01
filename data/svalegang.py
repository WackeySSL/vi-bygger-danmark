# Rykker muren ind, hvor en bygnings omrids går uden om en svalegang, og skriver svalegangen i læsningen. Kør: python svalegang.py <område> <fil i detaljer> <hus> <del> <side> <dybde> <gulv> [<gulv> ...] [--raek <fra> <til>]
# Mål er i meter. Gulvene er højden over jorden på hver gang. Omridset i huse/<område>.json bliver mindre, åbningerne på de to nabovægge flytter med,
# og det, der er læst på den gamle væg, slettes: det sad ude i svalegangens forkant. Læs den nye væg bagefter (laes.py eller ark.py).
import sys,os,json,math
HER=os.path.dirname(os.path.abspath(__file__))
def gange(side,L,dyb,gulve,farve='graa',raek=None):   # raek: [fra,til] er stykket med rækværk og søjler. Uden for det støder gangen op til en anden gang eller en mur; højden .05 betyder uden rækværk
    a,b=raek or (0,L); return [[side,round(x,2),g,round(w,2),h,dyb,'svalegang',farve] for g in gulve for x,w,h in((0,a,.05),(a,b-a,1.1),(b,L-b,.05)) if w>.1]
def ryk(d,x,side,dyb,gulve,farve='graa',raek=None):   # d: delen i huse-filen, x: delen i læsningen
    p=[list(q) for q in zip(d['p'][::2],d['p'][1::2])]; n=len(p)
    if n!=4: raise SystemExit('virker kun på dele med fire hjørner')
    a,b,c,e=(p[(side+i)%4] for i in range(4)); L=math.dist(a,b)/10
    for q,til in((a,e),(b,c)): l=math.dist(q,til)/10; q[:]=[round(q[i]+(til[i]-q[i])*dyb/l) for i in(0,1)]
    d['p']=[v for q in p for v in q]; naeste,ud=(side+1)%4,[]
    for o in x.get('aabninger',[]):
        if o[0]==side: continue
        o=list(o)
        if o[0]==naeste: o[1]=round(o[1]-dyb,2)   # denne væg begynder nu længere inde
        l=math.dist(p[o[0]],p[(o[0]+1)%4])/10
        if o[0] in(naeste,(side-1)%4) and not(0<=o[1] and o[1]+o[3]<=l+.1): continue
        ud.append(o)
    x['aabninger']=ud; x['foran']=x.get('foran',[])+gange(side,L,dyb,gulve,farve,raek)
if __name__=='__main__':
    raek=None; i=sys.argv.index('--raek') if '--raek' in sys.argv else 0
    if i: raek=[float(v) for v in sys.argv[i+1:i+3]]; del sys.argv[i:i+3]
    omr,fil,hus,j,side,dyb,*gulve=sys.argv[1:]; hf,df=f'{HER}/huse/{omr}.json',f'{HER}/detaljer/{omr}/{fil}.json'; H=json.load(open(hf,encoding='utf8')); D=json.load(open(df,encoding='utf8'))
    ryk(H['huse'][hus]['dele'][int(j)],D[hus]['dele'][j],int(side),float(dyb),[float(g) for g in gulve],raek=raek)
    linjer=open(hf,encoding='utf8').read().split('\n'); i=next(i for i,l in enumerate(linjer) if l.startswith(f'"{hus}":')); linjer[i]=f'"{hus}": '+json.dumps(H['huse'][hus],ensure_ascii=False,separators=(',',':'))+(',' if linjer[i].endswith(',') else ''); open(hf,'w',encoding='utf8').write('\n'.join(linjer)); open(df,'w',encoding='utf8').write('{\n'+',\n'.join(json.dumps(k)+':'+json.dumps(v,ensure_ascii=False,separators=(',',':')) for k,v in D.items())+'\n}\n'); print('rykket',hus,j,side)
