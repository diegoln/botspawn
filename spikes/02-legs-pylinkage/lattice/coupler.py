"""Check concrete coupler compounds for leg (2,-4,8,10,4,br1,a5,b3): every hole must stay above the foot's stance height."""
import sys, numpy as np
import os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from lattice import solve
c,dx,dy,r,k,br,a,b=2,-4,8,10,4,1,5,3
Bx,By,Cx,Cy,tr=solve(c,dx,dy,r,k,br)
ux=(Cx-Bx)/k; uy=(Cy-By)/k
def y(i,j): return By+i*uy+j*ux
foot=y(a,b).min()
L140=[(5,0),(4,0)]+[(5,j) for j in (1,2,3)]          # 32140 L2x4, corner at (5,0)
variants={
 '7L (-1..5) + 32140':[(i,0) for i in range(-1,6)]+L140,
 '7L (0..6) + 32140':[(i,0) for i in range(0,7)]+L140,
}
for name,holes in variants.items():
    worst=min((y(i,j).min()-foot,(i,j)) for i,j in holes if (i,j)!=(a,b))
    print(name,'lowest other hole above foot stance by',round(worst[0],2),'stud at',worst[1])
print('foot path y range',round(foot,2),round(y(a,b).max(),2),' knee B min y',round(By.min(),2),' C min y',round(Cy.min(),2))
print('transmission min/max',round(tr.min(),1),round(tr.max(),1))
P=np.c_[Bx+a*ux-b*uy, y(a,b)]
low=P[:,1]<=foot+0.1; d=np.diff(P[:,0]); print('stance vx median',round(float(np.median(d[low[:-1]])),3),'stride',round(np.ptp(P[low,0]),2),'duty',round(low.mean(),2))
