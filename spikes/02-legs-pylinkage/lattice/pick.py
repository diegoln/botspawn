"""Buildability filter and rock check for the adjusted lambda (lattice2 survivors).
Preferred: rocker uses a straight beam end to end (even span, no spare hole). Crank span 2 = 6632 (10 in kit)."""
import pickle, sys, numpy as np
import os; HERE=os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0,HERE)
from rock2 import walker
from lattice import solve
res=pickle.load(open(os.path.join(HERE,'lattice2.pkl'),'rb'))
for x in res:
    stride,duty,lift,tr,clear,c,dx,dy,r,k,br,a,b=x
    ok = (r%2==0) and c==2
    leg=(c,dx,dy,r,k,br,a,b)
    rk=[walker(leg,0,180+o,0,16,8) for o in (-30,0,30)] if ok else None
    print(x, 'BUILDABLE' if ok else 'rocker span odd or crank not 2: needs a spare-hole overhang or a 4L thin crank', rk)
