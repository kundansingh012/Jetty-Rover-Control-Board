# Design notes and calculations

Rev B. Status: designed, not yet fabricated. Every value below comes from
`scripts/design.py`, which is also what generates the schematic and the board.
Where a number depends on a datasheet, the datasheet is named; check the marked
items against the part actually ordered.

## 1. Requirements

| Need | Decision |
| --- | --- |
| The Arduino Mega's processor as the motor controller | Rev B puts the ATmega2560 on the board with the Mega's pin mapping and bootloader, so the existing firmware and the Arduino IDE work unchanged (rev A was a shield for a plug-in Mega) |
| Programming and debugging | USB-C with a CH340C USB-serial chip and auto-reset; 6-pin ISP header to burn the bootloader once |
| 4 geared DC motors with encoders | 4 x TI DRV8874 H-bridges (37 V, 6 A peak, integrated current sense), one 6-pin JST-XH per motor: M-, encoder 5 V, A, B, encoder GND, M+ |
| On-board IMU | Bosch BMI088 (accelerometer + gyroscope, built for vibrating platforms) at the board's centre area |
| 5 V outputs, about 10 | 10 x 3-pin ports (GND, 5 V, signal), 5 of them PWM capable |
| 3.3 V outputs | 2x4 header (4 x 3.3 V, 4 x GND) and a Qwiic connector (3.3 V I2C) |
| Power the Jetson Nano | Dedicated 5 V / 5 A buck to a screw terminal; the Jetson's barrel jack needs 5 V / 4 A in 10 W mode |
| Battery | 4S LiPo, 12.8 V empty to 16.8 V full, XT60 |
| Testable when it arrives | 67 labelled test points plus the ISP header, ICT, MCU bring-up and FCT procedures in `test-plan.md` |

## 2. Power tree

```
4S LiPo 12.8-16.8 V
  XT60 J1 -> F1 15 A mini blade fuse -> R57 2 mOhm shunt (U15 INA226) -> Q1 IPD90P04P4L-04 P-FET (reverse polarity) -> VBAT
     VBAT: D1 SMBJ20A TVS, C1 C2 330 uF bulk, D3 status LED, R3/R4 battery sense to A0
     VBAT -> U1 TPS54560B buck  -> 5V_JET   5 V / 5 A  -> J2 screw terminal -> Jetson Nano
     VBAT -> U2 LMR33630A buck  -> 5V_LOGIC 5 V / 3 A  -> encoders, 10 IO ports, PMODE pins
                                     5V_LOGIC -> D7 SS34 -> MCU_5V -> ATmega2560, CH340C, pull-ups, level shifters
                                     USB-C VBUS -> F2 500 mA polyfuse -> D12 SS14 -> MCU_5V
                                     5V_LOGIC -> U3 AMS1117-3.3 -> 3V3 -> IMU, level shifters, Qwiic, 3.3 V header
     VBAT -> U4..U7 DRV8874 VM (motors)
```

Why two separate 5 V bucks: the Jetson Nano resets if its input sags below about
4.75 V. Motor start-up currents and servo loads on the logic rail must not reach
it, so the Jetson gets its own converter with its own output capacitors.

Why two Schottky diodes into MCU_5V: the microcontroller side can be powered
from the battery (through D7 from the logic buck) or from the laptop's USB port
(through D12), or both. Whichever is higher feeds MCU_5V and the other diode
blocks, so USB never back-feeds the logic buck, the encoders or the IO ports,
and the battery never pushes current into the laptop. With USB alone the MCU and
CH340C run (enough to flash and talk to the board); the motors, encoders, IMU
and IO ports need the battery. MCU_5V sits at about 4.6-4.7 V, inside the
ATmega2560's 4.5-5.5 V range at 16 MHz.

### Power budget (worst case)

| Load | Rail | Current | Power |
| --- | --- | --- | --- |
| Jetson Nano, 10 W mode, peaks | 5V_JET | 4.0 A | 20 W |
| ATmega2560, CH340C, LEDs, pull-ups | MCU_5V | 0.06 A | 0.3 W |
| 4 encoders | 5V_LOGIC | 0.08 A | 0.4 W |
| 10 IO ports (budget) | 5V_LOGIC | 1.50 A | 7.5 W |
| 3.3 V rail (IMU, shifters, Qwiic, header) | 3V3 via LDO | 0.20 A | 1.0 W from 5 V |
| 4 motors at the current limit | VBAT | 4 x 3.1 A | about 180 W at 14.8 V |

Battery current: Jetson 20 W / 0.88 efficiency / 14.8 V = 1.5 A; logic about
9.5 W / 0.9 / 14.8 V = 0.7 A; motors up to 12.4 A at stall. The 15 A fuse covers
all four motors at their current limit plus the electronics, and blows on a
hard short.

## 3. Battery input and protection

- **Reverse polarity.** Q1 is a P-channel MOSFET in the positive line, drain to
  the battery, source to the load. With correct polarity the body diode conducts
  first, the gate is pulled to GND through R1 10 k, and the FET turns fully on.
  D2 (12 V zener) clamps the gate-source voltage at about 12 V, below the FET's
  16 V rating, at 16.8 V. With the pack reversed the gate sits at the source voltage, the FET
  stays off and nothing downstream sees negative voltage.
  Part: Infineon IPD90P04P4L-04, Rds(on) 4.3 mOhm max at VGS -10 V (datasheet).
  The design review replaced the AOD4185 (15 mOhm max, 23 mOhm at 125 C): its drain
  tab has only about 78 mm2 of copper (the datasheet's 50 C/W assumes 645 mm2), so
  at 10 A it would dissipate about 1.7 W and run far too hot. With the new part:
  8 A -> about 0.4 W, 14.6 A (all four motors at the current limit plus the
  electronics) -> about 1.4 W hot. Sustained four-motor stall should still be cut
  by firmware within a few seconds (IPROPI on A1-A4).
- **TVS.** D1 SMBJ20A (20 V stand-off, above the 16.8 V full pack) sits after
  Q1, so a reversed pack does not forward-bias it and blow the fuse. It clamps
  inductive spikes from the motors and hot-plug ringing on the battery leads.
- **Bulk capacitance.** C1, C2 330 uF / 35 V low-ESR electrolytics hold VBAT up
  during motor PWM edges and absorb regenerative braking energy, together with
  the 10 uF ceramic at each driver.
- **Battery sense.** R3 100 k / R4 22 k: 16.8 V x 22 / 122 = 3.03 V at A0, 4.9 mV
  per ADC step = 27 mV of battery voltage per step. C3 100 nF filters motor noise.
  Firmware: `vbat = adc * 5.0 / 1023 * 122 / 22`.
- **Battery current.** U15 INA226 measures the drop across R57, a 2 mOhm 2 W 2512 shunt between
  the fuse and Q1, so it sees every amp the board draws (motors, both bucks). 30 mV at the 15 A
  fuse rating, inside the INA226's 81.92 mV range; 0.45 W in the shunt at 15 A. Kelvin sense lines
  run from inside the shunt pads to IN+/IN-, VBUS reads the battery voltage. 3.3 V I2C at 0x40.
  Current LSB 1.25 mA (2.5 uV / 2 mOhm), so a calibrated reading is good to a few mA.

## 4. Jetson rail: TPS54560B, 5 V / 5 A

Values follow the 5 V / 5 A example in the TI TPS54560B datasheet (SLVSCN6),
recalculated for a 12.8-16.8 V input.

- Switching frequency 400 kHz: R7 = 101756 / 400^1.008 = 242 k, use 243 k.
- Output voltage: Vout = 0.8 V x (1 + R8 / R9) = 0.8 x (1 + 53.6 k / 10.2 k) = 5.00 V.
- UVLO, so a flat pack does not brown out the Jetson repeatedly:
  R5 = (Vstart - Vstop) / Ihys = (11.5 - 10.5) V / 3.4 uA = 294 k;
  R6 = R5 x 1.2 V / (Vstop - 1.2 V + R5 x (I1 + Ihys)) = 33.2 k (I1 1.2 uA, Ihys 3.4 uA, EN threshold 1.2 V).
  The Jetson rail starts at 11.5 V and stops at 10.5 V (2.6 V per cell).
- Inductor: ripple at 16.8 V in, D = 5 / 16.8 = 0.30:
  dI = (16.8 - 5) x 0.30 / (6.8 uH x 400 kHz) = 1.29 A (26 % of 5 A); peak 5.65 A.
  L1 Bourns SRP1265A-6R8M, 13.5 x 12.5 mm shielded: Isat 18 A, 9.5 mOhm typ (datasheet). It replaced
  the SRR1260-6R8Y (Isat 7.8 A), which JLCPCB does not stock. Its pads are 1.6 mm wider, so L1 is turned
  90 degrees: SW_JET pad on top, 5V_JET pad on the existing output track below (scripts/l1_swap.py).
- Layer changes on high-current nets (scripts/via_stitch.py): a 0.4 mm via carries about 2 A, so the
  switch nodes (up to 5.7 A peak) use 4 vias in parallel, the motor outputs 2 where they fit.
- Battery path (scripts/batt_path.py): J1 sits right of the fuse holder but the holder's input pins are on
  its left, so the battery current passes the fuse output pins. A strip along the top edge on F.Cu and B.Cu
  (5 mm at its narrowest) carries it; the fuse output pour to the shunt is 2.8 mm at its narrowest.
  IPC-2221, 2 oz outer: about 40 C rise at 15 A (the fuse rating) in the 2.8 mm neck, which is only a few
  mm long; about 15 C at a realistic 8 A.
- Catch diode D4 B560C (60 V, 5 A, SMC): at a 2 A typical Jetson load the loss
  is about (1 - D) x I x Vf = 0.7 x 2 x 0.5 = 0.7 W.
- Output: 3 x 47 uF 10 V X5R 1210 (the TI example's 87 uF after DC-bias derating).
- Compensation: R10 16.9 k, C11 4.7 nF, C12 47 pF, as in the TI example (same output
  capacitance and frequency).
- Input: 2 x 4.7 uF 50 V 1210 + 100 nF placed at VIN/GND, shortest possible loop
  with the catch diode.

## 5. Logic rail: LMR33630A, 5 V / 3 A

Values from table 9-2 of the TI LMR33630 datasheet (400 kHz, 5 V):
L2 8.2 uH (table: 8 uH), 4 x 22 uF output, RFBT 100 k, RFBB 24.9 k
(Vout = 1.0 V x (1 + 100 / 24.9) = 5.02 V), CIN 10 uF + 220 nF, CBOOT 100 nF,
CVCC 1 uF. EN through R12 100 k / R13 12 k: the rail starts at about
1.2 V x 112 / 12 = 11.2 V. PG (power good) goes to TP7 so the tester can see it.

## 6. 3.3 V rail: AMS1117-3.3

Loads are small (IMU about 1 mA, shifters, Qwiic sensors, 3.3 V header).
Dissipation at a 200 mA budget: (5.0 - 3.3) x 0.2 = 0.34 W, fine for SOT-223
on a copper pad. 10 uF in, 22 uF + 100 nF out.

## 7. Motor drivers: DRV8874 x 4

Per TI DRV8874 datasheet (SLVSF66A):

- **Control mode.** PMODE tied high (5 V logic) = PWM mode: IN1/IN2 like the
  L298-style two-pin control the existing firmware already uses
  (forward = IN1 PWM, IN2 low).
- **Current limit.** ITRIP = VREF / (RIPROPI x AIPROPI).
  VREF = 3.3 V x 30 k / (10 k + 30 k) = 2.475 V (shared by all four drivers),
  RIPROPI = 1.8 k, AIPROPI = 450 uA/A, so ITRIP = 2.475 / (1800 x 450e-6) = 3.06 A.
  This protects the gearmotors and the 3 A JST-XH contacts.
- **Current sense to the MCU.** IPROPI voltage = 0.81 V per amp, read on A1..A4:
  `amps = adc * 5.0 / 1023 / 0.81`. At ITRIP the pin sits at 2.48 V.
- **IMODE** 0 ohm to GND = quad level 1: fixed off-time chopping (the bridge
  turns back on by itself 25 us after each trip), automatic retry after
  over-current; nFAULT reports over-current only. Changed in the design review
  from 20 k (cycle-by-cycle): the datasheet notes cycle-by-cycle does not support
  100 % duty, so at analogWrite(255) a start-up current spike would leave the
  motor braked until the next command. The footprint keeps a resistor, so 20 k
  (or 62 k, latched off) can still be fitted. Stall is read from IPROPI instead.
- **nSLEEP** shared on D26 with a 100 k pull-down: the drivers stay asleep and
  the motors stay off while the MCU boots, resets or is being programmed.
- **nFAULT** open-drain, 10 k pull-up to MCU_5V, one pin per driver (D22-D25).
- **Capacitors.** VM 100 nF + 10 uF 50 V at each driver; VCP 100 nF 16 V (VCP to
  VM); CPH-CPL 22 nF 50 V, per the datasheet's table of external components.
- **Thermal.** Exposed pad soldered to GND with 6 vias into the bottom GND
  plane (2 oz copper).

## 8. Encoders

6-pin JST-XH per motor: 1 M- (OUT2), 2 encoder 5 V, 3 A, 4 B, 5 encoder GND, 6 M+ (OUT1).
This is the order the maker's cable delivers (it reverses the motor header's own numbering);
rev B as first drawn had pins 2 and 5 the other way round, which would have reversed the
encoder supply. Found in the 2026-12-26 review from the maker's wiring picture. A and B have 10 k
pull-ups to MCU_5V, so open-collector and push-pull Hall encoders both
work. Channel A goes to an external-interrupt pin (D2, D3, D18, D19, the same
pins the current firmware uses), channel B to a pin-change pin (A8..A11), which
adds direction sensing.

Note D18/D19 are also Serial1. The Jetson link therefore uses Serial3 (D14/D15).

## 9. IMU and level shifting

- BMI088 in I2C mode: PS and CSB1 to VDDIO, CSB2 left open, SDO1/SDO2 pulled down
  through 10 k (accelerometer 0x18, gyroscope 0x68), from the BMI088 datasheet
  pin table (BST-BMI088-DS000-19, section 7).
  100 nF on VDD and VDDIO. INT1 (accel) and INT3 (gyro) are wired, INT2 and INT4
  are left unconnected as the datasheet requires.
- Placed away from the switching regulators and the motor drivers, next to the
  microcontroller near the middle of the board.
- Axes, printed on the silkscreen under U11 (datasheet section 8.3, Figure 12, with
  pin 1 at top left as in Figure 6): +X towards the motor connector edge, +Y towards
  the USB edge, +Z up out of the board. Accelerometer and gyroscope share them.
- I2C 3.3 V <-> 5 V: PCA9306 with VREF2/EN tied together and 200 k to 5 V, as in
  the PCA9306 datasheet's standard set-up. 4.7 k pull-ups on both sides.
- IMU interrupts and the Jetson UART use TXS0102 auto-direction shifters
  (VCCA 3.3 V, VCCB MCU 5 V, OE tied high).

## 10. Microcontroller: ATmega2560 (new in rev B)

Per the Microchip ATmega640/1280/2560 datasheet (DS40002211A) and the Arduino
Mega 2560 R3 reference design:

- **Package.** ATmega2560-16AU, TQFP-100, 0.5 mm pitch. Runs at 16 MHz from
  4.5 to 5.5 V.
- **Decoupling.** 100 nF at each of the four VCC/GND pin pairs (pins 10/11,
  31/32, 61/62, 80/81), each placed directly outside its pin pair, plus 10 uF
  bulk on MCU_5V.
- **Analog supply.** AVCC (pin 100) from MCU_5V through a 600 ohm ferrite bead
  FB1 with 100 nF, as the datasheet recommends for ADC accuracy (it reads the
  motor currents and the battery). AREF (pin 98) has 100 nF to GND; the
  firmware uses the default AVCC reference.
- **Clock.** 16 MHz crystal in a 3225 package with CL = 12 pF. Load capacitors:
  C = 2 x (CL - Cstray) = 2 x (12 - 3) = 18 pF each (C48, C49). The crystal sits
  next to XTAL1/XTAL2 (pins 34/33) with its ground pads on the GND pour.
- **Reset.** 10 k pull-up R42, 1N4148W D9 from RESET to 5 V (clamps the
  auto-reset spike above VCC so it cannot enter high-voltage programming), push
  button SW1 to GND, test point TP49.
- **ISP.** Standard 6-pin AVR ISP header J7 (MISO, VCC, SCK, MOSI, RESET, GND)
  on PB3, PB1, PB2. Used once to burn the Arduino Mega bootloader
  (stk500v2, fuses low 0xFF, high 0xD8, extended 0xFD), and as a recovery path.
- **Pin mapping.** Every signal keeps the Arduino Mega pin it had on rev A
  (`design.py` holds the Arduino-to-port table, for example D2 = PE4, A8 = PK0),
  so `pin-map.md` and the rover firmware are unchanged.

## 11. USB: CH340C and auto-reset (new in rev B)

- **Connector.** USB-C receptacle (USB 2.0 device). CC1 and CC2 each have a
  5.1 k pull-down (R45, R46), which a USB-C host needs before it turns on VBUS.
- **Protection.** USBLC6-2SC6 (U9) on D+, D- and VBUS right at the connector;
  F2 500 mA polyfuse in VBUS.
- **USB-serial.** CH340C (U10) has its own internal clock, so it needs no
  crystal. At 5 V its V3 pin only needs 100 nF to GND (C51). TXD and RXD go to
  Serial0 (D0/D1) through 1 k resistors R48/R49, as on the Arduino reference
  design, so an external device on D0/D1 can still override the USB chip.
- **Auto-reset.** DTR goes to RESET through 100 nF (C52). The IDE drops DTR at
  the start of every upload, which pulses RESET low and starts the bootloader,
  so uploads work without pressing the button.
- **D0/D1 are now taken** by USB. The Jetson link stays on Serial3 (D14/D15),
  as on rev A.

## 12. Pin use

See `pin-map.md` for the full table. The motor PWM and encoder pins match
`arduino/rover_arduino/rover_arduino.ino`, so the current firmware runs on this
board after adding nSLEEP (D26 high) at start-up.

## 13. Layout decisions

- 130 x 95 mm (rev A: 150 x 100 mm), 4 layers, 2 oz outer copper, 1.6 mm FR-4, JLCPCB standard rules
  (0.15 mm clearance, 0.25 mm minimum drill).
- Why 4 layers: on 2 layers the bottom had to be a near-solid GND plane, so the three logic rails
  and about a hundred signals all competed for the top layer and the autorouter left connections
  open. In1.Cu is now an unbroken GND plane under everything (return path for the motor PWM and
  the buck switching currents, and the thermal path for the DRV8874 exposed pads), and In2.Cu is
  split into rail regions under the parts each feeds: 5V_LOGIC under the drivers and connectors,
  MCU_5V under the MCU / USB corner, 3V3 under the sensors and level shifters, VBAT under the bucks,
  and a 5V_LOGIC island under the expansion headers in the bottom-right corner.
- Every unused MCU pin is on a header (J22 2x10, J23 Serial2, J24 analog) in the bottom-right
  corner, with two more Qwiic connectors (J25 on the right edge, J26 on the bottom edge). J22's pin
  order follows the pins around the chip so the tracks run side by side.
- The DRV8874s are turned 180 degrees so OUT1/OUT2 face the motor connector and IN/nFAULT/IPROPI
  face the MCU; motor connector pin 1 is OUT2 (M-) and pin 6 is OUT1 (M+), so no output crosses.
- Power enters top right: XT60, fuse, FET and bulk capacitors in one corner, so
  battery current never crosses the logic area.
- A 2.5 mm VBAT trunk runs along the motor-driver row, and a VBAT copper pour on
  the top layer fills the band between the drivers and the trunk, so each driver's
  supply is wide copper rather than one narrow track. The motor connectors sit on
  the top edge directly above their drivers.
- Each DRV8874 has its VM 100 nF and charge-pump capacitors directly beside pins
  11-14 and its 10 uF VM bulk capacitor just below it, inside the VBAT pour.
- Both outer layers carry a GND pour stitched to the In1.Cu plane on a 4 mm grid; every SMD GND
  pad has its own via to the plane.
- Switching loops (input capacitor, switch, diode) are kept short and away from
  the IMU and the analog current-sense lines.
- Test points are top-side 1.5 mm pads, grouped by function and labelled TPxx:
  motor ones under each driver, the rest in two rows above the MCU (the IO, ISP and 3V3 headers sit on the bottom edge).
  All parts are on the top side, so the whole board can be probed from above.
- The ATmega2560 sits in the area the Mega used to occupy, with its decoupling
  capacitors at the pins, the crystal next to XTAL1/XTAL2 and the IMU beside it,
  away from the buck converters and the motor drivers.
- USB-C on the left edge, with the ESD protection and CH340C between the
  connector and the microcontroller.
