# Fra fotoets farve til den farve, der skal males i kortet, for at skærmen viser fotoets farve. Bruges af tegn.py, huse.py og mure.py.
# Kortets sol og himmel gør en flade lysere, og skærmens tonekurve (ACES i three.js) trykker de lyse farver sammen. E og S er målt ved at lægge
# 64 kendte farver på en flad mark i kortet kl. 13 og læse dem af på skærmen; modellen rammer dem med under 1 trin i gennemsnit (af 255).
# Ændres lyset i side/by.js (lavHimmel), skal E og S måles igen.
import numpy as np
E=np.array([1.1768,1.1412,1.1596]); S=np.array([.01312,.01261,.01231])   # lys på en vandret flade i sol, og genskin
MI=np.array([[.59719,.35458,.04823],[.07600,.90834,.01566],[.02840,.13383,.83777]]); MO=np.array([[1.60475,-.53108,-.07367],[-.10208,1.10813,-.00605],[-.00327,-.07276,1.07602]])
lin=lambda c:np.where(c>.04045,((c+.055)/1.055)**2.4,c/12.92); srgb=lambda c:np.where(c>.0031308,1.055*np.clip(c,1e-9,None)**(1/2.4)-.055,12.92*c)
def frem(c,lys=1.):   # farve i kortet (0-255) -> farve på skærmen. lys: fladens lys i forhold til en vandret flade i sol
    v=(lin(np.asarray(c,float)/255)*E*lys+S)/.6@MI.T; v=(v*(v+.0245786)-.000090537)/(v*(.983729*v+.4329510)+.238081); return 255*srgb(np.clip(v@MO.T,0,1))
def bag(t,lys=1.):    # ønsket farve på skærmen (0-255) -> farve i kortet
    y=np.clip(lin(np.asarray(t,float)/255)@np.linalg.inv(MO).T,1e-6,.999); A=1-.983729*y; B=.0245786-.4329510*y; C=-.000090537-.238081*y; v=(-B+np.sqrt(B*B-4*A*C))/(2*A); return 255*srgb(np.clip((v@np.linalg.inv(MI).T*.6-S)/(E*lys),0,1))
# En trækrone og en hæk skygger for sig selv og får mindre lys end en vandret flade. Målt i ti felter: kortets kroner og hække mod den farve, de har i filen
LYS=dict(trae=np.array([.560,.571,.623]),haek=np.array([.743,.743,.743]),vaeg=np.array([.84,.86,.86]))   # vaeg: en væg i sol. Grå plader i kortet gav .78-.80; tallet er løftet 8 %, til 40 solvægge på 12 prøvehuse ramte fotoet
hx=lambda c:'#%02x%02x%02x'%tuple(int(np.clip(round(float(v)),0,255)) for v in c)
if __name__=='__main__':   # python skaerm.py 120,129,104 ... : hvad skal der males for at få de farver
    import sys
    for a in sys.argv[1:]: t=[float(v) for v in a.split(',')]; c=bag(t); print(a,'->',hx(c),'(giver',hx(frem(c)),'på skærmen)')
