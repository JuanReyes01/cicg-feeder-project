# CICG feeder project

RFID feeders and traps for a hummingbird and nectar-bat study in Fusagasugá, Colombia.

Feeders carry an RFID reader that identifies PIT-tagged animals as they feed. Some feeders also
carry a trap that closes when a target animal is read, so it can be recaptured and examined. A field
station collects readings and alerts from the network; the data is analysed afterwards, off-site.

This repository is the umbrella: it holds the planning, the architecture and the contracts that the
other repositories implement. It contains **no application code**, and it is meant to be the single
home of every cross-cutting document — the others link here rather than keeping their own copy.

## Map

| Directory | Repository | What it owns |
|-----------|-----------|--------------|
| `feeder-node-firmware/` | [feeder-node-firmware](https://github.com/JuanReyes01/feeder-node-firmware) | ESP-IDF firmware: one repository, `src/main.c` picking the app at build time. `apps/reader` is the trap: RFID, SD log, list of interest, servo, radio (`[env:trap_pcb]` on the v0.1 board; `[env:trap]` is the DevKit bench prototype). `apps/gateway` bridges the station link from ESP-NOW to USB serial (`[env:gateway]`). Bench tools: `apps/calibrate`, `apps/featherwing_check`, `apps/bench_check`. Live path: trap —ESP-NOW→ (one relay trap at most) —ESP-NOW→ gateway —USB serial→ station. The two-board split (`apps/release`) is retired. |
| `feeder-field-station/` | [feeder-field-station](https://github.com/JuanReyes01/feeder-field-station) | The station app "Estación CICG", on a PC at the site (Linux or Windows installers): collects from the gateway ESP32 over USB serial, local UI to configure traps and lists of interest, individuals and visits, exports, firmware updates over USB. |
| `feeder-rfid-legacy/` | [feeder-rfid-legacy](https://github.com/JuanReyes01/feeder-rfid-legacy) | Cleaning and analysis of the legacy stations' SD cards (Outdoor_RFID_Logger CSV): Python pipeline, notebooks (days with data, night visits, arrivals after marking) and `GUIA.md` for researchers. Updated in December 2026; it reads the legacy CSV layout, the receiving end of the second contract. |
| `docs/` | this repo | Requirements, architecture, protocol and wiring. |
| `hardware/` | this repo | The node board (KiCad and fabrication files), the printed latch, the sealed servo splice and the spare-parts box insert. See [hardware/README.md](hardware/README.md). |

Each subdirectory is an independent git repository, ignored here. Only `docs/` and `hardware/` are
versioned in this repository.

## Start here

1. **[Design](docs/design.md)** — read this one front to back: context, requirements, architecture
   and roadmap. Three repositories, two contracts, and the reasoning behind both.
2. [Protocol](docs/protocol/messages.md) — reference: the messages nodes and the station exchange.
3. [Hardware](hardware/README.md) — what each delivered trap is built from and where its files are.
   [Wiring](docs/hardware/wiring.md) is the record of the September bench builds and the rules that
   protect the hardware.
4. [Bench protocol](docs/bench-protocol.md) — procedure: a repeatable pass over one trap, one gateway
   and one station, with what each check looks like when it *fails*.

`docs/pending.md` is the fifth and is deliberately not in that order: it is the list of what is
missing, read when something does not work rather than front to back.

## Status

Delivered, as of 2026-12-12. On 2026-12-11 CICG received five traps on the "CICG Feeder Trap v0.1"
board, each with the servo latch (v8) on a sealed connection, one gateway and the station app, after
three visits to the field site. The current release of the station and the firmware is 0.2.0-rc12.

The trap is a single ESP32 (`[env:trap_pcb]`) reporting over ESP-NOW to a gateway ESP32, directly or
through one relay trap; the gateway bridges to the station over USB serial. The station runs on a PC
with the Linux or Windows installer; the Raspberry Pi of the original plan is not in use. The
hardware and its print files are in [`hardware/`](hardware/).

Still open: the reader draws about 320 mA of the trap's 400 mA, and the fixes wait for the next board
revision ([hardware/pcb-nodo](hardware/pcb-nodo/README.md)); the station's sync with CICG's capture
sheet is on hold; and the raw-file contract between the trap's SD card and the analysis pipeline (open question 8 in
[design](docs/design.md)) is still undecided.

This replaces the status of 2026-09-27, which still said "prototype on jumpers, not yet validated in
the field" through the PCB, three field visits and the delivery. Update the date with the status.
