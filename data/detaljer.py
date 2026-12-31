# Læste huse (data/detaljer/*.json): vinduer, døre, porte og tag, som er læst på skråfoto efter data/OPSKRIFT.md. Bruges af byg.py og tjek.py.
import os,json,glob
MUR=dict(roed='#9c6b5a',gul='#bba27a',brun='#80675a',hvid='#e4e1da',graa='#9b9a96',sort='#303234',blaa='#93a6b6',groen='#6d7c69')
RAMME=dict(hvid='#ecebe6',sort='#26282a',graa='#8b8e90',brun='#5b4031',roed='#7e3529')
MATERIALE=dict(sten=1,puds=2,trae=3); TAG=dict(tegl=1,plader=2,pap=3,staal=4,straa=5,glas=4)
AABNING=dict(vindue=0,doer=1,glasdoer=2,port=3,aaben=4); PAA_TAGET=dict(skorsten=0,haette=1,ovenlys=2,ventilation=3)
def alle(her,omraader):   # alle læste huse i de målte områder
    ud={}
    for o in omraader:
        for f in sorted(glob.glob(f'{her}/detaljer/{o}/*.json')): ud.update(json.load(open(f,encoding='utf8')))
    return ud
def aab(q):   # felter vandret og lodret, og en egen farve på rammen
    f=[v for v in q if isinstance(v,str)]; n=[v for v in q if not isinstance(v,str)]
    return [*n,*[0]*(2-len(n)),RAMME.get(f[0],MUR.get(f[0]))] if f else n
def kort(hus,d):   # det, siden skal bruge, i korteste form
    r=lambda q:[round(float(v),2) for v in q]
    ud=dict(m=MATERIALE.get(d.get('slags'),2),k=TAG.get(d.get('tag'),1),r=RAMME.get(hus.get('ramme'),'#ecebe6'),v=[[q[0],*r(q[1:5]),AABNING[q[5]],*aab(q[6:])] for q in d.get('aabninger',[])])
    if d.get('stolper'): ud['o']=MUR.get(d.get('mur'),'#e4e1da')   # tag på stolper: farven på stolper og tagkant
    if d.get('paa_taget'): ud['t']=[[PAA_TAGET[q[0]],*r(q[1:])] for q in d['paa_taget']]
    if d.get('gavl'): ud['g']=[MUR[d['gavl'][0]],MATERIALE[d['gavl'][1]]]
    if d.get('sider'): ud['s']={k:[MUR[f],MATERIALE[m]] for k,(f,m) in d['sider'].items()}
    return ud
