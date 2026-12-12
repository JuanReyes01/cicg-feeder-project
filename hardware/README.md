# Hardware

The physical parts of the trap node: the board, the printed latch, the sealed servo splice and the
insert of the spare-parts box. Status as of 2026-12-12, the day after the delivery to CICG.

## What each delivered trap carries

Five traps were delivered on 2026-12-11. Each one is built from the parts below.

| Part | Folder | Version | Made in |
|------|--------|---------|---------|
| Node board "CICG Feeder Trap v0.1" | [`pcb-nodo/`](pcb-nodo/) | v0.1 | Single-sided FR4, made by a local photolithography shop (end of October 2026), assembled by hand |
| Latch (pestillo): sleeve + servo holder | [`pestillo/`](pestillo/) | v8, servo holder with 0.20 mm dovetail clearance | PETG |
| Cord eyelet | [`pestillo/`](pestillo/) | `ojal_pita_agarre.stl` (with grip) | PLA |
| Sealed servo splice (funda) | [`funda-servo/`](funda-servo/) | v10 (conical wedge) | Tube and caps in PETG, cable glands in TPU 95A |

The spare-parts kit that went with the traps has a printed two-level insert:
[`caja-componentes/`](caja-componentes/), prototype 1, PLA.

The latch, the splice and the box insert were printed on an Ender-3 V2 with a 0.6 mm nozzle
(OrcaSlicer, PETG profile "Creality CR-PETG Ender3V2", process "0.30mm Ender3V2 0.6 nozzle").
Clearance per side to model with that PETG profile: press fit 0.2, removable 0.3, free 0.4. A
printed thread needs 0.5 radial. The PLA holes of the box insert are not calibrated and carry 0.5 or
more per side.

## Folders

| Folder | What it holds |
|--------|---------------|
| `pcb-nodo/` | KiCad project, the scripts that generate and check it, the package sent to the shop (`fab/v0.1/`) and every layout that was not fabricated (`fab/archivo/`). See its README. |
| `pestillo/` | Latch v8 STL, the print tray of four corrected servo holders, the dovetail fit coupons, the cord eyelets. Superseded parts in `pestillo/archivo/`. |
| `funda-servo/` | Splice v10: build123d scripts, STL, assembly STEP, print trays, and `LEEME.txt` with printing, assembly and the water test. |
| `caja-componentes/` | Two-level insert for the spare-parts box: four STL and the script that generates and checks them. |
| `archivo/pruebas-ago-2026/` | The six files that were all of `hardware/` until December 2026: the first trap-mechanism tests from August 2026. Not used in the delivered traps. |

Nothing that was replaced has been deleted. It sits in an `archivo/` folder next to the part it
belongs to, with a note on why it was not used.

## Not in this repository

- **Printer G-code.** It belongs to one printer and one profile, so slice again from the STL or 3MF.
- **The latch's build123d source.** `pestillo.py`, `pestillo_v8_ensamble.step` and the helper
  scripts for the trays, the coupons and the corrected holder (`bandeja4.py`, `cupones.py`,
  `soporte_corregido.py`) were not found on the build machine on 2026-12-12. Until they turn up, the
  STL files in `pestillo/` are the reference geometry. The technical report of 2026-12-11 points to
  `pestillo.py` as the place to start, and that is not possible yet.
- **Splice versions v2 to v9.** Only v10 (the production design) and one superseded hook test are
  here.
- **The tray of ten eyelets** (`bandeja_10_ojales_pita`). The single eyelet STL files are here.
