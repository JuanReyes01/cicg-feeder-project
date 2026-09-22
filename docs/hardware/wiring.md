# Node wiring

Status: draft, 2026-09-22. Proposed pinout for an ESP32 node, derived from the original
Feather M0 design. Not yet built or verified on hardware.

Board assumed: **ESP32 DevKit v1 (WROOM-32)**. On a WROVER module GPIO16 and GPIO17 are wired to
PSRAM and cannot be used; pick other pins there.

## What the original design does

From WinterLab-Berlin
[Outdoor_RFID_Logger](https://github.com/WinterLab-Berlin/Outdoor_RFID_Logger) (`defs.h`,
`rfid.cpp`, `gps_time.cpp`):

- The reader speaks **UART, 19200 baud, 8E1** — even parity, which is easy to miss.
- `RFID_EN` (pin 16) powers the reader on and off to save battery.
- The reader's RX line doubles as the **wake source**: `attachInterruptWakeup(RFID_RX, ..., CHANGE)`.
  An incoming byte pulls the MCU out of deep sleep.
- The GPS runs on a second UART at 9600 with its own enable pin and a PPS line for the
  one-pulse-per-second signal.

## RFID reader module

The module exposes Vcc (5 V), GND, on/off, TXD, RXD and LED. Its model is still unidentified, so its
supply current and logic levels are unverified.

| Module pin | Feather M0 | ESP32 | Note |
|---|---|---|---|
| Vcc (5 V) | — | External 5 V supply, **not the 3V3 pin** | The dev board's regulator cannot carry it |
| GND | GND | **GND, shared with the ESP32** | Mandatory, see below |
| TXD | 0 (RX1) | **GPIO27** (UART2 RX) | Through a 5 V → 3.3 V divider |
| RXD | 1 (TX1) | **GPIO26** (UART2 TX) | Direct, unless the module needs true 5 V |
| on/off | 16 | **GPIO25** | May need a level shifter, see below |
| LED | unused | **GPIO33** (input) | Optional, through a divider |

GPIO27 is chosen deliberately: it is an RTC GPIO, so it can wake the ESP32 from deep sleep through
`ext0`, the way the original firmware wakes on the RX line. GPIO16 and GPIO17 cannot do that.

## GPS

| Signal | Feather M0 | ESP32 |
|---|---|---|
| GPS TX | 11 | **GPIO16** (UART1 RX), 9600 baud |
| GPS RX | 10 (dummy) | **GPIO17** (UART1 TX) — the original never connects it |
| ENABLE | 15 | **GPIO4** |
| PPS | 14 | **GPIO35** (input only, which is enough) |

## Rest of the node

| Function | ESP32 | Note |
|---|---|---|
| SD card (SPI) | MOSI 23, MISO 19, SCK 18, CS 5 | The Feather had it built in |
| RTC (I2C) | SDA 21, SCL 22 | |
| RTC interrupt | GPIO32 | RTC GPIO, wakes on the countdown timer |
| Servo / reward output | GPIO13 | Through a driver, never straight off the pin |
| Light barrier | GPIO14 | RTC GPIO |
| Battery level | GPIO34 | ADC1 through a divider — **ADC2 is unusable while Wi-Fi is on** |

**Do not use** GPIO6-11: they are wired to the flash. Keep GPIO0, 2, 12 and 15 free of signals that
are active at boot — they are strapping pins and will stop the board from starting.

## Three rules that have already cost time here

1. **Common ground.** The 5 V supply, the reader and the ESP32 share a ground. A servo on this
   project once buzzed without moving for exactly this reason: the PWM signal had no reference.
2. **No 5 V on a GPIO.** ESP32 pins are not 5 V tolerant. Before wiring TXD, power the module and
   measure its idle level (it idles high). At 5 V, divide it: 1.8 kΩ in series and 3.3 kΩ to ground
   gives 3.23 V. At 3.3 V, connect it directly.
3. **`on/off` may ignore 3.3 V.** If it is a 5 V logic enable, its high threshold can sit above what
   the ESP32 outputs. Check the datasheet or measure it; a small MOSFET or a level shifter fixes it.
   A GPIO cannot power the module directly either — it does not source that current.

## Power

The 3.3 V to 5 V converter found on the existing hardware is a **Bel/CUI PTM2-3-S5-S**: isolated,
2 W, 5 V at 0.4 A, SIP7. Two findings about it are recorded in
[the requirements](../requirements/trap-network-requirements.md): a LiPo cell cannot feed it
directly (4.2 V full versus a 3.63 V input maximum), and the resulting chain wastes about a third of
the pack. Do not carry that chain into the new node without revisiting it.
