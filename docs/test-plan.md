# Test plan: in-circuit test (ICT) and functional test (FCT)

Board: Jetty control and power board, rev B (ATmega2560 on the board). Status:
designed, not yet fabricated; the limits below are design values to be
confirmed on the first boards. Record results on a copy of the sheet in section 6.

The board has 67 test points: top-side 1.5 mm pads on the copper layer,
labelled TP1-TP67 on the silkscreen. The 6-pin ISP header J7 gives access to
MISO, MOSI, SCK and RESET as well. Section 5 lists every test point.

## 1. Equipment

- Bench supply 0-20 V, 5 A, adjustable current limit
- Multimeter with diode and continuity modes
- Oscilloscope, 2 channels, 20 MHz bandwidth limit, ground spring on the probe
- Electronic load 0-5 A (or 1 ohm / 25 W and 2.5 ohm / 10 W power resistors)
- USB-C cable and a USB power meter
- AVR ISP programmer (USBasp), or an Arduino running the "Arduino as ISP" sketch
- Laptop with the Arduino IDE, `avrdude` and `test/fct_jetty_board/fct_jetty_board.ino`
- The rover's 4 encoder gearmotors (wheels off the ground), a jumper for J21 pins 2-3
- Thermometer or thermal camera

## 2. Order of tests

1. Visual inspection (section 3.1)
2. ICT stage A: unpowered (section 3.2)
3. ICT stage B: powered from the bench supply, no loads (section 3.3)
4. ICT stage C: reverse polarity and undervoltage lockout (section 3.4)
5. ICT stage D: rails under load (section 3.5)
6. ICT stage E: MCU bring-up over USB and ISP (section 3.6)
7. FCT: test sketch, motors connected (section 4)
8. FCT with the Jetson Nano (section 4.3)

Stop at the first failure, find the cause (section 7) before powering further.

## 3. In-circuit test

### 3.1 Visual

- Polarity: D1, D2, D4, D7, D9, D12, C1, C2, LEDs D3/D5/D6/D8/D10/D11/D13, Q1, the XT60 J1 (its chamfered end must sit on the "-" mark, and the battery lead's red wire must meet the "+" contact: check with a meter before the first plug-in).
- Pin 1 of U1-U14. U8 (ATmega2560, TQFP-100, 0.5 mm pitch): inspect all four
  sides under magnification for bridges and lifted pins.
- DRV8874 and TPS54560B exposed pads soldered (fillet from the side, or X-ray).
- No bridges on the other fine-pitch parts: U12-U14 (0.5 mm) and the 0.65 mm DRV8874s.
- USB-C J19: the shell tabs are soldered and the 16 signal pads are not bridged.

### 3.2 Stage A: unpowered

Meter on the GND test point TP11 for every measurement.

| Step | Test point | Mode | Expect | Catches |
| --- | --- | --- | --- | --- |
| A1 | TP1 VBAT_IN | resistance | > 1 M ohm | XT60 / fuse shorted to GND |
| A2 | TP3 VBAT | resistance | > 1 k ohm, rising as C1/C2 charge | short on VBAT, TVS fitted backwards |
| A3 | TP6 5V_JET | resistance | > 1 k ohm | buck output short |
| A4 | TP8 5V_LOGIC | resistance | > 500 ohm | buck output short |
| A5 | TP9 MCU_5V | resistance | > 500 ohm | short under U8 or U10 |
| A6 | TP10 3V3 | resistance | > 500 ohm | LDO output short |
| A7 | TP2 VBAT_F (+) to TP3 VBAT (-) | diode | 0.4 - 0.7 V | Q1 missing or reversed |
| A8 | TP8 5V_LOGIC (+) to TP9 MCU_5V (-) | diode | 0.15 - 0.40 V | D7 missing or reversed |
| A9 | TP52 VBUS_F (+) to TP9 MCU_5V (-) | diode | 0.15 - 0.40 V | D12 missing or reversed |
| A10 | TP1 to TP2 | continuity | < 1 ohm | fuse F1 fitted |
| A11 | TP53 USB_DP, TP54 USB_DM | resistance | > 100 k ohm | ESD diode U9 or CH340C shorted |
| A12 | TP50 AVCC to TP9 MCU_5V | continuity | < 1 ohm | ferrite FB1 open |
| A13 | every GND test point (TP11-14, TP66, TP67) to TP11 | continuity | < 1 ohm | GND pour broken |

### 3.3 Stage B: powered, no loads

Supply 14.8 V, current limit 100 mA, connected at J1. No USB, no motors, no Jetson.
The MCU is blank (no bootloader yet), so it runs on its internal 1 MHz clock and
leaves its pins as inputs.

| Step | Test point | Expect min | Expect max | Notes |
| --- | --- | --- | --- | --- |
| B1 | supply current | 10 mA | 50 mA | above 50 mA: stop, check for a hot part |
| B2 | TP3 VBAT | 14.6 V | 14.8 V | drop across Q1 only |
| B3 | TP4 VBAT_SENSE | 2.62 V | 2.72 V | 14.8 V x 22 / 122 = 2.67 V |
| B4 | TP5 U1_EN | 1.4 V | 1.8 V | Jetson buck enabled (above 1.2 V) |
| B5 | TP6 5V_JET | 4.90 V | 5.10 V | |
| B6 | TP8 5V_LOGIC | 4.90 V | 5.10 V | |
| B7 | TP7 U2_PG | 4.5 V | 5.1 V | power good high |
| B8 | TP9 MCU_5V | 4.55 V | 4.95 V | one Schottky drop below 5V_LOGIC at light load |
| B9 | TP10 3V3 | 3.23 V | 3.37 V | |
| B10 | TP50 AVCC | TP9 - 0.05 V | TP9 | through FB1 |
| B11 | TP49 MCU_RST | 4.5 V | TP9 | reset released (10 k pull-up R42) |
| B12 | TP15 DRV_VREF | 2.40 V | 2.55 V | sets the 3.1 A motor current limit |
| B13 | TP16 DRV_NSLEEP | 0 V | 0.2 V | drivers asleep while the MCU pin is an input |
| B14 | TP22, TP30, TP38, TP46 Mx_NFAULT | 4.5 V | 4.95 V | no driver fault (pulled up to MCU_5V) |
| B15 | TP19-20, TP27-28, TP35-36, TP43-44 Mx_OUTx | 0 V | 0.5 V | outputs off while asleep |
| B16 | TP58-61 I2C lines | 3V3 or MCU_5V level | | idle high on both sides of the PCA9306 |
| B17 | LEDs | | | D3 red (VBAT), D5, D6, D8 green on; D13 (USB) off |

Scope checks in stage B (20 MHz limit, probe ground spring to the nearest GND point):

| Step | Point | Expect |
| --- | --- | --- |
| B18 | 5V_JET ripple at TP6 | < 50 mV peak-peak |
| B19 | 5V_LOGIC ripple at TP8 | < 50 mV peak-peak |
| B20 | Start-up of TP6 when the supply is switched on | monotonic rise, no overshoot above 5.3 V |

### 3.4 Stage C: protection

| Step | Action | Expect |
| --- | --- | --- |
| C1 | Supply reversed (-14.8 V at J1), current limit 100 mA | supply current < 1 mA, TP3 VBAT = 0 V, fuse intact |
| C2 | Ramp the supply up from 9 V in 0.1 V steps | TP6 5V_JET switches on between 11.2 V and 11.8 V; TP8 5V_LOGIC on at about 11 V |
| C3 | Ramp down from 13 V | TP6 switches off between 10.2 V and 10.8 V |

### 3.5 Stage D: rails under load

Supply 14.8 V, current limit 3 A. Load each rail at its screw terminal or test point pair.

| Step | Load | Expect | Then |
| --- | --- | --- | --- |
| D1 | 4.0 A on J2 (Jetson output) | TP6 4.85 - 5.10 V, ripple < 80 mV pk-pk | run 10 min: U1, D4, L1 below 85 C |
| D2 | 2.0 A on 5V_LOGIC (any IO port pins 2-1) | TP8 4.85 - 5.10 V | run 5 min: U2, L2 below 85 C |
| D3 | 200 mA on 3V3 (J18) | TP10 3.20 - 3.37 V | U3 below 85 C |
| D4 | D1 and D2 together, then step the J2 load 1 A to 4 A | TP6 dips less than 250 mV | the Jetson rail must not sag when the logic rail is loaded |

### 3.6 Stage E: MCU bring-up

Battery or bench supply disconnected unless the step says otherwise.

| Step | Action | Expect | Catches |
| --- | --- | --- | --- |
| E1 | USB-C to the laptop through the USB meter, no battery | D13 on; TP52 VBUS_F 4.75 - 5.25 V; TP9 MCU_5V 4.35 - 4.95 V; USB current < 60 mA | F2, D12, short on MCU_5V |
| E2 | Same | 5V_LOGIC (TP8) and 3V3 (TP10) stay below 0.5 V | D7 or the buck back-fed from USB |
| E3 | Same | the laptop lists a "USB-SERIAL CH340" port | U10, USB_DP / USB_DM swapped, CC resistors R45 / R46 |
| E4 | ISP programmer on J7 (pin 1 is the square pad), slow clock: `avrdude -c usbasp -p m2560 -B 10` | device signature 0x1E9801 | U8 soldering, crystal not needed yet (internal clock) |
| E5 | Arduino IDE, board "Arduino Mega or Mega 2560", programmer USBasp, Tools > Burn Bootloader | completes without error; fuses read back low 0xFF, high 0xD8, extended 0xFD | |
| E6 | Upload a blink sketch on D27 over USB-C (no programmer) | upload succeeds without pressing SW1; D10 blinks at 1 Hz | crystal Y1 and C48 / C49, auto-reset C52, series resistors R48 / R49 |
| E7 | Scope TP49 MCU_RST during an upload | a low pulse under 1 ms at the start of the upload | C52 or D9 missing |
| E8 | Scope TP55 MCU_TXD0 while the sketch prints `U` at 115200 baud | bit width 8.68 us, within 2 % | wrong crystal or load capacitors, CKDIV8 fuse still set |
| E9 | Press SW1 | TP49 goes to 0 V, the sketch restarts | |

## 4. Functional test

### 4.1 Set-up

- USB-C to the laptop (programming and serial monitor).
- 4 motors on J3-J6, wheels off the ground. Before the first plug-in, check each motor cable with a
  continuity tester: board pin 2 must beep to the encoder's + wire, pin 5 to its GND wire.
- Jumper J21 pin 2 to pin 3 (UART loopback).
- Supply 14.8 V, current limit 5 A.
- Upload `test/fct_jetty_board/fct_jetty_board.ino` over USB-C, serial monitor 115200 baud.

### 4.2 Automatic checks (the sketch prints PASS / FAIL)

| ID | Check | Pass condition | Extra probing |
| --- | --- | --- | --- |
| F1 | Battery sense | A0 reading within 0.4 V of the supply | TP4 |
| F2 | Drivers asleep | nFAULT high, IPROPI < 0.05 V on all four | TP21, TP29, TP37, TP45 |
| F3 | Drivers wake | nSLEEP high, nFAULT stays high | TP16 = 5 V |
| F4 | Each motor forward and reverse at about 30 % | encoder > 50 counts each way, current 0.02 - 3.2 A, no fault | scope Mx_OUT1/OUT2 TPs: 0 / 14.8 V PWM at 490 Hz or 980 Hz; IPROPI TP follows the load |
| F5 | IMU identity | accel chip ID 0x1E at 0x18, gyro chip ID 0x0F at 0x68 | TP58-TP61: clean I2C edges on both sides |
| F6 | IMU gravity | Z axis 0.8 - 1.2 g with the board flat | TP62 / TP63 interrupts if enabled |
| F7 | UART to Jetson | loopback string returns intact | TP64 / TP65: 0 - 3.3 V levels |
| F8 | User LEDs | D10 / D11 blink alternately (by eye) | |

The sketch ends with `BOARD PASS` or `BOARD FAIL`. Readable output also
confirms the 16 MHz clock (UART timing).

### 4.3 Manual checks

| ID | Check | Pass condition |
| --- | --- | --- |
| F9 | Each 5 V IO port J8-J17 | 5 V on pin 2; a servo or LED on pin 3 responds to `analogWrite` / `digitalWrite` on its Arduino pin |
| F10 | 3.3 V header J18 and Qwiic J20, J25, J26 | 3.3 V on every odd pin of J18; a Qwiic sensor answers an I2C scan on each port |
| F11 | Current limit | stall one wheel by hand at 100 % duty: IPROPI TP reads about 2.5 V (3.1 A), nFAULT stays high (chopping, not a fault) |
| F12 | Reset | SW1 restarts the MCU, the drivers go to sleep during reset (TP16 low) |
| F13 | USB and battery together | unplug and replug the battery with USB connected: the serial port stays open, no reset |
| F14 | Battery current monitor U15 | I2C scan shows 0x40; with one motor running, the INA226 current matches the bench supply's meter within 50 mA; bus voltage within 0.1 V of the supply (TP68 is VBAT_SH, the shunt's low side) |
| F15 | Expansion headers J22-J24 | 5 V on J22 pins 1 / 19, J23 pin 2, J24 pin 2; each signal pin toggles with `digitalWrite` on its Arduino pin (pin-map.md); Serial2 loopback J23 pins 3-4 |
| F14 | Jetson Nano | power the Jetson from J2 (barrel plug lead) with the J48 jumper fitted; it boots and `dmesg` shows no over-current or under-voltage messages; TP6 stays above 4.85 V while the motors start |
| F15 | System | rover firmware with `digitalWrite(26, HIGH)` added runs the lane-following demo |

## 5. Test point list

| TP | Net | Group | Use |
| --- | --- | --- | --- |
| TP1 | VBAT_IN | power | battery after XT60 |
| TP2 | VBAT_F | power | after fuse |
| TP3 | VBAT | power | after reverse-polarity FET |
| TP4 | VBAT_SENSE | power | battery divider to A0 |
| TP5 | U1_EN | power | Jetson buck enable / UVLO |
| TP6 | 5V_JET | power | Jetson rail |
| TP7 | U2_PG | power | logic buck power good |
| TP8 | 5V_LOGIC | power | logic rail |
| TP9 | MCU_5V | power | MCU rail after D7 / D12 |
| TP10 | 3V3 | power | 3.3 V rail |
| TP11-TP14 | GND | power | ground for probes |
| TP15 | DRV_VREF | motors | driver current-limit reference |
| TP16 | DRV_NSLEEP | motors | driver enable |
| TP17-TP24 | MA_IN1, MA_IN2, MA_OUT1, MA_OUT2, MA_IPROPI, MA_NFAULT, ENCA_A, ENCA_B | motor A | |
| TP25-TP32 | MB_... same order | motor B | |
| TP33-TP40 | MC_... same order | motor C | |
| TP41-TP48 | MD_... same order | motor D | |
| TP49 | MCU_RST | MCU | reset line |
| TP50 | AVCC | MCU | analog supply after FB1 |
| TP51 | AREF | MCU | ADC reference (AVCC by default) |
| TP52 | VBUS_F | USB | USB 5 V after the polyfuse |
| TP53 | USB_DP | USB | D+ (continuity only; do not probe during enumeration) |
| TP54 | USB_DM | USB | D- |
| TP55 | MCU_TXD0 | USB | Serial0 TX, MCU to CH340C |
| TP56 | MCU_RXD0 | USB | Serial0 RX, CH340C to MCU |
| TP57 | CH_DTR | USB | DTR before the auto-reset capacitor |
| TP58 | I2C_SDA_5V | links | MCU side of the PCA9306 |
| TP59 | I2C_SCL_5V | links | |
| TP60 | I2C_SDA_3V3 | links | IMU / Qwiic side |
| TP61 | I2C_SCL_3V3 | links | |
| TP62 | IMU_INT1 | links | accelerometer interrupt (3.3 V side) |
| TP63 | IMU_INT3 | links | gyroscope interrupt (3.3 V side) |
| TP64 | JET_TX | links | Jetson to MCU (3.3 V side) |
| TP65 | JET_RX | links | MCU to Jetson (3.3 V side) |
| TP66, TP67 | GND | links | ground for probes |

Board positions of every test point are in `test-points.csv` (generated from
the layout), for a bed-of-nails fixture or a flying-probe program.

## 6. Results sheet

| Board serial | | Date | | Tester | |
| --- | --- | --- | --- | --- | --- |

| Step | Measured | Pass / Fail | Step | Measured | Pass / Fail |
| --- | --- | --- | --- | --- | --- |
| A1-A13 | | | C1-C3 | | |
| B1 | | | D1 | | |
| B2-B4 | | | D2 | | |
| B5-B7 | | | D3 | | |
| B8-B11 | | | D4 | | |
| B12-B15 | | | E1-E3 | | |
| B16-B17 | | | E4-E5 | | |
| B18 | | | E6-E9 | | |
| B19 | | | F1-F8 sketch | | |
| B20 | | | F9-F15 | | |
| | | | Result | | |

## 7. Fault finding

| Symptom | Likely cause |
| --- | --- |
| B1 current limit reached | short on a rail: find which rail measures low, feel for the warm part |
| TP3 = 0 V, TP2 = 14.8 V | Q1 not turning on: check R1 and D2 orientation |
| TP6 = 0 V, TP5 < 1.2 V | R5 / R6 values or placement swapped |
| TP6 not 5 V, TP5 OK | U1 soldering (exposed pad), D4 orientation, L1 open |
| TP8 OK, TP9 = 0 V | D7 reversed or open |
| TP10 low | U3 orientation, output short at the IMU or shifters |
| No CH340 port on the laptop | USB-C J19 soldering, D+ / D- swapped, U10 V3 capacitor C51, a charge-only cable |
| ISP: "target doesn't answer" | J7 orientation, MCU_5V missing, RESET held low (SW1 or C52 shorted), bridge on U8 |
| Burn Bootloader works, uploads fail | auto-reset: C52, D9 fitted backwards; R48 / R49 swapped; wrong board in the IDE |
| Garbled serial text | crystal Y1 not oscillating (C48 / C49 values), CKDIV8 fuse still set (burn the bootloader again) |
| nFAULT low after wake | DRV8874 exposed pad not soldered (thermal shutdown) or VCP / CPH-CPL capacitors missing |
| Encoder count 0 | encoder 5 V (connector pin 2), cable order, pull-up resistor |
| Encoder count wrong sign | swap A / B in firmware or swap motor leads |
| IMU ID read fails | PCA9306 VREF2 resistor R52, pull-ups R53-R56, SDO straps R50 / R51 |
| UART loopback fails | TXS0102 U14 OE pin (must be 3.3 V), jumper on the wrong pins |
