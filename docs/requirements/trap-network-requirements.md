# Trap network — requirements

Status: draft, 2026-09-22. Collected from the client conversation; not yet validated in the field.

**Current phase: prototype.** The node runs on bench power and the energy budget below is an
estimate, deferred until the RFID reader's current draw is measured. Nothing in the prototype should
assume a final power architecture. Two things are worth carrying anyway, because they are cheap now
and expensive later: keep the radio behind an interface so LoRa and ESP-NOW stay interchangeable,
and leave an accessible shunt point on the reader's 5 V line so the measurement takes minutes.

## Context

Today a trap is a standalone ESP32 with a servo and two buttons (`src/main.c`): a person arms it
by hand and fires it by hand. The next version must work as a network of traps that fire on their
own when a target animal is read, and that report to a person who is not standing next to them.

The RFID side already exists and is proven. Feeders run the WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) firmware on an
Adafruit Feather M0 Adalogger: it reads an external RFID reader module over UART (19200 8E1,
Modbus RTU), timestamps readings with GPS time and writes them to an SD card. The analysis
pipeline that consumes those CSVs lives in `feeder-analysis`.

The study site is in Fusagasugá, Colombia. There is Wi-Fi coverage in the feeder area, but the
client wants to place traps beyond its reach.

## Requirements

| ID | Requirement |
|----|-------------|
| R1 | Traps must work at increasing distance from the Wi-Fi access point. |
| R2 | The system must deliver an activation signal that deploys a trap. |
| R3 | The set of RFID tags a trap is trying to catch must be configurable and editable remotely. |
| R4 | When a trap captures an animal, the user must be notified, and the notification must identify which trap fired. |
| R5 | The system must report which traps are currently armed. |
| R6 | The network must support at least 10 traps. |
| R7 | Monitoring runs 24 hours a day: no node sleeps. Sleep is a network-wide policy — either every node sleeps or none does, never a mix. The policy must become configurable in a later iteration. |

### What each requirement implies

- **R1** rules out Wi-Fi as the only transport. Wi-Fi extension by mesh hops costs roughly half the
  throughput per hop and needs a powered relay at every hop. A sub-GHz link (LoRa, 915 MHz for this
  region) reaches kilometres in a single hop and is the cheaper answer to distance.
- **R2** is a downlink (server or operator to trap). Arming is not time critical: minutes of latency
  are acceptable. The *firing* decision is different and is stated separately below.
- **R3** is versioned configuration state per trap. A trap must be able to report which version of the
  target-tag list it is currently running, so an operator can tell a delivered edit from a pending one.
- **R4** is the only latency-critical uplink in the system. An animal held in a trap is an animal
  welfare problem, so a capture alert must be acknowledged end to end and retried until it is.
- **R5** is periodic state: armed / disarmed / fired, plus battery, clock and config version.
- **R6** fits within LoRa and ESP-NOW limits. ESP-NOW allows 20 peers (7 encrypted by default,
  up to 17). Meshtastic scales past 40 nodes before it throttles broadcast intervals.
- **R7** removes the night sleep window the original logger firmware uses (`NIGHT_START_HR` in
  `defs.h`) and goes further: in this mode nodes stay awake permanently. Radio latency stops being a
  design problem in both directions, and battery life becomes the binding constraint of the whole
  system. Because sleep is network-wide, the protocol never has to reach a node that is asleep while
  its neighbours are awake, which keeps the two modes simple to reason about.

## Constraints

- **Every node runs on battery. There are no solar panels yet**; they are planned for the next
  iteration.
- **The cell is a single 8870129 LiPo pouch, 3.7 V nominal, sold as 10,000 mAh.** Treat that rating
  as unproven: the code 8870129 means 8.8 x 70 x 129 mm, which is 79.4 cm3. 10 Ah at 3.7 V is 37 Wh,
  or 466 Wh/L, well above what a LiPo pouch delivers (250-300 Wh/L is typical). The honest planning
  figure is **20-24 Wh, i.e. 5,400-6,400 mAh**, pending a discharge test.
- **The cell cannot feed the PTM2-3-S5-S directly.** A LiPo runs 4.2 V full to 3.0 V empty; the
  converter's input range is 2.97-3.63 V. It must hang off a regulated 3.3 V rail, which in the
  original design means battery -> linear regulator (~79% at best, the rest is heat) -> boost to 5 V
  (~80%): about 63% end to end. For an always-on node that wastes roughly a third of the pack. A
  single boost stage straight from the cell to 5 V (~90%) is the fix, sized for the reader's real
  current, which the 0.4 A PTM2 may not cover.
- **Under R7 nothing sleeps, so the energy budget is a continuous draw.** Order of magnitude,
  pending measurement: an ESP32 associated to Wi-Fi and listening averages ~80-100 mA; the same MCU
  with a LoRa radio in continuous receive is closer to ~40-50 mA; the RFID reader, which energises
  a 134.2 kHz field, is likely another 30-100 mA. That is roughly **2 to 5 Ah per node per day**. A
  four-cell 18650 pack (~13 Ah) lasts on the order of 3 to 6 days. Transmitting is not the problem:
  a LoRa packet is ~120 mA for ~100 ms. Staying awake is.
- **Sleep is all or nothing across the network**, so a node is never asleep while its neighbours
  relay. When the network is awake, every node can relay; when it sleeps, nothing can. The design
  must work in both modes without a per-node exception.
- **Bandwidth.** The existing corpus (`feeder-analysis`, `design.md`) holds 8,225,579 readings in
  1,326 files: about 6,200 readings per unit per day, ~74 KB raw. At Meshtastic's Long Fast preset
  (1.07 kbps theoretical) that is ~9 minutes of airtime per unit per day before headers, hops or
  retransmissions. Raw readings do not fit over LoRa for 10 units.

## Design rulings

These follow from the constraints above and should be treated as decided unless the field says
otherwise.

1. **The firing decision is local.** The node that reads the tag is the node that moves the servo,
   and it decides on its own. No network hop is in the trigger path. A lost packet or a restarted
   access point must never cost a capture.
2. **The radio carries events, never raw readings.** Readings are collapsed into visits at the node
   (one arrival/departure event instead of dozens of repeated reads). The SD card stays the source
   of truth for raw data.
3. **Star first, with mesh relaying as the documented fallback.** Under R7 every node is awake, so
   mesh relaying is technically available and is the answer for a trap that cannot reach the gateway
   on its own. It is not the default, because a single LoRa hop already covers kilometres and every
   relayed packet costs airtime on a shared channel. Start as a star around one gateway; add relay
   hops only for the traps that measure a bad link.
4. **Both directions are immediate while the network is awake.** Alerts (R4) are acknowledged and
   retried until confirmed; commands and configuration (R2, R3) are delivered on the spot. The
   scheduled-wake-window design is still needed for the future sleep mode, which the nodes' GPS and
   RTC time already make practical, but it is not on the critical path for this iteration.

## Open questions

| # | Question | Why it blocks |
|---|----------|---------------|
| 1 | What battery capacity does each node carry, and how many days are expected between service visits? | Under R7 nothing sleeps. The estimate above gives days, not weeks; if that does not match the expectation, R7 or the power source has to change. |
| 2 | Is there a location with permanent power for the gateway, near the access point or mains? | The gateway listens continuously and is the one node that should not be on battery. |
| 3 | How fast must a capture alert reach a person? Seconds, minutes, or within an hour? | Sets how hard the retry path has to work, and what happens when the gateway is unreachable. |
| 4 | Is the RFID reader module's current draw known? | It is the dominant load. Its datasheet is still missing; the module model is unidentified. |
| 5 | Who receives the capture alert, and on what device? | Decides whether the gateway needs a server, a phone app or SMS/LTE. |
| 6 | Does the trap fire on any tag in its target list, or does it need per-trap lists? | Affects the configuration model in R3. |
| 7 | Can a fired trap be re-armed remotely, or does it always need a person on site? | Affects the state machine and the servo mechanism. |
