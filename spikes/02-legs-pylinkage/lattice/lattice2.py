import numpy as np, itertools, time, pickle, sys
import os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); from lattice import solve, BAND, DROP
res=[]; t=time.time()
for c,r,k,dx,dy in itertools.product((1,2,3),range(1,13),range(1,11),range(-8,1),range(-8,9)):
    g=np.hypot(dx,dy)
    if g<1 or g>10: continue
    s=solve(c,dx,dy,r,k,1)
    if s is None: continue
    Bx,By,Cx,Cy,tr=s
    if tr.min()<20: continue
    ux=(Cx-Bx)/k; uy=(Cy-By)/k
    for a in range(-4,12):
        for b in range(-4,5):
            if b==0: continue
            Px=Bx+a*ux-b*uy; Py=By+a*uy+b*ux
            ymin=Py.min(); low=Py<=ymin+BAND; duty=low.mean()
            if duty<0.4: continue
            stride=np.ptp(Px[low]); lift=np.ptp(Py)
            if stride<4 or lift<1: continue
            contact=ymin-DROP
            clear=min(0,dy,By.min(),Cy.min())-contact
            if clear<3: continue
            # coupler L polyline must stay at or above the foot's stance height
            pts=[(i,0) for i in range(min(0,a),max(k,a)+1)]+[(a,j) for j in range(min(0,b),max(0,b)+1)]
            worst=min((By+i*uy+j*ux).min() for i,j in pts if (i,j)!=(a,b))
            if worst<ymin-0.05: continue
            res.append((round(stride,2),round(duty,2),round(lift,2),round(tr.min(),1),round(clear,1),c,dx,dy,r,k,1,a,b))
print(len(res),'in',round(time.time()-t,1),'s')
res.sort(reverse=True); pickle.dump(res,open(os.path.join(HERE,'lattice2.pkl'),'wb'))
for x in res[:20]: print(x)
