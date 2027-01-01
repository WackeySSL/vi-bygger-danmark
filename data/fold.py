# Folder vægge ud: hver væg ses lige forfra med mål i meter langs bunden og op ad siden. Kør: python fold.py <by> <område> <hus> <del>:<side> [<del>:<side> ...] --noegle <fil>
# Brug det til vægge inde i en gård, hvor arket er for småt: dørenes plads, gulvene på en svalegang og afstanden mellem ens boliger kan læses direkte.
# Ting foran væggen (rækværk, tage, tårne) ligger også i billedet, men de er forskudt og kan ikke måles her. Billedet lægges i data/raa/<by>/ark/fold_<hus>.jpg
import ark as A
from ark import *
def vaeg(d,side,jord,st=.03,op=10.):
    p=np.array(d['p']).reshape(-1,2)/10; a,b=p[side],p[(side+1)%len(p)]; L=np.hypot(*(b-a)); u=(b-a)/L; ud=np.array([u[1],-u[0]])   # ud: væggens retning udad
    ret=('north' if ud[1]<0 else 'south') if abs(ud[1])>abs(ud[0]) else ('west' if ud[0]>0 else 'east'); m=(a+b)/2
    X,Z=np.meshgrid(np.arange(0,L,st),np.arange(min(op,d['z']/10-jord+.6),-.3,-st)); e=hg.til((a+X[...,None]*u).reshape(-1,2)); E,N=e[:,0].reshape(X.shape),e[:,1].reshape(X.shape)
    k=sorted((np.hypot(E.mean()-c[0],N.mean()-c[1]),f['id'],f) for f in FF if f['properties']['direction']==ret for c in[f['properties']['pers:perspective_center']] if ser(f,float(E.mean()),float(N.mean()),jord,200))
    if not k: return None
    s=foto(k[0][2]); U,V=s.ret(E,N,Z+jord); u0,v0=math.floor(U.min())-2,math.floor(V.min())-2; im=s.klip(u0,v0,math.ceil(U.max())+3,math.ceil(V.max())+3).astype(np.float32); o=np.stack([map_coordinates(im[...,c],[V-v0,U-u0],order=1,mode='nearest') for c in range(3)],-1)
    o=Image.fromarray(np.clip(o*(150/max(60,np.median(o))),0,255).astype(np.uint8)).resize((X.shape[1]*3//2,X.shape[0]*3//2)); g=ImageDraw.Draw(o); q=st/1.5; top=Z[0,0]
    for i in range(0,int(L)+1,2): g.line([(i/q,0),(i/q,8)],fill='yellow'); g.text((i/q+2,0),str(i),fill='yellow',font=FT)
    for i in range(0,int(top)+1): y=(top-i)/q; g.line([(0,y),(10,y)],fill='yellow'); g.text((12,y-7),str(i),fill='yellow',font=FT)
    return o
if __name__=='__main__':
    noegle(); k=ARG[0]; D=H[k]['dele']; al=np.concatenate([np.array(d['p']).reshape(-1,2)/10 for d in D]); jo=float(hoejde(*((al.min(0)+al.max(0))/2))); R=[r for a in ARG[1:] for r in[vaeg(D[int(a.split(':')[0])],int(a.split(':')[1]),jo)] if r is not None]
    if not R: raise SystemExit('ingen fotos ser væggene')
    W=Image.new('RGB',(max(r.width for r in R),sum(r.height+6 for r in R))); y=0
    for r in R: W.paste(r,(0,y)); y+=r.height+6
    fn=f'{HER}/raa/{sys.argv[1]}/ark/fold_{k}.jpg'; W.save(fn,quality=90); print('jorden',round(jo,1),'taget',[round(D[int(a.split(":")[0])]['z']/10-jo,1) for a in ARG[1:]],os.path.relpath(fn,HER))
