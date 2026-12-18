import numpy as np, itertools, time, sys
sys.path.insert(0, __import__('os').path.dirname(__file__)); from far import solve
BAND=0.1
res=[];t=time.time()
PH=np.radians(np.arange(0,360,5))
for c,g,r,k in itertools.product(range(1,4),range(2,9),range(1,11),range(2,9)):
    s=solve(c,g,r,k,1)
    if s is None: continue
    Bx,By,Cx,Cy,tr=s
    if tr.min()<20: continue
    ux=(Cx-Bx)/k; uy=(Cy-By)/k
    for a in range(-6,10):
        for b in range(-4,5):
            if a==0 and b==0: continue
            Px=Bx+a*ux-b*uy; Py=By+a*uy+b*ux
            best=None
            for ph in PH:
                dx,dy=np.cos(ph),np.sin(ph)
                yy=Px*dx+Py*dy; m=yy.max()
                if max(0.0, g*dx) > m-2: continue   # pivots at least 2 studs above contact
                low=yy>=m-BAND; duty=low.mean()
                if duty<0.4: continue
                xs=(-Px*dy+Py*dx)[low]; stride=np.ptp(xs); lift=np.ptp(yy)
                if stride<4 or lift<1: continue
                cand=(round(stride,2),round(duty,2),round(lift,2),round(tr.min(),1),int(np.degrees(ph)))
                if best is None or cand>best: best=cand
            if best: res.append(best+(c,g,r,k,a,b))
print(len(res),'in',round(time.time()-t,1),'s')
res.sort(reverse=True)
for x in res[:20]: print(x)
print('straight beams only:')
for x in [x for x in res if x[-1]==0][:15]: print(x)
