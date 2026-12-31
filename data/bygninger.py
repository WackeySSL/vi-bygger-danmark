# Henter statens opmålte bygninger i et område: omridset af hvert tag med højden på tagkanten (GeoDanmark, CC BY 4.0).
# Kør: python bygninger.py horsens stensballe [fil med nøgle]     Nøglen skal have adgang til Download-API (auth.dataforsyningen.dk/manage/keys). Den bliver ikke gemt.
# Resultatet er data/raa/<by>/geodanmark_<område>.gpkg og bygninger_<område>.json: ringe i meter fra byens midte og højder over havet. De er ikke med i projektet.
import sys,os,json,math,time,struct,sqlite3,hashlib,getpass,urllib.request,urllib.error
import numpy as np
BY,OMR=sys.argv[1:3]; A=sys.argv[:]; sys.argv=A[:2]
import hent_geo as hg
sys.argv=A; RAA=f'{hg.HER}/raa/{BY}/'; GPKG=RAA+f'geodanmark_{OMR}.gpkg'; D='https://download.dataforsyningen.dk'; PROC='danmarks-geografi---geodanmark:a2c2f901'
def spoerg(vej,k,d=None):
    q=urllib.request.Request(D+vej,data=json.dumps(d).encode() if d else None,headers={'Authorization':'Bearer '+k,'Content-Type':'application/json','User-Agent':'vi-bygger-danmark'}); return json.load(urllib.request.urlopen(q,timeout=60))
def hent():
    t=np.load(RAA+f'terraen_{OMR}.npz'); x0,y0,st=float(t['x0']),float(t['y0']),float(t['st']); h,b=t['G'].shape; q=hg.til(np.array([(x,y) for x in(x0-20,x0+(b-1)*st+20) for y in(y0-20,y0+(h-1)*st+20)])); bb=[*np.floor(q.min(0)),*np.ceil(q.max(0))]
    for k in (open(A[3]).read() if len(A)>3 else getpass.getpass('Sæt nøglen ind og tryk Enter (den vises ikke): ')).split():
        try: j=spoerg(f'/processes/{PROC}/execution',k,dict(inputs=dict(area=[dict(bbox=bb,crs='EPSG:25832')],clip='soft',outputCrs='http://www.opengis.net/def/crs/EPSG/0/25832'))); break
        except urllib.error.HTTPError as e:
            if e.code not in(401,403): raise
    else: sys.exit('Ingen af nøglerne har adgang til Download-API.')
    while j['status'] in('accepted','running'): time.sleep(3); j=spoerg('/jobs/'+j['jobID'],k)
    r=spoerg(f"/jobs/{j['jobID']}/results",k)[0]; b=urllib.request.urlopen(r['href'],timeout=300).read()
    if 'sha256:'+hashlib.sha256(b).hexdigest()!=r['checksum']: sys.exit('Filen kom ikke rigtigt igennem. Prøv igen.')
    open(GPKG,'wb').write(b); print('hentet',len(b)//1024,'KB')
def flade(b):   # geopackagens måde at gemme en flade på
    o=8+{0:0,1:32,2:48,3:48,4:64}[(b[3]>>1)&7]; e='<' if b[o] else '>'; t=struct.unpack(e+'I',b[o+1:o+5])[0]; o+=5; d=3 if t>=1000 or t&0x80000000 else 2; n=struct.unpack(e+'I',b[o:o+4])[0]; o+=4; R=[]
    for _ in range(n): m=struct.unpack(e+'I',b[o:o+4])[0]; o+=4; R.append(np.frombuffer(b[o:o+8*d*m],e+'f8').reshape(m,d)); o+=8*d*m
    return R
if __name__=='__main__':
    if not os.path.exists(GPKG): hent()
    c=sqlite3.connect(f'file:{GPKG}?mode=ro',uri=True); ud=[]
    for g,i,ty in c.execute("select geometri,id_lokalid,bygningstype from bygning where status in('Anlagt','Under nedlæggelse','Under anlæg') order by id_lokalid"):
        R=flade(g); r=[np.round(hg.fra(p[:,:2]),2).tolist() for p in R]
        if len(R[0])>3: ud.append(dict(id=i,type=ty,r=r,z=np.round(R[0][:,2],2).tolist()))
    assert len({b['id'] for b in ud})==len(ud); json.dump(dict(kilde='GeoDanmark, CC BY 4.0',huse=ud),open(RAA+f'bygninger_{OMR}.json','w'),separators=(',',':')); print(len(ud),'bygninger')
