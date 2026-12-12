import pyvista as pv
from build123d import *
import tubo9 as T
import cuna10 as W
from PIL import Image, ImageDraw, ImageFont
pv.OFF_SCREEN = True
C = dict(tube="#3d6f9e", cap="#2f9e6f", tpu="#e8952a", ref="#2b2b2b")
keep = Pos(0, -50, 30) * Box(100, 100, 200)
def M(s, n):
    p = f"out/tmp/v10_{n}.stl"; export_stl(s, p, tolerance=0.02, angular_tolerance=0.15); return pv.read(p)
S = (1000, 760)
def shot(items, fn):
    p = pv.Plotter(off_screen=True, window_size=S); p.set_background("white")
    for mm, c in items: p.add_mesh(mm, color=c, specular=0.2)
    p.enable_anti_aliasing("ssaa"); p.camera_position = [(0, 120, T.TL - 4), (0, 0, T.TL - 4), (1, 0, 0)]; p.camera.zoom(2.3)
    p.screenshot(fn); p.close()
t = W.tube()
dm = T.dummies_z()
for pushed, fn in ((False, "out/v10a.png"), (True, "out/v10b.png")):
    cap = W.cap_at(T.HOLE_SERVO, pushed=pushed)
    g = W.place(W.grommet("servo"), pushed) - cap
    items = [(M(t & keep, f"t{pushed}"), C["tube"]), (M(cap & keep, f"c{pushed}"), C["cap"]), (M(g & keep, f"g{pushed}"), C["tpu"]),
             (M(dm["ribbon"], "rb"), C["ref"]), (M(dm["jr"], "jr"), C["ref"])]
    shot(items, fn)
font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 26)
cv = Image.new("RGB", (2 * S[0], S[1] + 60), "white"); d = ImageDraw.Draw(cv)
for i, (f, txt) in enumerate((("out/v10a.png", "Suelta: el TPU apenas toca el cono"), ("out/v10b.png", "Una vuelta después: tapa en el tope, TPU apretado"))):
    cv.paste(Image.open(f).convert("RGB"), (i * S[0], 60)); d.text((i * S[0] + 24, 14), txt, fill="#1b2422", font=font)
d.line([(S[0], 0), (S[0], cv.height)], fill="#cfd6d3", width=2)
cv.save("out/v10_corte.png"); print("ok")
