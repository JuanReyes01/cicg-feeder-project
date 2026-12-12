import pcbnew, sys
from pcbnew import FromMM as mm, VECTOR2I
b=pcbnew.LoadBoard(sys.argv[1])
X0, X1 = 105.0, 107.0   # GND paralelo a los pines de U2: correrlo 2 mm a la derecha
n=0
for t in b.GetTracks():
    if t.GetNetname()!='GND': continue
    for get,set_ in ((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
        p=get(); x,y=pcbnew.ToMM(p.x),pcbnew.ToMM(p.y)
        if abs(x-X0)<0.01 and (abs(y-56.58)<0.01 or abs(y-27.69)<0.01):
            ny = 25.69 if abs(y-27.69)<0.01 else y
            set_(VECTOR2I(mm(X1),mm(ny))); n+=1
    # extremo del diagonal que venia de C2
for t in b.GetTracks():
    if t.GetNetname()=='GND':
        for get,set_ in ((t.GetStart,t.SetStart),(t.GetEnd,t.SetEnd)):
            p=get(); x,y=pcbnew.ToMM(p.x),pcbnew.ToMM(p.y)
pcbnew.SaveBoard(sys.argv[2], b); print('puntos movidos', n)
