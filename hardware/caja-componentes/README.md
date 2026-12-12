# Spare-parts box insert, prototype 1

A printed two-level insert for the cardboard box of spare parts delivered to CICG with the traps
(servos, ESP32 boards, connectors, fuses and consumables), so it works like a toolbox: parts that
always go in the kit have a hole of their own, and a missing one shows as an empty hole.
Consumables go in generic compartments. No labels.

Box measured inside at the floor: 235 x 145 mm, 80 mm high. Four modules of 232 x 71 mm: two bottom
modules (44 mm) and two trays (31 mm) that rest wall-on-wall on them, located by two tabs in slots.
Each tray has a hand hole to lift it out.

| File | Module | Holds |
|------|--------|-------|
| `caja_cicg_A_abajo_atras.stl` | Bottom, back | 18 servos standing in two rows, 2 assembled v8 latches lying down, screws strip |
| `caja_cicg_B_abajo_adelante.stl` | Bottom, front | Generic compartments (extras, terminal strips) and a ring for the blue jar |
| `caja_cicg_C_bandeja_atras.stl` | Tray, back | 6 ESP32 DevKits on edge, 2 IP68 connectors, the 160 mm test tag in a slot along the back wall |
| `caja_cicg_D_bandeja_adelante.stl` | Tray, front | Four generic bins (Dupont housings, JST, 3-wire cables, latch parts) |

PLA, 1.2 mm walls and floor (two perimeters with the 0.6 mm nozzle), about 310 g in all. Print
floor-down and diagonally on the bed (214 mm at 45 degrees on the Ender-3 V2's 220 mm bed). Turn off
the supports that the 0.6 mm process enables by default.

`modelo_caja.py` generates the four STL files (manifold3d and trimesh); `chequeos.py` checks them
(38/38 pass). Parameters are at the top of `modelo_caja.py`.

Assumed rather than measured when it was modelled: IP68 connector nut diameter (29 mm or less), the
jar's diameter, the DevKit's thickness with pins, and the PLA clearances (holes carry 0.5 mm per side
or more).
