# Architecture overview

Status: draft, 2026-09-22. Read [the requirements](../requirements/trap-network-requirements.md)
first; this document explains how the system is put together to satisfy them.

## Context

Today each feeder is an isolated logger: a WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) on an Adafruit
Feather M0, writing CSVs to an SD card that somebody walks out to collect. Traps are separate boxes
armed and fired by hand.

The next version keeps the same data, but the feeders become a network: traps fire on their own when
a target animal is read, and a person finds out without walking to the feeder.

## Shape of the system

```
  feeder node (reader)              feeder node (trap)
  ESP32 + RFID reader               ESP32 + RFID reader + servo
        |                                   |
        +------------- radio link ----------+
                        |
              field station (Raspberry Pi)
              gateway + local UI + storage
                        |
                  raw CSV files
                        |
              analysis app (desktop, later, off-site)
```

Two node types, one firmware repository. A trap node is a reader node with a servo and a target-tag
list, so they share the RFID parser, the radio layer and the configuration store. Splitting them
into separate repositories would duplicate the protocol on both sides of a link that has to stay in
lockstep.

## Responsibilities

| Component | Owns | Does not own |
|-----------|------|--------------|
| Reader node | Reading tags, timestamping, storing readings, reporting visits | Any decision about trapping |
| Trap node | Everything a reader node does, plus matching against its target list and firing the servo | Deciding *when* it is armed — the station tells it, and it remembers |
| Field station | Gateway to the nodes, operator UI, alert delivery, raw file storage, config distribution | Scientific analysis |
| Analysis app | Visits, presence, returns, exports, quality reporting | Anything real-time or device-facing |

## Decisions that shape the design

These come from the requirements document and are repeated here because everything else follows
from them.

1. **The firing decision is local.** The node that reads the tag moves its own servo. No network hop
   sits in the trigger path: a lost packet must never cost a capture.
2. **The radio carries events, not raw readings.** A feeding animal produces dozens of reads per
   visit; the node collapses them into one visit event. Raw readings stay on the node's storage. The
   corpus is ~6,200 readings per unit per day, which does not fit over a shared LoRa channel for ten
   nodes, while the visits that summarise them fit easily.
3. **Star first, mesh as a documented fallback.** One gateway, single-hop links, relaying only for
   nodes that measure a bad link.
4. **The radio sits behind an interface.** ESP-NOW is the cheapest way to get two nodes talking on
   the bench; LoRa is what reaches across the site. The protocol is defined independently of both so
   the transport can change without touching trap logic.
5. **Sleep is a network-wide policy.** Either every node sleeps or none does. A node is never asleep
   while its neighbours are relaying.

## Data flow

**Real time (radio, small):** tag read → visit event → station → operator UI. A capture alert takes
the same path with acknowledgement and retry until the station confirms it.

**Bulk (storage, large):** every reading is written locally, in the same CSV layout the analysis app
already ingests. The station collects those files when a node is reachable; until then the node's
card remains the source of truth. This is the path that already works today, and it must keep
working when the radio does not.

## Roadmap

| Phase | Goal | Done when |
|-------|------|-----------|
| P0 | ESP32 reads tags | The reader's Modbus frames are parsed on an ESP32 and tags print to the console |
| P1 | Local trapping | A tag in the NVS target list fires the servo, with no radio involved |
| P2 | Two nodes talking | ESP-NOW link, capture alert and heartbeat, acknowledged and retried |
| P3 | Field station | Raspberry Pi gateway with a local UI: arm/disarm, edit targets, see alerts and armed state |
| P4 | Range and scale | LoRa behind the same interface, ten nodes in the field |
| P5 | Power | Reader current measured, budget closed, solar, configurable sleep policy |

Phases P0 to P2 run on bench power. The energy budget is an open estimate until the RFID reader's
current draw is measured; see the requirements document.
