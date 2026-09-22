# CICG feeder project — design

Status: draft, 2026-09-22. Written from the client conversations; not yet validated in the field.

This is the document you read front to back, once. It states what the system must do, how it is put
together and in what order it gets built. Two reference documents sit beside it and are consulted
rather than read: the [node ↔ station protocol](protocol/messages.md) and the
[node wiring](hardware/wiring.md). The repository map lives in the [README](../README.md).

---

## 1. Context

### 1.1 What exists today

Each feeder is an isolated logger. It runs the WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) firmware on an
Adafruit Feather M0 Adalogger: it reads an external RFID reader module over UART (19200 8E1, Modbus
RTU), timestamps readings with GPS time and writes them to an SD card that somebody walks out to
collect. The analysis pipeline that consumes those CSVs is `feeder-analysis`, and it is proven
against the legacy pipeline by a parity gate.

Traps are separate boxes. A trap is an ESP32 with a servo and two buttons: a person arms it by hand
and fires it by hand, standing at the feeder.

### 1.2 What must change

The feeders become a network. A trap fires on its own when a target animal is read, and a person
finds out without walking to the feeder. Nothing about the scientific data changes: the same
readings, in the same format, feeding the same analysis.

### 1.3 Site

The study site is in Fusagasugá, Colombia. There is Wi-Fi coverage in the feeder area, but the
client wants to place traps beyond its reach. Every node runs on battery; solar panels are planned
for a later iteration.

---

## 2. Requirements

| ID | Requirement |
|----|-------------|
| R1 | Traps must work at increasing distance from the Wi-Fi access point. |
| R2 | The system must deliver an activation signal that deploys a trap. |
| R3 | The set of RFID tags a trap is trying to catch must be configurable and editable remotely. |
| R4 | When a trap captures an animal, the user must be notified, and the notification must identify which trap fired. |
| R5 | The system must report which traps are currently armed. |
| R6 | The network must support at least 10 traps. |
| R7 | Monitoring runs 24 hours a day: no node sleeps. Sleep is a network-wide policy — either every node sleeps or none does, never a mix. The policy must become configurable in a later iteration. |

### 2.1 What each requirement implies

- **R1** rules out Wi-Fi as the only transport. Extending Wi-Fi by mesh hops costs roughly half the
  throughput per hop and needs a powered relay at every hop. A sub-GHz link (LoRa, 915 MHz for this
  region) reaches kilometres in a single hop and is the cheaper answer to distance.
- **R2** is a downlink, operator to trap. Arming is not time critical: minutes of latency are
  acceptable. The *firing* decision is a different thing entirely — see ruling 1.
- **R3** is versioned configuration state per trap. A trap reports which version of the target-tag
  list it is running, so an operator can tell a delivered edit from a pending one.
- **R4** is the only latency-critical uplink in the system. An animal held in a trap is an animal
  welfare problem, so a capture alert is acknowledged end to end and retried until it is.
- **R5** is periodic state: armed, disarmed or fired, plus battery, clock and config version.
- **R6** fits inside the radio limits. ESP-NOW allows 20 peers (7 encrypted by default, up to 17).
  Meshtastic scales past 40 nodes before it throttles broadcast intervals.
- **R7** removes the night sleep window the original firmware uses (`NIGHT_START_HR` in `defs.h`)
  and goes further: nodes stay awake permanently. Radio latency stops being a design problem in both
  directions, and **battery life becomes the binding constraint of the whole system**.

### 2.2 Power constraints

This is where the project is tightest, and every number below is an estimate until the RFID reader
is measured.

**The cell.** A single 8870129 LiPo pouch, 3.7 V nominal, sold as 10,000 mAh. Treat that rating as
unproven: the code means 8.8 × 70 × 129 mm, which is 79.4 cm³. 10 Ah at 3.7 V is 37 Wh, or
**466 Wh/L**, well above what a LiPo pouch delivers (250-300 Wh/L is typical). The honest planning
figure is **20-24 Wh, i.e. 5,400-6,400 mAh**, pending a discharge test.

**Single cell is a fixed constraint.** The 1S LiPo packs were already bought for the previous
iteration. Nothing below asks for a different battery: a single cell is enough, and what has to
change is the converter topology, not the chemistry.

**The cell cannot feed the PTM2-3-S5-S directly.** A LiPo runs 4.2 V full to 3.0 V empty; that
converter's input range is 2.97-3.63 V. It has to hang off a regulated 3.3 V rail, which in the
original design means:

```
cell 4.2 V → linear regulator 3.3 V (~79%, the rest is heat) → boost 5 V (~80%) ≈ 63% end to end
```

For an always-on node that throws away about a third of the pack. Both rails should instead come
off the cell directly:

```
                  ┌── boost → 5 V (~90%) ────────→ RFID reader
cell 3.0-4.2 V ───┤
                  └── buck-boost → 3.3 V (~90%) ─→ MCU and radio
```

A buck-boost is required on the 3.3 V rail, not an LDO: the cell crosses 3.3 V as it discharges, so
a linear regulator would brown out and strand the bottom of the curve. The dev-board LDO is worse
still — an AMS1117 needs roughly 4.4 V in to hold 3.3 V out, which a LiPo provides only when nearly
full. Feed the board's 3V3 pin from the buck-boost and bypass its regulator.

Size the 5 V boost above the reader's real current draw, which is still unmeasured and which the
0.4 A PTM2 may not cover in any case.

**If runtime has to grow without changing the battery**, cells go in **parallel**: same voltage,
more capacity, and the packs are already on hand. Series is a different animal and is not worth it
here — it needs a balancing BMS and turns a simple node into a battery-management problem.

**The servo has its own supply.** Sensing (reader, MCU, radio) runs off the LiPo; the trap release runs off a separate 4xAA pack, so a firing servo cannot drag down the rail the node needs to stay alive. The budget below covers the sensing domain only. See [wiring](hardware/wiring.md#two-supplies-one-ground).

**The draw.** Under R7 nothing sleeps, so consumption is continuous:

| Load | Estimate |
|------|----------|
| ESP32 associated to Wi-Fi, listening | ~80-100 mA |
| ESP32 with LoRa in continuous receive | ~40-50 mA |
| RFID reader (134.2 kHz field, always energised) | ~30-100 mA, **unmeasured** |

Roughly **2 to 5 Ah per node per day**. Note what that table says about the radio: **LoRa halves the
always-on cost versus Wi-Fi**, which makes it the better choice even for a node that has the access
point in range. Transmitting is not the problem — a LoRa packet is ~120 mA for ~100 ms. Staying
awake is.

### 2.3 Bandwidth constraint

The existing corpus holds 8,225,579 readings in 1,326 files: about **6,200 readings per unit per
day**, ~74 KB raw. At Meshtastic's Long Fast preset (1.07 kbps theoretical) that is ~9 minutes of
airtime per unit per day before headers, hops or retransmissions. With ten units sharing one
channel, **raw readings do not fit over LoRa**. Visits do, and that is what ruling 2 is about.

### 2.4 Open questions

| # | Question | Why it blocks |
|---|----------|---------------|
| 1 | What battery capacity does each node carry, and how many days are expected between service visits? | Under R7 nothing sleeps. The estimate gives days, not weeks; if that does not match the expectation, R7 or the power source has to change. |
| 2 | Is there a location with permanent power for the gateway, near the access point or mains? | The gateway listens continuously and is the one node that should not be on battery. |
| 3 | How fast must a capture alert reach a person? Seconds, minutes, or within an hour? | Sets how hard the retry path has to work, and what happens when the gateway is unreachable. |
| 4 | What does the RFID reader module draw? | It is the dominant load. The module model is still unidentified and its datasheet is missing. |
| 5 | Who receives the capture alert, and on what device? | Decides whether the station needs a server, a phone app or SMS/LTE. |
| 6 | Does a trap fire on any tag in a shared list, or does each trap have its own? | Affects the configuration model in R3 and whether `SET_TARGETS` is ever broadcast. |
| 7 | Can a fired trap be re-armed remotely, or does it always need a person on site? | Affects the state machine and the servo mechanism. |

---

## 3. Architecture

### 3.1 Shape of the system

```mermaid
flowchart TB
    subgraph field["Field — battery powered"]
        RN["Reader node<br/>ESP32 + RFID reader"]
        TN["Trap node<br/>ESP32 + RFID reader + servo"]
        RN2["Reader node<br/>…up to 10 nodes"]
    end

    subgraph station["Field station — permanently powered"]
        GW["Gateway<br/>radio link"]
        UI["Local UI<br/>arm · targets · alerts"]
        ST["Storage<br/>raw CSV files"]
    end

    OP(["Operator"])
    AN["Analysis app<br/>desktop, off-site, later"]

    RN -.->|"radio: events"| GW
    TN -.->|"radio: events"| GW
    RN2 -.->|"radio: events"| GW
    GW --> UI
    GW --> ST
    UI --> OP
    ST -->|"raw files, carried or synced"| AN
```

Two node types, one firmware repository. A trap node is a reader node with a servo and a target-tag
list, so they share the RFID parser, the radio layer and the configuration store. Splitting them
into separate repositories would duplicate the protocol on both sides of a link that has to stay in
lockstep.

### 3.2 Responsibilities

| Component | Owns | Does not own |
|-----------|------|--------------|
| Reader node | Reading tags, timestamping, storing readings, reporting visits | Any decision about trapping |
| Trap node | Everything a reader node does, plus matching against its target list and firing the servo | Deciding *whether* it is armed — the station tells it, and it remembers |
| Field station | Gateway to the nodes, operator UI, alert delivery, raw file storage, config distribution | Scientific analysis |
| Analysis app | Visits, presence, returns, exports, quality reporting | Anything real-time or device-facing |

### 3.3 Design rulings

Treat these as decided unless the field says otherwise.

1. **The firing decision is local.** The node that reads the tag moves its own servo, and decides on
   its own. No network hop sits in the trigger path: a lost packet or a restarted access point must
   never cost a capture.
2. **The radio carries events, never raw readings.** A feeding animal produces dozens of reads per
   visit; the node collapses them into one visit event. Raw readings stay on the node's card, which
   remains the source of truth. Section 2.3 is why.
3. **Star first, mesh as a documented fallback.** Under R7 every node is awake, so relaying is
   technically available and is the answer for a trap that cannot reach the gateway on its own. It is
   not the default: a single LoRa hop already covers kilometres, and every relayed packet costs
   airtime on a shared channel. Add hops only for traps that measure a bad link.
4. **The radio sits behind an interface.** ESP-NOW is the cheapest way to get two nodes talking on
   the bench; LoRa is what reaches across the site. The protocol is defined independently of both, so
   the transport can change without touching trap logic.
5. **Sleep is a network-wide policy.** Either every node sleeps or none does, so a node is never
   asleep while its neighbours relay. Both modes must work without per-node exceptions.

### 3.4 What happens on a capture

```mermaid
sequenceDiagram
    participant A as Tagged animal
    participant N as Trap node
    participant S as Field station
    participant P as Operator

    A->>N: PIT tag read (UART, Modbus frame)
    N->>N: match against local target list
    N->>N: fire servo
    N->>S: CAPTURED (ack required)
    S-->>N: ACK
    S->>P: alert — which trap, which tag, when
    Note over N,S: unacknowledged? retry with backoff,<br/>and keep reporting state = fired in every heartbeat
```

The node never waits for the network to decide. Everything after "fire servo" is reporting.

### 3.5 Trap states

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Armed: ARM
    Armed --> Idle: DISARM
    Armed --> Fired: target tag read
    Fired --> Idle: serviced on site
    Idle --> Fault: reader silent · servo stalled · clock unset
    Armed --> Fault: reader silent · servo stalled
    Fault --> Idle: cleared
    note right of Armed
        Survives a reboot and a dead link.
        An armed trap stays armed.
    end note
```

### 3.6 Data flow

**Real time, over the radio, small.** Tag read → visit event → station → operator UI. A capture
alert takes the same path, acknowledged and retried until the station confirms it.

**Bulk, over storage, large.** Every reading is written locally in the same CSV layout the analysis
app already ingests. The station collects those files when a node is reachable; until then the
node's card is the source of truth. This is the path that works today, and it must keep working when
the radio does not.

### 3.7 The two contracts

Four repositories, two contracts. Everything else is internal to one of them.

1. **[The wire protocol](protocol/messages.md)** — between nodes and the station. The nodes are
   written in C and the station in Python, so the contract lives as a versioned document, not as a
   shared library. It defines an 8-byte header, the uplink and downlink message catalogue,
   acknowledgement and retry rules, and `targets_version` as the configuration handshake.
2. **The raw file format** — between the station and the analysis app. The station does not invent a
   format: it writes the CSV layout the analysis app already ingests and validates against the legacy
   pipeline. See `feeder-analysis/openspec/changes/rfid-pipeline-refactor/specs/raw-ingest/`.

---

## 4. Roadmap

```mermaid
flowchart LR
    P0["P0<br/>ESP32 reads tags"] --> P1["P1<br/>Local trapping"]
    P1 --> P2["P2<br/>Two nodes talking"]
    P2 --> P3["P3<br/>Field station"]
    P3 --> P4["P4<br/>Range and scale"]
    P4 --> P5["P5<br/>Power"]
    P5 -.->|"unlocks"| P6["Sleep policy<br/>configurable"]
```

| Phase | Goal | Done when | Covers |
|-------|------|-----------|--------|
| P0 | ESP32 reads tags | The reader's Modbus frames are parsed on an ESP32 and tags print to the console | — |
| P1 | Local trapping | A tag in the NVS target list fires the servo, with no radio involved | R2 (local half) |
| P2 | Two nodes talking | ESP-NOW link, capture alert and heartbeat, acknowledged and retried | R2, R4, R5 |
| P3 | Field station | Raspberry Pi gateway with a local UI: arm and disarm, edit targets, see alerts and armed state | R3, R4, R5 |
| P4 | Range and scale | LoRa behind the same interface, ten nodes in the field | R1, R6 |
| P5 | Power | Reader current measured, budget closed, solar, configurable sleep policy | R7 |

Phases P0 to P2 run on bench power. No schedule is attached to these phases on purpose: the
sequence is what matters, and the dates depend on hardware that has not been measured yet.

### 4.1 What is worth doing early even though it looks premature

- **Keep the radio behind an interface from P2**, so P4 swaps the transport instead of rewriting the
  node.
- **Leave an accessible shunt point on the reader's 5 V line**, so closing the energy budget in P5
  takes minutes rather than a disassembly.
- **Decide how one firmware repository produces two binaries before writing components**, not after.

---

## Annexes

- [Node ↔ station protocol](protocol/messages.md) — message catalogue and reliability rules
- [Node wiring](hardware/wiring.md) — ESP32 pinout, level-shifting and the rules that protect the hardware
- [Repository map](../README.md) — what each repository owns
