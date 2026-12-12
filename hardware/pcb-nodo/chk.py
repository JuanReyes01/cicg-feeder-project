"""Chequeo geometrico: separaciones < umbral entre cobre de distinta red, angulos, bordes."""
import pcbnew, itertools, sys, math
b = pcbnew.LoadBoard(sys.argv[1]); TH = float(sys.argv[2]) if len(sys.argv) > 2 else 1.0
def tname(t): return f"{t.GetNetname()}[{pcbnew.ToMM(t.GetStart().x):.1f},{pcbnew.ToMM(t.GetStart().y):.1f}-{pcbnew.ToMM(t.GetEnd().x):.1f},{pcbnew.ToMM(t.GetEnd().y):.1f}]"
pads = [(f.GetReference() + "." + p.GetNumber(), p.GetNetname(), p.GetEffectiveShape(pcbnew.B_Cu), f.GetReference()) for f in b.GetFootprints() for p in f.Pads()]
allpads = [p for f in b.GetFootprints() for p in f.Pads()]
def trimmed(t):
    """Forma de la pista con los extremos que caen dentro de un pad de su red recortados hasta el borde del pad
    (ese tramo esta debajo del pad: el cobre real es el del pad)."""
    s, e = t.GetStart(), t.GetEnd(); L = t.GetLength()
    if L < 1: return t.GetEffectiveShape()
    import math
    def cut(pt, other):
        for p in allpads:
            if p.GetNetCode() == t.GetNetCode() and p.HitTest(pt):
                r = min(p.GetSize().x, p.GetSize().y) / 2
                d = min(r, L / 2 - 1)
                if d <= 0: return pt
                ux, uy = (other.x - pt.x) / L, (other.y - pt.y) / L
                return pcbnew.VECTOR2I(int(pt.x + ux * d), int(pt.y + uy * d))
        return pt
    s2, e2 = cut(s, e), cut(e, s)
    return pcbnew.SHAPE_SEGMENT(s2, e2, t.GetWidth())
tr = [(tname(t), t.GetNetname(), trimmed(t)) for t in b.GetTracks()]
bad = []
for a, c in itertools.combinations(tr, 2):
    if a[1] == c[1]: continue
    g = pcbnew.ToMM(a[2].GetClearance(c[2]))
    if g < TH: bad.append((g, "T-T", a[0], c[0]))
for a, c in itertools.product(tr, pads):
    if a[1] == c[1]: continue
    g = pcbnew.ToMM(a[2].GetClearance(c[2]))
    if g < TH: bad.append((g, "T-P", a[0], c[0]))
for a, c in itertools.combinations(pads, 2):
    if a[1] == c[1] or a[3] == c[3]: continue
    g = pcbnew.ToMM(a[2].GetClearance(c[2]))
    if g < TH: bad.append((g, "P-P", a[0], c[0]))
for g, k, x, y in sorted(bad): print(f"  {g:.2f} {k} {x} | {y}")
print(f"{len(bad)} separaciones < {TH} (sin contar pads vecinos de un mismo conector)")
# angulos entre tramos consecutivos
pts = {}
for t in b.GetTracks():
    for e in (t.GetStart(), t.GetEnd()): pts.setdefault((e.x, e.y, t.GetNetname()), []).append(t)
acute = 0
for k, ts in pts.items():
    if len(ts) != 2: continue
    v = []
    for t in ts:
        o = t.GetEnd() if (t.GetStart().x, t.GetStart().y) == k[:2] else t.GetStart()
        v.append((o.x - k[0], o.y - k[1]))
    ang = math.degrees(math.acos(max(-1, min(1, (v[0][0]*v[1][0]+v[0][1]*v[1][1]) / (math.hypot(*v[0]) * math.hypot(*v[1]))))))
    if ang < 134: acute += 1; print("  angulo", round(ang), "en", pcbnew.ToMM(k[0]), pcbnew.ToMM(k[1]), k[2])
print(f"{acute} esquinas < 135 grados; tramos {len(tr)}; longitud total {sum(t.GetLength() for t in b.GetTracks())/1e6:.0f} mm")
bb = b.GetBoardEdgesBoundingBox()
me = min(min(pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(t.GetEnd().x), pcbnew.ToMM(bb.GetRight()) - pcbnew.ToMM(t.GetStart().x), pcbnew.ToMM(bb.GetRight()) - pcbnew.ToMM(t.GetEnd().x),
             pcbnew.ToMM(t.GetStart().y), pcbnew.ToMM(t.GetEnd().y), pcbnew.ToMM(bb.GetBottom()) - pcbnew.ToMM(t.GetStart().y), pcbnew.ToMM(bb.GetBottom()) - pcbnew.ToMM(t.GetEnd().y)) - pcbnew.ToMM(t.GetWidth()) / 2 for t in b.GetTracks())
print(f"pista mas cerca del borde: {me:.2f} mm")
# escalones de anchura: puntos donde se unen tramos de la misma red con anchos distintos, fuera de un pad (dentro del pad no se ve)
ends = {}
for t in b.GetTracks():
    for e in (t.GetStart(), t.GetEnd()): ends.setdefault((e.x, e.y, t.GetNetCode()), []).append(t)
esc = []
for (x, y, n), ts in ends.items():
    ws = {t.GetWidth() for t in ts}
    if len(ws) > 1 and not any(p.GetNetCode() == n and p.HitTest(pcbnew.VECTOR2I(x, y)) for p in allpads):
        esc.append((round(pcbnew.ToMM(x), 2), round(pcbnew.ToMM(y), 2), ts[0].GetNetname(), sorted(round(pcbnew.ToMM(w), 2) for w in ws)))
print(f"escalones de anchura fuera de pads: {len(esc)} {esc}")
