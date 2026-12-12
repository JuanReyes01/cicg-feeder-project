import pcbnew, sys
from pcbnew import FromMM as mm, VECTOR2I
src,dst,net,x0,x1=sys.argv[1],sys.argv[2],sys.argv[3],float(sys.argv[4]),float(sys.argv[5])
b=pcbnew.LoadBoard(src); n=0
for t in b.GetTracks():
    if t.GetNetname()!=net: continue
    for get,set_ in ((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
        p=get()
        if abs(pcbnew.ToMM(p.x)-x0)<0.01: set_(VECTOR2I(mm(x1),p.y)); n+=1
pcbnew.SaveBoard(dst,b); print('puntos movidos',n)
