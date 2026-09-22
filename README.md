# CICG feeder project

RFID feeders and traps for a hummingbird and nectar-bat study in Fusagasugá, Colombia.

Feeders carry an RFID reader that identifies PIT-tagged animals as they feed. Some feeders also
carry a trap that closes when a target animal is read, so it can be recaptured and examined. A field
station collects readings and alerts from the network; a desktop app analyses the data afterwards.

This repository is the umbrella: it holds the planning, the architecture and the contracts that the
other repositories implement. It contains **no application code**, and it is the single home of
every cross-cutting document — the others link here rather than keeping their own copy.

## Map

| Directory | Repository | What it owns |
|-----------|-----------|--------------|
| `feeder-node-firmware/` | [feeder-node-firmware](https://github.com/JuanReyes01/feeder-node-firmware) | ESP-IDF firmware for the trap node: one ESP32 that reads the RFID module, logs to SD, fires the servo and carries the radio. It reuses the Adalogger FeatherWing and replaces the Feather M0. |
| `feeder-field-station/` | [feeder-field-station](https://github.com/JuanReyes01/feeder-field-station) | The field station on a Raspberry Pi: radio gateway, local UI to arm traps and edit target tags, alert delivery, raw file storage. |
| `feeder-analysis/` | [feeder-analysis](https://github.com/JuanReyes01/feeder-analysis) | Desktop app biologists use to browse readings, measure visits, study presence and returns, and export for R. |
| `feeder-rfid-legacy/` | [feeder-rfid-legacy](https://github.com/JuanReyes01/feeder-rfid-legacy) | The original Python pipeline and notebooks. Archived and left untouched; kept because it is the reference the analysis app is validated against. |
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

## Status

Prototype. The trap fires from two buttons; the reader is not yet wired to an ESP32; the station
does not exist yet. See the roadmap in the architecture document.
