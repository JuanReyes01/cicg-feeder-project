# Sealed servo splice (funda) v10

The housing that keeps rain out of the joint between the servo's own connector and the cable to the
enclosure, so a servo can be swapped in the field without soldering. A PETG tube with a threaded cap
at each end; each cap pushes a conical TPU 95A cable gland into a 7-degree cone, which squeezes it
shut around the cable. It is assembled full of dielectric grease (about 6 ml per housing).

v10 is the production design: of every version tried it is the one that sealed best (3 Dec 2026).

**[`LEEME.txt`](LEEME.txt)** (Spanish) is the full sheet: what to print and how, assembly step by
step, swapping a servo in the field, the salt-water acceptance test and every dimension.

## Files

| File | What it is |
|------|------------|
| `1_tubo_cuna_PETG.stl` | Tube, PETG. Print standing, 5 walls, 100 % infill, no supports, 5 mm brim |
| `2_prensaestopa_cuna_cable_TPU.stl` | Cable-side gland, TPU 95A. Print standing, small end down, 100 %, 3 walls |
| `3_prensaestopa_cuna_servo_TPU.stl` | Servo-side gland, TPU 95A, same settings |
| `ensamble_v10.step` | Assembly, for FreeCAD |
| `cuna10.py`, `tubo9.py` | build123d model (v10 reuses the v9 tube, thread and caps from `tubo9.py`) |
| `checks10.py` | Automatic checks of the model (28/28 pass) |
| `export_v10.py`, `render_v10.py` | Export to STL/STEP and render |
| `bandejas/bandeja_PETG_5_fundas.3mf` | Tray for five housings: 5 tubes and 10 caps (the caps are the v9 ones, 0.5 mm thread clearance) |
| `bandejas/bandeja_TPU_10_prensaestopas.3mf` | Ten glands: 5 servo-side and 5 cable-side |
| `bandejas/bandeja_TPU_10_prensaestopas_cable_cerrado.3mf` | The same with the tighter cable-side gland (Ø6.0 bore instead of Ø6.4) |

The caps do not have a loose STL of their own; they are in the PETG tray.

## `archivo/`

| File | Why it is not used |
|------|--------------------|
| `prueba_ganchos_PETG.stl` | Hook-closure test from the v5-v7 housings (about 1 Dec 2026): the hooks did not catch, and the closure moved to threaded caps |

Versions v2 to v9 were not kept on the build machine, apart from what v10 reuses from `tubo9.py`.
