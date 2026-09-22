# Node ↔ station protocol, v1 (draft)

Status: draft, 2026-09-22. Not implemented yet. This document is the contract: the firmware (C) and
the station (Python) each implement it, and neither owns it.

## Scope and principles

- **Transport agnostic.** The same frames travel over ESP-NOW on the bench and LoRa in the field.
  Nothing here assumes a transport beyond a maximum frame size.
- **Small.** A frame fits in 250 bytes, the ESP-NOW v1 limit and a sane LoRa payload.
- **Events, not readings.** Raw readings never cross this protocol. Visits and captures do.
- **Every message is acknowledged.** The sender retries until it sees an ACK or gives up loudly.
- **The node is the authority on its own state.** The station asks; the node reports what is true.

## Frame

| Offset | Size | Field | Notes |
|--------|------|-------|-------|
| 0 | 1 | `proto_ver` | 1 for this document. A node rejects frames it does not understand and says so. |
| 1 | 1 | `msg_type` | See the catalogue below. |
| 2 | 2 | `node_id` | Sender for uplink, target for downlink. `0xFFFF` broadcasts. |
| 4 | 2 | `msg_id` | Increments per sender. The pair (`node_id`, `msg_id`) identifies a message. |
| 6 | 1 | `flags` | bit0 `ack_required`, bit1 `retransmission`. |
| 7 | 1 | `payload_len` | ≤ 200. |
| 8 | n | `payload` | Little-endian fields. |

Timestamps are UTC seconds since the Unix epoch, `uint32`. Tags are the reader's 7 raw bytes, the
same bytes the logger writes as 14 hex characters.

## Uplink, node to station

| Type | Name | Payload |
|------|------|---------|
| `0x01` | `HELLO` | `fw_version[3]`, `app` (0 reader, 1 trap), `targets_version`, `boot_count` |
| `0x02` | `HEARTBEAT` | `state`, `battery_mv`, `clock_epoch`, `clock_source`, `targets_version`, `reads_today`, `last_read_epoch` |
| `0x03` | `VISIT` | `tag[7]`, `start_epoch`, `duration_s`, `read_count` |
| `0x04` | `CAPTURED` | `tag[7]`, `epoch`, `state_after` |
| `0x05` | `FAULT` | `code`, `detail[..]` — reader silent, servo stalled, SD failure, clock unset |
| `0x7F` | `ACK` | `acked_msg_id`, `status` |

`state`: 0 idle, 1 armed, 2 fired, 3 fault. `clock_source`: 0 unset, 1 RTC, 2 GPS.

`HEARTBEAT` answers requirement R5: the station knows which traps are armed because every node keeps
saying so, not because the station remembers what it once commanded.

## Downlink, station to node

| Type | Name | Payload |
|------|------|---------|
| `0x81` | `ARM` | `expires_epoch` (0 = until disarmed) |
| `0x82` | `DISARM` | — |
| `0x83` | `SET_TARGETS` | `targets_version`, `seq`, `seq_total`, `count`, `tag[7] × count` |
| `0x84` | `GET_STATE` | —, answered with `HEARTBEAT` |
| `0x85` | `TIME_SYNC` | `epoch` |
| `0x7F` | `ACK` | `acked_msg_id`, `status` |

A 200-byte payload carries 27 tags, so a longer list is split with `seq`/`seq_total` and applied only
once every part has arrived. Until then the node keeps running its previous list.

## Reliability

- **Acknowledgement.** Any frame with `ack_required` is retried with exponential backoff: 1 s, 2 s,
  4 s, 8 s, then every 30 s.
- **`CAPTURED` is special.** It is retried until acknowledged, for as long as the node has power,
  because an animal is waiting. It is also repeated in every `HEARTBEAT` through `state = fired`, so
  a lost alert still surfaces at the next beat.
- **Deduplication.** Receivers keep the last N `(node_id, msg_id)` pairs and ignore repeats. Every
  message must be safe to apply twice.
- **`targets_version` is the configuration contract.** The station resends `SET_TARGETS` until the
  node's `HEARTBEAT` reports the version it expects. An edit that has not been delivered is visible
  in the UI as a pending change, never silently assumed.
- **A node never depends on the station to be safe.** If the link is down, an armed trap stays armed
  and keeps working, and a fired trap keeps trying to tell someone.

## Open questions

| # | Question |
|---|----------|
| 1 | Do frames need encryption and authentication? ESP-NOW offers it for up to 7 peers by default; LoRa needs it built in. Who could plausibly interfere at the site? |
| 2 | Are target lists per trap or shared by the whole network? This decides whether `SET_TARGETS` is ever broadcast. |
| 3 | Can a fired trap be re-armed remotely, or does the mechanism always need a person? |
| 4 | What is the heartbeat interval? It sets how fast the UI notices a dead node, and it costs airtime on a shared channel. |
| 5 | Does the station need to reach nodes through another node (relaying), and if so, does the frame need a hop count and a route field in v1? |
