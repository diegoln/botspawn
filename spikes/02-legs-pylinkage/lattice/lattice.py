"""Lambda-family leg on a lattice: ground vector (dx,dy) integer in the leg
plane, world y up, feet must be the lowest points. Foot = coupler point
B + a*u + b*n (a, b integer: straight beam + perpendicular beam or L-beam)."""
import os
import numpy as np, itertools, time
TH=np.radians(np.arange(360))
BAND=0.1; DROP=0.5
def solve(c,dx,dy,r,k,br):
    Bx=c*np.cos(TH); By=c*np.sin(TH)
    ex=dx-Bx; ey=dy-By; d=np.hypot(ex,ey)
    if np.any(d>k+r-0.05) or np.any(d<abs(k-r)+0.05): return None   # margin from singular
    al=(k*k-r*r+d*d)/(2*d); h=np.sqrt(np.maximum(k*k-al*al,0))
    mx=Bx+al*ex/d; my=By+al*ey/d
    Cx=mx-br*h*ey/d; Cy=my+br*h*ex/d
    v1x,v1y=Bx-Cx,By-Cy; v2x,v2y=dx-Cx,dy-Cy
    cos=np.abs(v1x*v2x+v1y*v2y)/(k*r); tr=np.degrees(np.arccos(np.clip(cos,0,1)))
    return Bx,By,Cx,Cy,tr
if __name__=="__main__":
    A=np.arange(-4,12)[:,None,None]; Bb=np.arange(-4,5)[None,:,None]
    res=[]; t=time.time()
    for c,r,k,dx,dy,br in itertools.product((1,2,3),range(1,13),range(1,11),range(-8,9),range(-8,9),(1,-1)):
        g=np.hypot(dx,dy)
        if g<1 or g>10: continue
        s=solve(c,dx,dy,r,k,br)
        if s is None: continue
        Bx,By,Cx,Cy,tr=s
        if tr.min()<20: continue
        ux=(Cx-Bx)/k; uy=(Cy-By)/k
        Px=Bx+A*ux-Bb*uy; Py=By+A*uy+Bb*ux      # (16,9,360)
        ymin=Py.min(-1,keepdims=True)
        low=Py<=ymin+BAND
        duty=low.mean(-1)
        lift=np.ptp(Py,-1)
        xs=np.where(low,Px,np.nan); stride=np.nanmax(xs,-1)-np.nanmin(xs,-1)
        # clearance: pivots and moving joints well above contact
        contact=ymin[...,0]-DROP
        clear=min(0,dy,By.min(),Cy.min())-contact
        ok=(duty>=0.4)&(stride>=4)&(lift>=1)&(clear>=3)
        for i,j in zip(*np.nonzero(ok)):
            a=int(A[i,0,0]); b=int(Bb[0,j,0])
            if b==0 and a in (0,k): continue
            res.append((round(float(stride[i,j]),2),round(float(duty[i,j]),2),round(float(lift[i,j]),2),round(float(tr.min()),1),round(float(clear[i,j]),1),c,dx,dy,r,k,br,a,b))
    print(len(res),'candidates in',round(time.time()-t,1),'s')
    res.sort(reverse=True)
    import pickle; pickle.dump(res,open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'lattice.pkl'),'wb'))
    for x in res[:15]: print(x)
    print('foot on straight coupler (b=0):',sum(1 for x in res if x[-1]==0))
    for x in [x for x in res if x[-1]==0][:8]: print(x)
    print('single L 3x5 (k<=4, a=4, |b|<=2) or L 2x4 (k<=3,a=3,|b|<=1):')
    for x in [x for x in res if (x[9]<=4 and x[11]==4 and abs(x[12])<=2) or (x[9]<=3 and x[11]==3 and abs(x[12])<=1)][:10]: print(x)
