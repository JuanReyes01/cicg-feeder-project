# Bench protocol — what to exercise, in what order, and how each thing fails

A repeatable pass over one trap, one gateway and one station. Written 2026-09-27,
against the single-board trap (`[env:trap]`), the USB-serial gateway
(`[env:gateway]`) and `feeder-station --transport serial`.

**It is written for one tag.** The site has exactly one, and that is not the
limitation it looks like: the variable that separates "a visit" from "a capture"
is the *target list*, not the tag. Driving the list instead of swapping tags
exercises `SET_TARGETS` and `TARGETS` on the way past, which two tags would let
you skip.

## How to read a check

Each one names its **precondition**, the **action**, what **passing** looks like,
and — the part that matters most here — **what failing looks like**.

That last column exists because of this project's own history. Every fault found
on 2026-09-27 was first misdiagnosed, and always in the same direction: the
symptom pointed at the radio, or at the firmware, while the fault was a loose
jumper, a transport mismatch, a stale build cache, or a group membership. A
protocol that only says "it should work" sends you back down those paths. So each
check says what its failure is *actually* evidence of.

Two rules that are cheaper than any check below:

- **A fix that works and then stops working is not a fix.** Logic bugs fail
  identically every time. A symptom that degrades is something continuous getting
  worse — a marginal joint, a draining cell, a converter sagging.
- **Check the transport before the radio.** `/health`'s `link.transport` must
  match the flashed build. If they disagree, nothing about the radio is in
  question yet. That mismatch cost an hour once, and produced a written claim
  that ESP-NOW discovery was fragile, which had to be retracted.

## Cycle states on the wire

The console prints `cycle state N`. `0` idle, `1` arming, `2` armed, `3` fired.

---

## Pre-flight

Three checks, none of which needs the trap to do anything. They have between them
caught a loose data line three times, a stale test binary three times, and a
board on the wrong radio channel twice.

| | Action | Passing | Failing means |
| --- | --- | --- | --- |
| **P1** | Power the RFID module, then reboot the node and read its console | `probe GPIO14` reports edges, and **no** `the line is held low` warning | The line idles LOW. A serial line must idle HIGH, so this is the module unpowered or a marginal joint — not a firmware problem. Measure the idle level; continuity alone passes through a joint that will still fail. |
| **P2** | `curl -s localhost:8000/health` | `link.transport` matches the flashed build, `connected: true`, `frames_in` climbing, `decode_errors` and `payload_errors` both `0` | `frames_in: 0` with `connected: true` and `frames_out` climbing is the gateway not relaying — reset the gateway (below), do not reflash. `payload_errors` climbing is a real protocol disagreement between the two halves. |
| **P3** | `rm -rf .pio/build/native && pio test -e native` | A test count at or above the last recorded one | A count that moved without a source change is the tool talking, not the code. PlatformIO will report PASSED on a stale binary, silently. |

---

## Phase A — the servo alone

No tag, no reader. The module can stay unpowered.

| | Precondition | Action | Passing | Failing means |
| --- | --- | --- | --- | --- |
| **A1** | Trap idle | `POST /api/traps/1/arm` | Console: `ARM downlink: starting the sweep (cycle state now 1)`, then `cycle state now 2`. Physically the arm sweeps *toward* the trigger and the cord catches. `/api/traps` → `state: armed`, `pending_command: null` | `pending_command` stuck at `"arm"` is the node never confirming — an uplink problem, not a servo one. The arm moving *away* is the horn mounted differently or the sweep direction inverted; the geometry is in `platformio.ini`, not in a source file. |
| **A2** | Armed | Wait 4 s, watch the console | `servo: PWM resumed, cycle state 2, angle 50` then `servo: PWM released, cycle state 2, angle 50`, about 3 s apart | No `released` line means the firmware is still driving a stall. Do not try to settle this with a multimeter — a driving servo at 50° averages 0.17 V and a released one ~0 V, and bench noise sits between them. The log is the instrument. |
| **A3** | Armed, PWM released | Push the arm gently by hand | It moves freely and stays where you put it | It fights back and snaps to 50 → the PWM is still going out, contradicting A2. |
| **A4** | Armed | `POST /api/traps/1/arm` again | Console reports the current state and **does not re-sweep** | A second sweep means a repeated command is not idempotent. Every receiver in this protocol must be safe to apply twice. |
| **A5** | Armed | `POST /api/traps/1/disarm` | The arm returns to rest, the cord releases, `state: idle` — **never** `fired` | `state: fired` after a disarm is the one thing this must never do: it would record a capture that did not happen. |
| **A6** | Armed, cord set | Disconnect the cell, wait, reconnect | **The arm does not move**, the cord stays trapped. Console: `trap: restored ARMED at angle 50 from NVS -- NOT observed this boot`. `/api/traps` still `state: armed` | The arm returning to rest is the trap releasing in silence — the fault this whole persistence path exists to prevent. `state: idle` on the page with the cord still trapped is the same fault seen from the other end. |
| **A7** | Idle | Disconnect and reconnect the cell | Comes back `idle` at rest, no restore warning | A restored `armed` on a trap that was idle would be a false armed state, which is worse than a false idle one. |

---

## Phase B — the reader alone

The trap may be idle throughout. Nothing should move.

| | Precondition | Action | Passing | Failing means |
| --- | --- | --- | --- | --- |
| **B1** | Module powered, P1 passed | Pass the tag once | `alive, ... LED edges:` climbing, and the read reaches `GET /api/reads` | Edges climbing but no read reaching the station is a decode or uplink problem, and P2 tells you which. No edges at all is P1 again. |
| **B2** | — | Pass the tag five or six times slowly | **Each pass is its own row**, grouped under one tag in the page | One row for many passes means the batching is collapsing distinct reads. Each visit is a datum; the study needs them individually. |
| **B3** | — | Leave it alone for five minutes | No new reads | Phantom reads are a floating line, which is P1 with the module powered. |
| **B4** | First time this tag has ever been seen | Check `GET /api/specimens` | It appears as a new specimen, **not** of interest | A tag that reads but never enters the roster means the read is landing outside the transaction that grows it. |

---

## Phase C — a visit that is not a capture

The observation path, and the reason the feeder is worth more than a trap.

| | Precondition | Action | Passing | Failing means |
| --- | --- | --- | --- | --- |
| **C1** | Trap **idle**, tag in the roster | Pass the tag | The read lands. **Nothing moves.** `state` stays `idle` | Any servo movement on a disarmed trap is a firing path that ignores state. |

---

## Phase D — the safety case: armed, and the visitor is not wanted

**This is the most important check in the document.** A trap armed for one species
must not catch another. With one tag, you get here by emptying the node's list
rather than by finding a second tag.

| | Precondition | Action | Passing | Failing means |
| --- | --- | --- | --- | --- |
| **D1** | Tag in the roster, marked of interest | `PATCH /api/specimens/{tag}` setting of interest **false** | `/api/traps` → `targets: []`, and then `reported_targets: []` once the node confirms, with `targets_match: true` | `targets_match` staying `false` is the node not applying the empty list. `targets_match: true` while `reported_targets` is `null` would be a fabricated agreement — the API must answer `null` for "we cannot say". |
| **D2** | D1 confirmed, node's list empty | Arm the trap, then pass the tag | The read lands, the trap **does not fire**, `state` stays `armed` | A fire here is an animal caught that should have been let go. Stop and fix this before anything else in this document. |

---

## Phase E — a capture

| | Precondition | Action | Passing | Failing means |
| --- | --- | --- | --- | --- |
| **E1** | Tag in the roster | `PATCH /api/specimens/{tag}` setting of interest **true** | `targets` shows the tag; the node applies it and answers unprompted; `targets_match` becomes `true` with `reported_targets_version` bumped | `targets_match: false` that never resolves is `SET_TARGETS` not being applied — check whether the node reports a *partial* reassembly. |
| **E2** | E1 confirmed, trap armed, cord set | Pass the tag | The arm releases fast, the cord frees. `state: fired`, a `capture` on the page with the tag and a time. Console shows the PWM resume and release | `state: fired` with no capture recorded, or a capture with no tag, is the record diverging from the event. `fired` while the arm did not move is the open-loop gap: the firmware reports the angle it commanded, never the angle reached. |
| **E3** | Fired | Pass the tag again | No second capture; the trap stays `fired` until a person clears it | A re-arm or a second capture from a fired trap invents an event. |

---

## Phase F — persistence and honesty

What the field will do to this rig whether you test it or not.

| | Precondition | Action | Passing | Failing means |
| --- | --- | --- | --- | --- |
| **F1** | Trap armed, a target list set, reads recorded | Disconnect the cell, reconnect | `boot_count` increments, `msg_id` restarts low, and **the station keeps accepting frames without its database being touched**. `targets: restored version N` on the console | Frames silently stopping is the dedup window rejecting a restarted node — the fault that once forced the bench database to be wiped eight times in one day. `/health` stays green while this happens, which is what makes it expensive. |
| **F2** | Station running with real data | Restart the station | The trap reappears with its state, its targets and its roster. Not blank | A blank page after a restart is rehydration failing, and it looks exactly like a node that has gone quiet. |
| **F3** | Everything healthy | Reset the gateway | The reader rediscovers it within about 5 s and frames resume | No rediscovery is the discovery fault; the remedy is resetting the **gateway**, not reflashing both boards. |
| **F4** | Everything healthy | Switch the node off and leave it off for longer than `silence_after` (**15 minutes** by default — the one check here that costs wall-clock time) | `reachable` and `trustworthy` both go `false`, and the page renders the card as `no-contact` with a bold **"⚠ SIN CONTACTO — este estado puede estar desactualizado"** badge and a relative "Últ. contacto: hace N minutos". The last known state stays visible and is marked | A trap still reading `reachable: true` well past the threshold is the project's characteristic defect: state that was true once, presented as true now. **Do not read `state_may_be_stale` as the staleness signal here** — it means something narrower (the state was rehydrated from the database rather than heard live this session, and it clears on the next live report), so `false` beside a 17-minute-old state is correct, not a bug. Measured 2026-09-27 at 17.4 minutes of silence: `reachable` false, `trustworthy` false, `state_may_be_stale` false, and the operator correctly warned. That field's name invites this exact misreading — the badge is what an operator actually sees. |
| **F5** | Station with no history for this node | Wipe the station database, restart, wait | The station asks, the node answers, and `reported_targets` shows what the trap is **actually** hunting while `targets` is empty and `targets_match` is `false` | `targets: []` with `reported_targets: null` and no `targets_fetch_pending` means nothing asked. Before `GET_TARGETS` existed, a fresh station showed an empty list for a trap that was hunting, with no way to tell. |

---

## What this protocol cannot prove

Named so nobody mistakes a full pass for a deployable trap.

- **That the arm reached the mechanical stop.** A hobby servo closes its position
  loop inside its own case; there are three wires and none of them carries a
  reading back. `state: armed` means the firmware finished counting degrees. A
  limit switch on one GPIO would close this, and the code is already shaped for
  it. Two servos died before the travel was measured, and that is the evidence
  that the feedback never reaches the firmware.
- **Anything about radio range.** Everything here happens on one bench. ESP-NOW is
  now the node's only link, so its range is a hard requirement rather than a
  convenience, and it is unmeasured at the site.
- **Anything about autonomy.** No current draw has been measured and there is no
  battery reading, so how long a trap survives unattended is unknown.
- **That the SD card's format matches what the analysis pipeline reads.** Asserted as
  satisfied in several places and known to be false; see `pending.md`.
