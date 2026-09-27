# CICG feeder project

RFID feeders and traps for a hummingbird and nectar-bat study in Fusagasugá, Colombia.

Feeders carry an RFID reader that identifies PIT-tagged animals as they feed. Some feeders also
carry a trap that closes when a target animal is read, so it can be recaptured and examined. A field
station collects readings and alerts from the network; a desktop app analyses the data afterwards.

This repository is the umbrella: it holds the planning, the architecture and the contracts that the
other repositories implement. It contains **no application code**, and it is meant to be the single
home of every cross-cutting document — the others link here rather than keeping their own copy — with
one standing exception: the second contract's own text lives in `feeder-analysis`'s `openspec/`, not
here (see the map row below).

## Map

| Directory | Repository | What it owns |
|-----------|-----------|--------------|
| `feeder-node-firmware/` | [feeder-node-firmware](https://github.com/JuanReyes01/feeder-node-firmware) | ESP-IDF firmware: one repository, three binaries, `src/main.c` picking the app at build time. `apps/reader` — RFID, SD log, decisions, radios; with `-DREADER_LOCAL_SERVO` it is also the live single-board trap that drives its own servo (`[env:trap]`). `apps/release` — servo only; device 2 of the original two-board split, still built by `[env:release]` but not the live configuration. `apps/gateway` — device 3: bridges the station link from ESP-NOW to USB serial, so no board needs Wi-Fi or an IP (`[env:gateway]`). Live path: trap —ESP-NOW→ gateway —USB serial→ station. The reader↔release ESP-NOW trigger link still exists in code. |
| `feeder-field-station/` | [feeder-field-station](https://github.com/JuanReyes01/feeder-field-station) | The field station on a Raspberry Pi: collects from the gateway ESP32 over USB serial, local UI to arm traps and edit target tags, alert delivery, raw file storage. |
| `feeder-analysis/` | [feeder-analysis](https://github.com/JuanReyes01/feeder-analysis) | Desktop app biologists use to browse readings, measure visits, study presence and returns, and export for R. It also holds the receiving end of the second contract, in `openspec/changes/rfid-pipeline-refactor/specs/raw-ingest/`. As of 2026-09-27 nothing in that repository records that an ESP32 now writes cards into it, so that contract is written down on one side only. |
| `feeder-rfid-legacy/` | [feeder-rfid-legacy](https://github.com/JuanReyes01/feeder-rfid-legacy) | The original Python pipeline and notebooks. Archived and left untouched; kept because it is the reference the analysis app is validated against. Its own documents are out of scope here and are not kept current. |
| `docs/` | this repo | Requirements, architecture, protocol and wiring. |
| `hardware/` | this repo | CAD for the trap mechanism. |

Each subdirectory is an independent git repository, ignored here. Only `docs/` and `hardware/` are
versioned in this repository.

## Start here

1. **[Design](docs/design.md)** — read this one front to back: context, requirements, architecture
   and roadmap. Four repositories, two contracts, and the reasoning behind both.
2. [Protocol](docs/protocol/messages.md) — reference: the messages nodes and the station exchange.
3. [Wiring](docs/hardware/wiring.md) — reference: the node pinout and the rules that protect the
   hardware.
4. [Bench protocol](docs/bench-protocol.md) — procedure: a repeatable pass over one trap, one gateway
   and one station, with what each check looks like when it *fails*.

`docs/pending.md` is the fifth and is deliberately not in that order: it is the list of what is
missing, read when something does not work rather than front to back.

## Status

Prototype, as of 2026-09-27. The trap is a single ESP32 (`[env:trap]`): the RFID reader and the
servo on one board, reporting over ESP-NOW to a gateway ESP32 that bridges to the station over USB
serial (`feeder-station --transport serial`). Arming is a station command, not a button at the
feeder. The station runs and serves its page. The two-board reader + release split still builds
(`[env:reader]`, `[env:release]`) but is not the live configuration. Still on jumpers, and not yet
validated in the field. The jumpers are a chosen stage with a named exit — the wiring still changes
most weeks, so it stays reversible until it becomes a PCB — and not a defect to solder away early.
What the stage costs is diagnostic: a loose jumper presents as a software bug, and cost three false
diagnoses in one day. See the roadmap in the architecture document.

The line this replaces said the trap fired from two buttons, the reader was not yet wired to an
ESP32, and the station did not exist. Every clause was true when it was written on 2026-09-22 and
none of them survived the week. That is worse than merely out of date: it is the first status a new
contributor or the client reads, and it told them there was no station to start and no reader to
talk to, so it sent them looking for a bench rig that had already been dismantled. Three of the four
stale claims that cost real time on 2026-09-27 had exactly this shape — state that was true once,
presented as true now. The date above is there so the next reader can weigh this line's age instead
of trusting it.
