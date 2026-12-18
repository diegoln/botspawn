import numpy as np, itertools, math, time
TH=np.radians(np.arange(360))
def solve(c,g,r,k,br):
    Bx=c*np.cos(TH); By=c*np.sin(TH)
    dx=g-Bx; dy=-By; d=np.hypot(dx,dy)
    if np.any(d>k+r-1e-6) or np.any(d<abs(k-r)+1e-6): return None
    a=(k*k-r*r+d*d)/(2*d); h=np.sqrt(np.maximum(k*k-a*a,0))
    mx=Bx+a*dx/d; my=By+a*dy/d
    Cx=mx-br*h*dy/d; Cy=my+br*h*dx/d
    # transmission angle between coupler BC and rocker DC
    v1=np.stack([Cx-Bx,Cy-By]); v2=np.stack([Cx-g,Cy]);
    cos=np.abs((v1*v2).sum(0))/(k*r); tr=np.degrees(np.arccos(np.clip(cos,0,1)))
    tr=np.minimum(tr,180-tr)
    return Bx,By,Cx,Cy,tr
res=[];t=time.time()
for c,g,r,k in itertools.product(range(1,4),range(2,9),range(1,11),range(2,9)):
    if not (c<min(g,r,k) and c+max(g,r,k)<=sum((c,g,r,k))-c-max(g,r,k)+c): pass
    s=solve(c,g,r,k,1)
    if s is None: continue
    Bx,By,Cx,Cy,tr=s
    if tr.min()<20: continue
    ux=(Cx-Bx)/k; uy=(Cy-By)/k
    for a in range(-6,10):
        for b in range(-4,5):
            if a in (0,) and b==0: continue
            Px=Bx+a*ux-b*uy; Py=By+a*uy+b*ux
            # down = away from pivots: mean y sign
            sgn=1 if Py.mean()>0 else -1
            yy=sgn*Py  # larger = lower
            low=yy>=yy.max()-0.1
            duty=low.mean()
            if duty<0.35: continue
            stride=np.ptp(Px[low]); lift=np.ptp(yy)
            if stride<4 or lift<1: continue
            # contact must be forward-going monotonic: crude
            res.append((round(stride,2),round(duty,2),round(lift,2),round(tr.min(),1),c,g,r,k,a,b))
print(len(res),'found in',round(time.time()-t,1),'s')
res.sort(reverse=True)
for x in res[:25]: print(x)
straight=[x for x in res if x[9]==0]
print('straight-beam (b=0):',len(straight)); 
for x in straight[:10]: print(x)
