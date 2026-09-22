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
| `feeder-node-firmware/` | [feeder-node-firmware](https://github.com/JuanReyes01/feeder-node-firmware) | ESP-IDF firmware for both node types: `apps/reader` (feeder that logs) and `apps/trap` (feeder that logs and fires). Shared code in `components/`. |
| `feeder-field-station/` | [feeder-field-station](https://github.com/JuanReyes01/feeder-field-station) | The field station on a Raspberry Pi: radio gateway, local UI to arm traps and edit target tags, alert delivery, raw file storage. |
| `feeder-analysis/` | [feeder-analysis](https://github.com/JuanReyes01/feeder-analysis) | Desktop app biologists use to browse readings, measure visits, study presence and returns, and export for R. |
| `feeder-rfid-legacy/` | [feeder-rfid-legacy](https://github.com/JuanReyes01/feeder-rfid-legacy) | The original Python pipeline and notebooks. Archived and left untouched; kept because it is the reference the analysis app is validated against. |
| `docs/` | this repo | Requirements, architecture, protocol and wiring. |
| `hardware/` | this repo | CAD for the trap mechanism. |

Each subdirectory is an independent git repository, ignored here. Only `docs/` and `hardware/` are
versioned in this repository.

## How the pieces talk

Four repositories, two contracts. Everything else is internal to one of them.

1. **[The wire protocol](docs/protocol/messages.md)** — between nodes and the station. The nodes are
   written in C and the station in Python, so the contract lives as a versioned document, not as a
   shared library.
2. **The raw file format** — between the station and the analysis app. The station does not invent a
   format: it writes the same CSV layout the analysis app already ingests and validates against the
   legacy pipeline. See `feeder-analysis/openspec/changes/rfid-pipeline-refactor/specs/raw-ingest/`.

## Start here

1. [Requirements](docs/requirements/trap-network-requirements.md) — what the client asked for, the
   constraints, and what is still unknown.
2. [Architecture](docs/architecture/overview.md) — how the system is put together and why.
3. [Protocol](docs/protocol/messages.md) — the messages nodes and the station exchange.
4. [Wiring](docs/hardware/wiring.md) — the node pinout and the rules that protect the hardware.

## Status

Prototype. The trap fires from two buttons; the reader is not yet wired to an ESP32; the station
does not exist yet. See the roadmap in the architecture document.
