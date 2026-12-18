import numpy as np, sys
sys.path.insert(0, __import__('os').path.dirname(__file__) + '/..'); sys.path.insert(0, __import__('os').path.dirname(__file__))
from closed_form import tilt4
from far import solve
def legpath(c,g,r,k,a,b):
    Bx,By,Cx,Cy,tr=solve(c,g,r,k,1); ux=(Cx-Bx)/k; uy=(Cy-By)/k
    return np.stack([Bx+a*ux-b*uy, By+a*uy+b*ux],1)
def world(P, downdeg):
    # rotate so that 'down' (angle downdeg in leg frame) maps to -y
    th=np.radians(-90-downdeg); R=np.array([[np.cos(th),-np.sin(th)],[np.sin(th),np.cos(th)]])
    return P@R.T, np.degrees(th)
def run(c,g,r,k,a,b,down):
    P=legpath(c,g,r,k,a,b); W,rot=world(P,down)
    rot=int(round(rot))
    f=np.array([W[(s-rot)%360] for s in range(360)])
    out={}
    for d in (0,90,180,270):
        bk=np.array([[-W[(180-rot-s-d)%360][0], W[(180-rot-s-d)%360][1]] for s in range(360)])
        # centre x of both: shift so CoM over the axle (axle at origin), as in the spike
        best=[]
        for sp in (180,150,210,135,225):
            rl=lambda A: np.roll(A,-sp,axis=0)
            t=tilt4(f,bk,rl(f),rl(bk),10); best.append(None if t is None else round(t,1))
        # stance direction
        low_f=f[:,1]<=f[:,1].min()+0.1; low_b=bk[:,1]<=bk[:,1].min()+0.1
        vf=np.median(np.diff(f[:,0])[low_f[:-1]&low_f[1:]]); vb=np.median(np.diff(bk[:,0])[low_b[:-1]&low_b[1:]])
        out[d]=(best,round(vf,3),round(vb,3))
    return out
cands=[(2,7,7,3,3,3,155),(2,4,3,4,5,4,119),(2,6,6,3,3,4,150),(3,7,5,6,6,3,135),(3,6,4,6,6,3,130),(2,6,6,3,3,3,150)]
for cd in cands:
    print(cd); 
    for d,v in run(*cd).items(): print('  offset',d,'rock @180,150,210,135,225:',v[0],'vx front/back',v[1],v[2])
