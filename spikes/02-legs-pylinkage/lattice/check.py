import numpy as np, sys
import os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE); from lattice import solve
from rock2 import path, walker
leg=(2,-4,8,9,4,1,4,4)
c,dx,dy,r,k,br,a,b=leg
Bx,By,Cx,Cy,tr=solve(c,dx,dy,r,k,br); ux=(Cx-Bx)/k; uy=(Cy-By)/k
pt=lambda a,b: (Bx+a*ux-b*uy, By+a*uy+b*ux)
fx,fy=pt(4,4)
for name,(aa,bb) in {'corner (4,6)':(4,6),'corner (0,6)':(0,6),'B':(0,0),'C':(4,0)}.items():
    x,y=pt(aa,bb); print(name,'min y',round(y.min(),2),' lowest below foot at any angle by',round(max(0,(fy-y).max()),2))
print('foot y range',fy.min().round(2),fy.max().round(2))
# frame on the other side (b=-?) : the frame could extend the other way: corners at (0,-2),(4,-2) if foot hole is not at the end... skip
F=path(*leg)
low=F[:,1]<=F[:,1].min()+0.1
vf=np.median(np.diff(F[:,0])[low[:-1]&low[1:]])
n=360; Bk=np.array([[-F[(180-s)%n][0],F[(180-s)%n][1]] for s in range(n)])
lb=Bk[:,1]<=Bk[:,1].min()+0.1; vb=np.median(np.diff(Bk[:,0])[lb[:-1]&lb[1:]])
print('stance vx front',round(vf,3),'back',round(vb,3))
print('crank y min/max of knee',Cy.min().round(2),Cy.max().round(2),'rocker pivot y',dy,'foot min y',fy.min().round(2))
# widths
for wo,wi in ((14,10),(18,12),(10,6)): print('width',wo,wi,'rock',walker(leg,0,180,0,wo,wi))
