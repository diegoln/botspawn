import numpy as np, itertools, math, pickle, sys
import os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); from lattice import solve, DROP
def path(c,dx,dy,r,k,br,a,b):
    Bx,By,Cx,Cy,tr=solve(c,dx,dy,r,k,br); ux=(Cx-Bx)/k; uy=(Cy-By)/k
    return np.stack([Bx+a*ux-b*uy, By+a*uy+b*ux],1)
def rest(feet, com):
    """feet: (4,3) x,lateral,z. CoM (x,lat) projected vertically. min tilt over lower facets containing CoM."""
    best=None
    for tri in itertools.combinations(range(4),3):
        P=feet[list(tri)]; n=np.cross(P[1]-P[0],P[2]-P[0])
        if abs(n[2])<1e-9: continue
        if n[2]<0: n=-n
        if any(np.dot(f-P[0],n)< -1e-9 for f in feet): continue
        A,B,C=P[:,:2]; v0,v1,v2=C-A,B-A,np.array(com)-A
        d00,d01,d02,d11,d12=v0@v0,v0@v1,v0@v2,v1@v1,v1@v2; den=d00*d11-d01*d01
        if abs(den)<1e-12: continue
        u=(d11*d02-d01*d12)/den; v=(d00*d12-d01*d02)/den
        if u>=-1e-9 and v>=-1e-9 and u+v<=1+1e-9:
            t=math.degrees(math.acos(n[2]/np.linalg.norm(n))); best=t if best is None else min(best,t)
    return best
def walker(leg, delta, side, comx=0.0, wo=14, wi=10):
    P=path(*leg); n=360
    F=P; Bk=np.array([[-P[(180-s-delta)%n][0], P[(180-s-delta)%n][1]] for s in range(n)])
    worst=0
    for s in range(0,n,2):
        sr=(s-side)%n
        feet=np.array([(F[s][0], wo/2, F[s][1]-DROP),(Bk[s][0], wi/2, Bk[s][1]-DROP),
                       (F[sr][0],-wo/2, F[sr][1]-DROP),(Bk[sr][0],-wi/2, Bk[sr][1]-DROP)])
        t=rest(feet,(comx,0.0))
        if t is None: return None
        worst=max(worst,t)
    return round(worst,1)
if __name__=="__main__":
    res=pickle.load(open(os.path.join(HERE,'lattice.pkl'),'rb'))
    legs=sorted({x[5:] for x in res if x[10]==1})
    for leg in legs:
        m=[x for x in res if x[5:]==leg][0]
        print('leg c,dx,dy,r,k,br,a,b =',leg,' stride',m[0],'duty',m[1],'lift',m[2],'trans',m[3])
        for d in (0,90,180,270):
            band=[walker(leg,d,180+o) for o in (-30,-15,0,15,30)]
            com=[walker(leg,d,180,cx) for cx in (-1,-0.5,0.5,1)]
            print(f'   offset {d:3d}: rock side 150..210 {band}  CoM x -1,-.5,+.5,+1 {com}')
