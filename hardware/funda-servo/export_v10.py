"""STL de la v10 en orientación de impresión y STEP del ensamble."""
import os, shutil
import trimesh
from build123d import *
import tubo9 as T
import cuna10 as W

D = "fab/funda_v10"
os.makedirs(D, exist_ok=True)


def stl(shape, name):
    p = f"{D}/{name}.stl"
    export_stl(shape, p, tolerance=0.01, angular_tolerance=0.1)
    tm = trimesh.load(p); b = tm.bounds
    print(f"{name:34s} estanco={tm.is_watertight} {b[1][0]-b[0][0]:.1f} x {b[1][1]-b[0][1]:.1f} x {b[1][2]-b[0][2]:.1f}  z0={b[0][2]:.2f}")


if __name__ == "__main__":
    stl(W.tube(), "1_tubo_cuna_PETG")
    stl(W.grommet("cable"), "2_prensaestopa_cuna_cable_TPU")
    stl(W.grommet("servo"), "3_prensaestopa_cuna_servo_TPU")
    a = W.assembly(pushed=True)
    export_step(Compound(children=[a[k] for k in ("tube", "cap_servo", "cap_cable", "gr_servo", "gr_cable")]), f"{D}/ensamble_v10.step")
    for f in ("tubo9.py", "cuna10.py", "checks10.py", "export_v10.py", "render_v10.py"):
        shutil.copy(f, D)
    print("ok")
