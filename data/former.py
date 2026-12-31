# Fælles regneregler for husenes form: bruges af byg.py og tage.py.
import math
import numpy as np
from shapely.geometry import box
def drej(p,v): c,s=math.cos(v),math.sin(v); p=np.asarray(p,float); return np.stack([p[...,0]*c-p[...,1]*s,p[...,0]*s+p[...,1]*c],-1)
def retning(c): d=np.diff(c,axis=0); l=np.hypot(*d.T); a=np.arctan2(d[:,1],d[:,0]); return float(np.angle((l**1.5*np.exp(4j*a)).sum())/4)   # den vej, de fleste vægge går
def snap(v,l,tol=.45):   # hjørner på næsten samme linje rettes ind på linje
    o=np.argsort(v); g=[[o[0]]]
    for i in o[1:]: (g[-1].append(i) if v[i]-v[g[-1][0]]<tol else g.append([i]))
    return np.array([np.average(v[k],weights=l[k]+.1) for k in g])
def net(q,tol=.45):   # felter mellem alle murenes linjer. q er et omrids drejet, så væggene følger x og y; linjer tættere end tol bliver til én
    r=[np.array(s.coords)[:-1] for s in(q.exterior,*q.interiors)]; c=np.concatenate(r); d=np.concatenate([np.roll(s,-1,0)-s for s in r]); d0=np.concatenate([s-np.roll(s,1,0) for s in r]); lx=np.where(abs(d[:,0])<.3*abs(d[:,1]),abs(d[:,1]),0)+np.where(abs(d0[:,0])<.3*abs(d0[:,1]),abs(d0[:,1]),0); ly=np.where(abs(d[:,1])<.3*abs(d[:,0]),abs(d[:,0]),0)+np.where(abs(d0[:,1])<.3*abs(d0[:,0]),abs(d0[:,0]),0)
    xs,ys=snap(c[:,0],lx,tol),snap(c[:,1],ly,tol)
    if min(len(xs),len(ys))<2: return None
    M=np.zeros((len(ys)-1,len(xs)-1),bool)
    for j in range(len(ys)-1):
        for i in range(len(xs)-1): b=box(xs[i],ys[j],xs[i+1],ys[j+1]); M[j,i]=q.intersection(b).area>.5*b.area
    return xs,ys,M
def storste(M,xs,ys):   # alle firkanter, der ikke kan gøres større, med den største først
    h,b=M.shape; S=np.pad(np.cumsum(np.cumsum(M,0),1),((1,0),(1,0))); fuld=lambda i0,j0,i1,j1:S[j1,i1]-S[j0,i1]-S[j1,i0]+S[j0,i0]==(i1-i0)*(j1-j0); ud=[]
    for j0 in range(h):
        for j1 in range(j0+1,h+1):
            i=0
            while i<b:
                if not M[j0:j1,i].all(): i+=1; continue
                k=i
                while k<b and M[j0:j1,k].all(): k+=1
                if not(j0 and fuld(i,j0-1,k,j1)) and not(j1<h and fuld(i,j0,k,j1+1)): ud.append((i,j0,k,j1))
                i=k
    return sorted(ud,key=lambda r:-(xs[r[2]]-xs[r[0]])*(ys[r[3]]-ys[r[1]]))
