# Test plan: in-circuit test (ICT) and functional test (FCT)

Board: Jetty control and power board, rev A. Status: designed, not yet
fabricated; the limits below are design values to be confirmed on the first
boards. Record results on a copy of the sheet in section 6.

The board has 59 test points: top-side 1.5 mm pads on the copper layer,
labelled TP1-TP59 on the silkscreen. They can be probed with the board plugged
onto the Mega (FCT) or on its own (ICT). Section 5 lists all of them.

## 1. Equipment

- Bench supply 0-20 V, 5 A, adjustable current limit
- Multimeter with diode and continuity modes
- Oscilloscope, 2 channels, 20 MHz bandwidth limit, ground spring on the probe
- Electronic load 0-5 A (or 1 ohm / 25 W and 2.5 ohm / 10 W power resistors)
- Arduino Mega 2560 with `test/fct_jetty_board/fct_jetty_board.ino`
- The rover's 4 encoder gearmotors (wheels off the ground), a jumper for J19 pins 2-3
- Thermometer or thermal camera

## 2. Order of tests

1. Visual inspection (section 3.1)
2. ICT stage A: unpowered (section 3.2)
3. ICT stage B: powered from the bench supply, no Mega, no loads (section 3.3)
4. ICT stage C: reverse polarity and undervoltage lockout (section 3.4)
5. ICT stage D: rails under load (section 3.5)
6. FCT: Mega plugged in, test sketch, motors connected (section 4)
7. FCT with the Jetson Nano (section 4.3)

Stop at the first failure, find the cause (section 7) before powering further.

## 3. In-circuit test

### 3.1 Visual

- Polarity: D1, D2, D4, D7, C1, C2, LEDs D3/D5/D6/D8/D9/D10, Q1, the XT60 J1.
- Pin 1 of U1-U11; DRV8874 exposed pads soldered (check the pad's solder
  fillet from the side or X-ray if available).
- No solder bridges on the 0.5 mm pitch parts U9, U10, U11 and the 0.65 mm DRV8874s.

### 3.2 Stage A: unpowered

Meter on the GND test point TP11 for every measurement.

| Step | Test point | Mode | Expect | Catches |
| --- | --- | --- | --- | --- |
| A1 | TP1 VBAT_IN | resistance | > 1 M ohm | XT60 / fuse shorted to GND |
| A2 | TP3 VBAT | resistance | > 1 k ohm, rising as C1/C2 charge | short on VBAT, TVS fitted backwards |
| A3 | TP6 5V_JET | resistance | > 1 k ohm | buck output short |
| A4 | TP8 5V_LOGIC | resistance | > 500 ohm | buck output short |
| A5 | TP9 MEGA_5V | resistance | > 500 ohm | |
| A6 | TP10 3V3 | resistance | > 500 ohm | LDO output short |
| A7 | TP2 VBAT_F (+) to TP3 VBAT (-) | diode | 0.4 - 0.7 V | Q1 missing or reversed |
| A8 | TP8 5V_LOGIC (+) to TP9 MEGA_5V (-) | diode | 0.15 - 0.40 V | D7 missing or reversed |
| A9 | TP1 to TP2 | continuity | < 1 ohm | fuse F1 fitted |
| A10 | every GND test point (TP11-14, TP58, TP59) to TP11 | continuity | < 1 ohm | GND pour broken |

### 3.3 Stage B: powered, no loads

Supply 14.8 V, current limit 100 mA, connected at J1. No Mega, no motors, no Jetson.

| Step | Test point | Expect min | Expect max | Notes |
| --- | --- | --- | --- | --- |
| B1 | supply current | 5 mA | 40 mA | above 40 mA: stop, check for a hot part |
| B2 | TP3 VBAT | 14.6 V | 14.8 V | drop across Q1 only |
| B3 | TP4 VBAT_SENSE | 2.62 V | 2.72 V | 14.8 V x 22 / 122 = 2.67 V |
| B4 | TP5 U1_EN | 1.4 V | 1.8 V | Jetson buck enabled (above 1.2 V) |
| B5 | TP6 5V_JET | 4.90 V | 5.10 V | |
| B6 | TP8 5V_LOGIC | 4.90 V | 5.10 V | |
| B7 | TP7 U2_PG | 4.5 V | 5.1 V | power good high |
| B8 | TP9 MEGA_5V | 4.55 V | 4.95 V | one Schottky drop below 5V_LOGIC at light load |
| B9 | TP10 3V3 | 3.23 V | 3.37 V | |
| B10 | TP15 DRV_VREF | 2.40 V | 2.55 V | sets the 3.1 A motor current limit |
| B11 | TP16 DRV_NSLEEP | 0 V | 0.2 V | drivers asleep without the Mega |
| B12 | TP22, TP30, TP38, TP46 Mx_NFAULT | 4.5 V | 4.95 V | no driver fault (pulled up to MEGA_5V) |
| B13 | TP19-20, TP27-28, TP35-36, TP43-44 Mx_OUTx | 0 V | 0.5 V | outputs off while asleep |
| B14 | TP50-53 I2C lines | 3V3 or MEGA_5V level | | idle high on both sides of the PCA9306 |
| B15 | LEDs | | | D3 red (VBAT), D5, D6, D8 green on |

Scope checks in stage B (20 MHz limit, probe ground spring to the nearest GND point):

| Step | Point | Expect |
| --- | --- | --- |
| B16 | 5V_JET ripple at TP6 | < 50 mV peak-peak |
| B17 | 5V_LOGIC ripple at TP8 | < 50 mV peak-peak |
| B18 | Start-up of TP6 when the supply is switched on | monotonic rise, no overshoot above 5.3 V |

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
| D3 | 200 mA on 3V3 (J17) | TP10 3.20 - 3.37 V | U3 below 85 C |
| D4 | D1 and D2 together, then step the J2 load 1 A to 4 A | TP6 dips less than 250 mV | the Jetson rail must not sag when the logic rail is loaded |

## 4. Functional test

### 4.1 Set-up

- Mega 2560 plugged in underneath, USB to the laptop.
- 4 motors on J3-J6, wheels off the ground.
- Jumper J19 pin 2 to pin 3 (UART loopback).
- Supply 14.8 V, current limit 5 A.
- Upload `test/fct_jetty_board/fct_jetty_board.ino`, serial monitor 115200 baud.

### 4.2 Automatic checks (the sketch prints PASS / FAIL)

| ID | Check | Pass condition | Extra probing |
| --- | --- | --- | --- |
| F1 | Battery sense | A0 reading within 0.4 V of the supply | TP4 |
| F2 | Drivers asleep | nFAULT high, IPROPI < 0.05 V on all four | TP21, TP29, TP37, TP45 |
| F3 | Drivers wake | nSLEEP high, nFAULT stays high | TP16 = 5 V |
| F4 | Each motor forward and reverse at about 30 % | encoder > 50 counts each way, current 0.02 - 3.2 A, no fault | scope Mx_OUT1/OUT2 TPs: 0 / 14.8 V PWM at 490 Hz or 980 Hz; IPROPI TP follows the load |
| F5 | IMU identity | accel chip ID 0x1E at 0x18, gyro chip ID 0x0F at 0x68 | TP50-TP53: clean I2C edges on both sides |
| F6 | IMU gravity | Z axis 0.8 - 1.2 g with the board flat | TP54 / TP55 interrupts if enabled |
| F7 | UART to Jetson | loopback string returns intact | TP56 / TP57: 0 - 3.3 V levels |
| F8 | User LEDs | D9 / D10 blink alternately (by eye) | |

The sketch ends with `BOARD PASS` or `BOARD FAIL`.

### 4.3 Manual checks

| ID | Check | Pass condition |
| --- | --- | --- |
| F9 | Each 5 V IO port J7-J16 | 5 V on pin 2; a servo or LED on pin 3 responds to `analogWrite` / `digitalWrite` on its Mega pin |
| F10 | 3.3 V header J17 and Qwiic J18 | 3.3 V on every odd pin of J17; a Qwiic sensor answers an I2C scan |
| F11 | Current limit | stall one wheel by hand at 100 % duty: IPROPI TP reads about 2.5 V (3.1 A), nFAULT stays high (chopping, not a fault) |
| F12 | Reset | SW1 restarts the Mega, the drivers go to sleep during reset (TP16 low) |
| F13 | Jetson Nano | power the Jetson from J2 (barrel plug lead) with the J48 jumper fitted; it boots and `dmesg` shows no over-current or under-voltage messages; TP6 stays above 4.85 V while the motors start |
| F14 | System | rover firmware with `digitalWrite(26, HIGH)` added runs the lane-following demo |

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
| TP9 | MEGA_5V | power | Mega 5 V after D7 |
| TP10 | 3V3 | power | 3.3 V rail |
| TP11-TP14 | GND | power | ground for probes |
| TP15 | DRV_VREF | motors | driver current-limit reference |
| TP16 | DRV_NSLEEP | motors | driver enable |
| TP17-TP24 | MA_IN1, MA_IN2, MA_OUT1, MA_OUT2, MA_IPROPI, MA_NFAULT, ENCA_A, ENCA_B | motor A | |
| TP25-TP32 | MB_... same order | motor B | |
| TP33-TP40 | MC_... same order | motor C | |
| TP41-TP48 | MD_... same order | motor D | |
| TP49 | MEGA_RST | MCU | reset line |
| TP50 | I2C_SDA_5V | links | Mega side of the PCA9306 |
| TP51 | I2C_SCL_5V | links | |
| TP52 | I2C_SDA_3V3 | links | IMU / Qwiic side |
| TP53 | I2C_SCL_3V3 | links | |
| TP54 | IMU_INT1 | links | accelerometer interrupt (3.3 V side) |
| TP55 | IMU_INT3 | links | gyroscope interrupt (3.3 V side) |
| TP56 | JET_TX | links | Jetson to Mega (3.3 V side) |
| TP57 | JET_RX | links | Mega to Jetson (3.3 V side) |
| TP58, TP59 | GND | links | ground for probes |

Board positions of every test point are in `test-points.csv` (generated from
the layout), for a bed-of-nails fixture or a flying-probe program.

## 6. Results sheet

| Board serial | | Date | | Tester | |
| --- | --- | --- | --- | --- | --- |

| Step | Measured | Pass / Fail | Step | Measured | Pass / Fail |
| --- | --- | --- | --- | --- | --- |
| A1 | | | B10 | | |
| A2 | | | B11 | | |
| A3 | | | B12 | | |
| A4 | | | B13 | | |
| A5 | | | B16 | | |
| A6 | | | B17 | | |
| A7 | | | C1 | | |
| A8 | | | C2 | | |
| A9 | | | C3 | | |
| A10 | | | D1 | | |
| B1 | | | D2 | | |
| B2 | | | D3 | | |
| B3 | | | D4 | | |
| B4 | | | F1-F8 sketch | | |
| B5 | | | F9-F14 | | |
| B6 | | | | | |
| B7 | | | | | |
| B8 | | | | | |
| B9 | | | Result | | |

## 7. Fault finding

| Symptom | Likely cause |
| --- | --- |
| B1 current limit reached | short on a rail: find which rail measures low, feel for the warm part |
| TP3 = 0 V, TP2 = 14.8 V | Q1 not turning on: check R1 and D2 orientation |
| TP6 = 0 V, TP5 < 1.2 V | R5 / R6 values or placement swapped |
| TP6 not 5 V, TP5 OK | U1 soldering (exposed pad), D4 orientation, L1 open |
| TP8 OK, TP9 = 0 V | D7 reversed or open |
| TP10 low | U3 orientation, output short at the IMU or shifters |
| nFAULT low after wake | DRV8874 exposed pad not soldered (thermal shutdown) or VCP / CPH-CPL capacitors missing |
| Encoder count 0 | encoder 5 V (connector pin 5), cable order, pull-up resistor |
| Encoder count wrong sign | swap A / B in firmware or swap motor leads |
| IMU ID read fails | PCA9306 VREF2 resistor R46, pull-ups R47-R50, SDO straps R44 / R45 |
| UART loopback fails | TXS0102 U11 OE pin (must be 3.3 V), jumper on the wrong pins |
