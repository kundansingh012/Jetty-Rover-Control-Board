# Rev B design review notes

My review of the rev B board before ordering. Each item says what I saw, why it matters and what to do. All changes are made together at the end of the review, then ERC and DRC are run again.

## Change progress

- 2026-12-26, step 1 (schematic): items 2, 3, 4 and 7 done in `scripts/design.py`; ERC 0 violations; 251 parts, 149 nets. New parts: R57 shunt, U15 INA226, C60, TP68 (VBAT_SH), J22 expansion 2x10, J23 Serial2, J24 analog, J25/J26 Qwiic. Every earlier reference keeps its number.
- 2026-12-26, step 2 (placement and routing): new parts placed (R57/U15 by the fuse, J22 to J24 and J26 along the bottom edge, J25 bottom right); R3, R4, C3 moved for the shunt. Re-routed from scratch with Freerouting (5 links left), the maze router and hand repairs in `scripts/review_fixes.py` (motor driver A pins, Jetson buck, SER2_TX along the bottom edge, U13 GND). J18's 3V3 pins now join an arm of the In2 3V3 plane. Result: DRC 0 errors, 0 warnings, 0 unconnected, schematic parity clean; ERC 0. JET_RX is 86 mm (was 81 mm), fine for a UART. Outputs regenerated: BOM 89 lines, CPL, 68 test points, Gerbers, STEP, renders.
- Item 10 checked on the routed board: keep 2 oz (see item 10).
- 2026-12-26, step 3 (silkscreen): items 5 and 6 done by `scripts/silk.py`. Twelve block outlines with names (MOTOR DRIVERS, POWER IN, TEST POINTS, JETSON 5V BUCK, LOGIC 5V BUCK, USB-SERIAL, MCU ATmega2560, IMU, LEVEL SHIFT, 3V3, 5V IO, EXPANSION); outlines break at pads. IMU axis marks under U11 from the BMI088 data sheet (Figure 6 and Figure 12): +X towards the motor connectors, +Y towards the USB side, +Z up out of the board. DRC still 0.
- Next: full PCB review, one category at a time; then step 4, BOM items 8 and 9.

Status: review done (schematic, pin map, BOM match, board price). Still open before ordering: the 1:1 paper fit check when the parts arrive, and the full PCBA quote once the BOM is final.

## Open items

1. **Motor current limit has no margin** (motors sheet, R20/R25/R30/R35)
   - Seen: the DRV8874 current limit is about 3.06 A, set by the 1.8k IPROPI resistor; the JST-XH motor connector is rated 3 A.
   - Why it matters: a safety factor of about 1.0, and the limit varies a little from chip to chip. It only matters if the motor's stall current is above 3 A.
   - Action: find the Jetty gearmotor's stall current (datasheet or product listing, or measure it: wheel held still for one second, multimeter in series). If it is above 3 A, change R20, R25, R30 and R35 from 1.8k to 2.2k (limit about 2.5 A).

2. **Unused MCU pins are not brought out** (MCU sheet, design change)
   - Seen: 21 ATmega2560 pins are free and not connected to anything: D16/D17 (Serial2 UART), D29 to D41, D48, D49, D53, and analog A7, A14, A15 (list in `pin-map.md`). D50 to D52 (SPI) are only reachable on the ISP header J7.
   - Why it matters: with a plug-in Mega I could add sensors later on any spare pin; on this board those pins are sealed inside the chip, so a new sensor would need a new board.
   - Action: add expansion headers, each with 5 V and GND beside the signals. Proposed: one 2.54 mm double-row digital header (D29 to D41, D48, D49, D53), a 4-pin Serial2 header (TX2, RX2, 5V, GND) and an analog header (A7, A14, A15, 5V, GND); possibly also a 6-pin SPI header. Decide the exact form and position when making the changes.
   - Cost: about 21 more nets to route around the MCU, which is the most crowded area; the board may grow a few millimetres and routing, ERC and DRC are redone.

3. **Add a battery current monitor** (power sheet, design change)
   - Seen: the board measures battery voltage (VBAT_SENSE) but not current.
   - Why it matters: voltage plus current gives power, energy used and remaining runtime, and shows each motor's share of the load.
   - Action: an INA226-type monitor on the I2C bus with a small shunt resistor (about 2 milliohm, 2512 size) in the battery path after the fuse. Check the shunt's power at the 15 A fuse rating, the I2C address against the BMI088's, and the copper width through the shunt.
   - Cost: a change to the power path, the most sensitive area; the input section is re-placed and re-routed.

4. **Add two more Qwiic connectors** (sensors sheet, design change)
   - Seen: one Qwiic connector (J20, 3.3 V I2C) is the only plug-in point for I2C sensors.
   - Why it matters: future sensors go on the chassis, not the board: ToF distance sensors (for example VL53L1X) at the front and back, and a magnetometer on a mast away from the motors to correct yaw drift.
   - Action: two more 4-pin Qwiic connectors in parallel with J20. Two identical ToF sensors share one I2C address, so either give each one an XSHUT line from the expansion header (item 2) or use an I2C multiplexer.
   - Cost: small; two connectors and four short nets on the 3.3 V side.

5. **Mark the IMU axes on the silkscreen** (layout, printing only)
   - Seen: nothing on the board shows which way the BMI088's X and Y axes point.
   - Why it matters: mounting the board and writing the firmware both need the IMU axes relative to the robot's front.
   - Action: small X and Y arrows (and a dot for Z, out of the board) on F.Silkscreen beside U11, matching the axes in the BMI088 datasheet.
   - Cost: none electrically.

6. **Boxed function labels on the silkscreen** (layout, printing only)
   - Seen: parts have reference numbers (U4, R20) and a few labels (MA to MD, USB, ISP, BAT 4S, JETSON 5V 5A), but the board's blocks are not named.
   - Why it matters: anyone holding the board (me at bring-up, an interviewer) can see what each area does without the schematic.
   - Action: outline each block with a silkscreen box and a plain label: POWER IN, JETSON 5V BUCK, LOGIC 5V BUCK, 3V3, MOTOR DRIVERS, MCU ATmega2560, USB-SERIAL, IMU, TEST POINTS, 5V IO. Silkscreen is clipped where it crosses pads, so boxes may be broken lines in the dense areas; text at least 1 mm high, lines at least 0.15 mm (JLCPCB minimum).
   - Cost: none electrically.

7. **Encoder power pins are swapped on J3 to J6** (motors sheet, design change, must fix)
   - Seen: the board has pin 2 = GND and pin 5 = 5 V; the motor cable has pin 2 = encoder + and pin 5 = encoder GND (plug orientation checked against the key and pin 1).
   - Why it matters: plugging a motor in would power each encoder backwards (5 V on its GND, GND on its supply) and can destroy it at the first power-up. Every other pin matches: motor - on 1, encoder A on 3, encoder B on 4, motor + on 6.
   - Evidence: the maker's wiring picture (`images/motor-encoder-pinout.png`) numbers the motor's own header 1 motor +, 2 encoder GND, 3 phase B, 4 phase A, 5 encoder supply, 6 motor -. My plug check found motor + at the board's pin 6, so the cable reverses the order end to end, which is common for JST cables. Both agree if the cable is reversed.
   - Confirm before changing: multimeter in continuity (beep) mode, no power. One probe on the motor header's pin 2 (encoder GND, per the maker's picture), the other on the far plug: if it beeps at the position that lands on the board's pin 5, the swap is confirmed; if it lands on pin 2, no change is needed.
   - Action: swap the GND and 5V nets on pins 2 and 5 of J3, J4, J5 and J6, and update `pin-map.md`. Fix the board, not the cables, so stock motors plug straight in. At bring-up, before plugging in a motor, measure each connector with the red probe on pin 2 and the black probe on pin 5: it must read +5 V.
   - Cost: small; two nets per connector re-routed, done together with the other routing changes.

8. **BOM has no LCSC part numbers** (BOM, ordering)
   - Seen: `export/jetty-control-board-bom-jlc.csv` has 84 lines (89 after the review changes) and the LCSC Part # column is empty on every line. Passives give only a value (for example "47uF 10V", "10k"), not the exact part.
   - Why it matters: JLCPCB's assembly matches parts by LCSC number. Left blank, its tool guesses, and a guess can pick the wrong voltage rating, dielectric or package. Each Extended part type also adds a setup fee, so choosing Basic parts where possible lowers the price.
   - Action: fill an LCSC number for every SMT line, checking stock, package and ratings. Prefer Basic parts for resistors and capacitors (ceramic capacitors X5R or X7R, voltage rating at least the rail voltage with margin). Check the long-lead parts first: ATMEGA2560-16AU, DRV8874PWPR, BMI088.
   - Cost: no board change; a few hours of lookups.

9. **JLCPCB's BOM match needs fixing before ordering** (BOM, from `export/jetty-control-board-bom-jlc.csv-JLCPCB BOM Tool.xls`, 2026-12-25)
   - Seen: estimate $266.63 in parts for 2 assembled boards (it includes leftovers kept in my JLCPCB parts stock, for example 20 drivers and 5 ATmega2560). 60 of 84 lines matched: 24 Basic, 36 Extended. In stock and fine: ATMEGA2560-16AU (C22460, $12.52), BMI088 (C194919, $5.80), TPS54560BDDAR, LMR33630ADDAR.
   - Problems, each to fix with an in-stock LCSC number:
     - **U4 to U7 DRV8874:** matched to the automotive DRV8874QPWPRQ1, pre-order with zero stock, 20 pieces for $88. The biggest cost and delay risk. Look for DRV8874PWPR in stock first; otherwise buy them elsewhere and send them to JLCPCB (consigned parts), or choose an alternative together.
     - **Y1 crystal:** matched a 16 MHz crystal with 9 pF load capacitance; C48/C49 (18 pF) assume 12 pF. Pick a 12 pF crystal, or change C48/C49 to 12 pF (2 x (9 - 3)).
     - **SW1 reset:** matched a different switch (TL1220) at $4.23 each, pre-order. Pick a cheap in-stock switch that fits the TL3342 footprint, or change the footprint to a common Basic tactile switch.
     - **J19 USB-C:** matched a different connector ("lack of specifications"), pre-order. Pick an in-stock part whose pad pattern matches the USB4105 footprint, and check it against its drawing.
     - **U10 CH340C:** matched a pre-order listing with a minimum of 18. Pick an in-stock CH340C listing.
     - **Not matched, but SMT (must be filled):** L1 and L2 (check saturation current: L1 at least 7 A, L2 at least 4 A), FB1 ferrite bead, J20 Qwiic connector (SMT, 1 mm pitch).
     - **Second-source parts:** TXS0102 (HXY), USBLC6-2SC6 and AOD4185 (TECH PUBLIC), PCA9306DC1Z (NXP instead of TI). Usually fine, but check each datasheet's pinout and ratings against the original.
     - **Fees:** 36 Extended part types at about $3 each, about $108. Move plain resistors, capacitors and LEDs to Basic parts where the value allows.
     - **Over-specified:** C13, C25, C29, C33, C37 matched 100 V 10 uF at $0.41 each; a 50 V part is enough.
   - Not matched and expected: the through-hole connectors, fuse holder and headers, which I hand-solder (buy them separately).

10. **Choose the outer copper weight** (fabrication, price)
   - Seen: JLCPCB quote for 5 bare boards, 4 layers, 1.6 mm, ENIG: $50.70 with 1 oz outer copper, $87.00 with 2 oz. The design notes assume 2 oz for the battery and motor paths.
   - Why it matters: thinner copper heats more at the same current. Peak currents: up to 4 x 3 A into the motors at stall, fuse 15 A; normal driving is far lower.
   - Action: during the re-route, check the width of every VBAT and motor-output path for 1 oz (IPC-2152 temperature rise). If wide pours carry the current within a safe rise, order 1 oz and save $36.30; otherwise keep 2 oz.
   - Result (2026-12-26, IPC-2221 outer-layer estimate on the routed board): the battery current runs in wide pours (J1, F1, R57, Q1), fine on either weight. The narrow paths decide it: the 0.45 mm motor outputs and VBAT branches rise about 60 °C above room temperature at a 3 A stall on 1 oz, about 20 °C on 2 oz; the 2.5 mm VBAT trunk with all four motors stalled (12 A) about 85 °C on 1 oz, about 28 °C on 2 oz; the 1 mm Jetson 5 V feed at 5 A about 53 °C on 1 oz, 17 °C on 2 oz. Normal driving is mild on both (motor outputs at 1 A: 5 °C on 1 oz). 1 oz would need the motor tracks doubled to 0.9 mm, which means re-routing the board, which the drivers' 0.65 mm pin pitch makes hard. **Decision: order 2 oz ($87.00).**

## Cost so far (2 assembled boards out of 5)

- Bare boards: $50.70 (1 oz) or $87.00 (2 oz).
- Parts as matched: $266.63, including leftovers. Expected savings once item 9 is fixed: about $50 on the drivers (8 needed instead of a pre-order of 20) and $40 to $50 in Extended fees.
- Extended part setup fees: about $108 as matched.
- Still unknown: PCBA setup and joint fees, shipping, GST. JLCPCB only shows the assembly price after the BOM and CPL are uploaded in the order flow, so get it once the changes are done and the BOM is final.

## Firmware changes for the new board (from the pin map check)

- Every motor and encoder pin in `rover_arduino.ino` matches the board: FL D8/D7 + encoder D3, FR D12/D11 + D18, BL D6/D5 + D2, BR D46/D44 + D19. `Serial` on USB matches the Jetson decision.
- **Must add:** wake the motor drivers in `setup()`: `pinMode(26, OUTPUT); digitalWrite(26, HIGH);`. DRV_NSLEEP (D26) has a pull-down, so without these lines the motors never move.
- **Check at bring-up:** each wheel's direction. The firmware swaps forward and reverse for BL only (`setMotor(BL, PWMA1, PWMA)`), which matched the old shield's wiring. On the new board, spin each wheel slowly forward, then swap the two pins in that wheel's `setMotor` call if it turns the wrong way. Never fix direction by re-soldering.
- **Motor cable vs board connector:** see item 7. Checked with the plug's key against J3's square pad (pin 1): motor + lands on pin 6, so the cable order from pin 1 is 1 motor -, 2 encoder +, 3 encoder A, 4 encoder B, 5 encoder GND, 6 motor +. Motor and encoder signals match the board; the encoder supply pins (2 and 5) are swapped, which item 7 fixes on the board.
- **Motor plug:** JST XH 6-pin (2.5 mm pitch), mates with the board's B6B-XH-A headers J3 to J6.
- **Optional, new features:** read the fault lines (D22 to D25), motor current (A1 to A4), battery voltage (A0), and the IMU over I2C.

## Decisions

- **Bootloader:** burned once through the ISP header J7, using my existing Arduino Mega running the ArduinoISP example sketch as the programmer.
- **Spare UART:** with the Jetson on USB, the Jetson UART header J21 (Serial3, 3.3 V) is free for another device such as a GPS or lidar.
- **Not added:** low-battery buzzer (the firmware can stop the motors on low VBAT_SENSE instead); line sensors (the camera follows the lane).
- **Jetson link:** USB-C cable into the board's USB-C port, as today. The firmware keeps using `Serial`; no change needed.

- **Mounting:** nylon standoffs, to damp motor vibration reaching the IMU.

## Usage tips (no board change)

- Most Qwiic breakout boards carry their own I2C pull-up resistors. With several plugged in, cut the pull-up jumper on all but one, or the bus becomes too stiff.
- Any sensor added to the I2C bus needs a free address: 0x18 and 0x68 are taken by the BMI088 (0x68 is also used by the MPU6050 and the DS3231 clock module), 0x40 by the planned current monitor.

## Next revision (not in this change set)

- **IMU at the robot's centre of rotation.** Today U11 sits at (63, 66) mm on the 130 x 95 board, 2 mm from the centre across and 18.5 mm along. What matters is its position on the robot, not on the board: place it so it lands over the robot's centre of rotation once the board is mounted, using the chassis CAD. Low priority: the gyroscope (yaw rate) reads the same anywhere on a rigid body, and the accelerometer's extra reading from the offset is small (18.5 mm at 90 degrees per second is about 0.005 g) and can be corrected in firmware.

## Checked, no change needed

- Power: guards present for a short (F1), reversed battery (Q1) and voltage spikes (D1); bulk capacitors C1/C2 cover motor current surges (the Jetty brownout fix).
- Jetson buck output set by R8/R9: 5.00 V, within the Jetson's 4.75 to 5.25 V.
- In2.Cu split plane regions: 5V_LOGIC, MCU_5V, 3V3 and VBAT sit under the parts that use them.
- MCU: crystal Y1 sits right beside U8; each 100 nF decoupling capacitor is close to a U8 power pin.
- USB: 5.1k CC resistors present (USB-C hosts send 5 V), ESD protection U9, polyfuse F2, reverse-flow diode D12, auto-reset through C52.
- Sensors: the IMU sits well away from the bucks and motor drivers; I2C level shifter U12 between the 5 V MCU and the 3.3 V IMU and Qwiic side; 4.7k pull-ups on both sides; IMU interrupts on A12/A13.
- Motors: VBAT reaches the drivers; DRV_NSLEEP holds the motors off while the MCU boots or is programmed.

## Still to review

- Footprints against the real parts (1:1 paper print, when the parts arrive)
- Full PCBA quote with the final BOM

## Full PCB review (started 26 December 2026), one category at a time

### Category 1: manufacturability (can JLCPCB make it with 2 oz copper?)

Checked against JLCPCB's published capabilities for multilayer boards with 2 oz outer copper.

| Check | JLCPCB 2 oz rule | This board | Result |
|---|---|---|---|
| Thinnest track | 0.15 mm | 0.19 mm | pass |
| Gap between copper | 0.15 mm (multilayer) | 0.15 mm in about 500 places | pass, no margin |
| Smallest via | 0.15 mm hole, 0.25 mm pad | 0.25 mm hole, 0.51 mm pad | pass |
| Hole-to-hole | 0.2 mm (vias), 0.45 mm (pads) | two GND vias drilled inside the USB-C shell slots | fixed: vias removed, route.py now avoids holes |
| Ring of copper round plated holes | 0.254 mm | 0.20 mm on the four USB-C shell slots, 0.15 mm on U2's thermal vias | open, see below |
| Solder-mask strip between pads | 0.20 mm gap needed | 0.15 mm on the three 0.5 mm-pitch level shifters | fixed: pads narrowed to 0.30 mm, TI's recommended width |
| Copper to board edge | 0.2 mm | 0.4 mm | pass |
| Silkscreen line / text | 0.15 mm / 1.0 mm | 0.15 mm / 1.0 mm (0.8 mm for "5V IO" and the IMU axis letters) | pass, two small labels below the recommended height |

Open items for the owner:
- USB-C shell slots (J19): the ring is 0.20 mm, JLCPCB recommends 0.254 mm at 2 oz. Growing the pads collides with USB_DM and MCU_5V. The slots only hold the shell; JLCPCB's 1 oz absolute minimum is 0.15 mm. Accept, or move J19's neighbours and grow them.
- U2 (Jetson buck) thermal vias: 0.3 mm holes in 0.6 mm pads (0.15 mm ring), from TI's footprint. Under the exposed pad, soldered over. Accept.
- Copper gaps at exactly 0.15 mm: legal for JLCPCB's multilayer 2 oz rule but no margin. A re-route at 0.16 mm or more would fix it (about 45 minutes of routing plus the hand repairs).
- Level-shifter pads: 0.30 mm is the width in TI's own DCU0008A land pattern (TXS0102 and PCA9306 datasheets); KiCad's generic footprint uses 0.35 mm. Kept as a project footprint, rover:VSSOP-8_2.3x2mm_P0.5mm_TI_DCU in lib/rover.pretty (fp-lib-table now lists it), used by U12, U13, U14 in schematic and board. DRC: 0 errors, 0 warnings, 0 unconnected, 0 parity. ERC 0.

### Category 2: power path (battery, protection, the two 5 V bucks, 3.3 V)

Every value recomputed from the part datasheets.

| Check | Result |
|---|---|
| Fuse 15 A vs worst case (4 motors at the 3.06 A limit + electronics = 14.6 A) | pass; blade fuses carry their rating indefinitely |
| TVS SMBJ20A: stand-off 20 V > 16.8 V full pack; clamp 32.4 V < LMR33630 36 V, DRV8874 37 V operating, caps 35 V/50 V | pass |
| Reverse-polarity FET orientation (drain to battery, gate pulled to GND, 12 V zener gate clamp, forward-biases on a reversed pack) | pass |
| Reverse-polarity FET heat | **fixed**: AOD4185 (15 mOhm) had only 78 mm2 of drain copper vs the 645 mm2 its rating assumes; about 1.7 W at 10 A. Now Infineon IPD90P04P4L-04 (4.3 mOhm, same DPAK footprint and pinout, LCSC C3289172, gate +/-16 V > 12 V zener) |
| INA226: IN+ on the fuse side, IN- and VBUS on the FET side, 2 mOhm: 30 mV at 15 A (range 81.92 mV), 1.25 mA resolution, 0.45 W in a 2 W shunt | pass |
| Jetson buck TPS54560B: FB 0.8 V x (1 + 53.6/10.2) = 5.00 V; RT 243 k = 400 kHz; ripple 1.3 A (26 %) in a 7.8 A inductor; EN divider starts at about 11.5 V, stops about 10.2 V; B560C diode about 1.9 W at 16.8 V full load | pass (diode heat: see thermal category) |
| Logic buck LMR33630A: FB 1.0 V x (1 + 100/24.9) = 5.02 V; ripple 1.1 A (36 %); EN starts about 11.2 V | pass |
| 3.3 V AMS1117: (5 - 3.3) V x 0.2 A = 0.34 W; 22 uF ceramic output | pass; AMS1117 sheets ask for 22 uF tantalum, ceramic is common practice; watch 3V3 on the scope at bring-up |
| MCU_5V through SS34: about 4.65 V (ATmega2560 at 16 MHz needs 4.5 V); about 4.4-4.6 V on USB alone | pass on battery; USB-only is enough to flash. Firmware: ADC reference is MCU_5V, not 5.00 V, so measure it or read battery volts from the INA226 |
| VBAT_SENSE 100 k / 22 k: 3.03 V at 16.8 V | pass with the AVCC reference; with the internal 2.56 V reference it would saturate above 14.2 V |

### Category 3: motor drivers (DRV8874 x 4)

Checked against TI SLVSF66A.

| Check | Result |
|---|---|
| Pinout (PMODE 16, IMODE 7, VREF 5, IPROPI 6, VCP 12, CPH/CPL 13/14) | pass |
| PMODE high = PWM (IN1/IN2) mode, matches firmware | pass |
| Current limit: 2.475 V / (1.8 k x 450 uA/A) = 3.06 A; VREF within 0-3.6 V | pass |
| IPROPI 0.81 V/A into the 5 V ADC, clamped to VREF (2.48 V) | pass |
| VCP 100 nF 16 V to VM, flying cap 22 nF 50 V, VM 100 nF + 10 uF 50 V | pass, exactly the datasheet's table |
| nSLEEP 100 k pull-down (motors off while the MCU boots), nFAULT 10 k pull-ups (0.5 mA, limit 5 mA) | pass |
| IMODE 20 k = cycle-by-cycle chopping | **fixed**: datasheet: cycle-by-cycle does not support 100 % duty; at analogWrite(255) a start-up spike would leave the motor braked until the next command. Now 0 ohm (IMODE to GND = fixed off-time, re-enables after 25 us). Same footprint, so 20 k can be refitted |

### Category 4: microcontroller, clock, reset, USB

| Check | Result |
|---|---|
| Decoupling: 100 nF within 2.5-2.6 mm of each VCC pin (10, 31, 61, 80), AVCC 2.8 mm (plus ferrite), AREF 4.1 mm, 10 uF bulk | pass |
| Crystal 16 MHz, CL 12 pF: 18 pF caps = 2 x (12 - 3 pF stray); crystal 5.5 mm from the pins | pass. XTAL1's load cap C48 sits about 10 mm from the crystal (XTAL1 17 mm, XTAL2 15 mm in all): adds about 1-2 pF, pulls the frequency by ppm, harmless for UART and timing. Left as is |
| Reset: 10 k pull-up, 1N4148W clamp to 5 V (stops the DTR pulse overshooting), 100 nF DTR auto-reset, button, ISP header; trace stays out of the motor area | pass |
| CH340C: 5 V supply with 100 nF on V3, 1 k series resistors on TX/RX, D+/D- straight to the connector through the USBLC6 | pass |
| USB-C: 5.1 k on CC1 and CC2 (a C-to-C cable gives 5 V), 500 mA polyfuse, SS14 so USB never back-feeds the battery side | pass |
| USB D+/D- lengths 46/59 mm, 12 mm apart: at 12 Mbit/s that is 0.08 ns, far below the bit time | pass |
| Firmware pins: encoder A on INT2-5 (D2, D3, D18, D19), encoder B on pin-change pins (A8-A11), IMU INT on PCINT (A12, A13), all motor IN pins are hardware PWM, Timer0 untouched (millis) | pass. Firmware note: raise motor PWM from 490 Hz to about 20 kHz (DRV8874 accepts up to 100 kHz) to stop motor whine |

### Category 5: sensors, I2C and level shifting

| Check | Result |
|---|---|
| BMI088 in I2C mode, addresses 0x18 / 0x68; INA226 0x40: no clashes | pass. Qwiic sensors added later must avoid 0x18, 0x40, 0x68 |
| PCA9306: VREF1 3.3 V, VREF2/EN via 200 k to MCU_5V (TI's standard circuit; VREF2 must be VREF1 + 0.6 V to 5.5 V); 4.7 k pull-ups both sides | pass |
| TXS0102 (IMU interrupts, Jetson UART): VCCA 3.3 V <= VCCB 4.65 V as required; OE tied to VCCA; internal 10 k pull-ups, no external ones added | pass |
| IMU interrupts are push-pull into a TXS0102, UART is push-pull: both supported | pass |

### Category 6: connectors and pinouts

| Check | Result |
|---|---|
| J1 XT60 polarity | **fixed, would have stopped the board working**: on an XT60 the chamfered end is the negative contact and the square end positive. The footprint's chamfer sat next to pad 1, which carried VBAT_IN, so a battery would have arrived reversed (Q1 would block it: no damage, but no power). Now pin 1 = GND, pin 2 = VBAT_IN, and the footprint is turned 180 degrees so both pads land on their existing copper (`scripts/j1_polarity.py`; two GND vias that ended up inside the GND pad removed). "+" and "-" printed beside J1 and the Jetson terminal J2. Check the battery lead with a meter before the first plug-in |
| Motor JST-XH (pin 1 M-, 2 encoder 5 V, 3 A, 4 B, 5 encoder GND, 6 M+) | pass, confirmed with the owner from the maker's wiring picture (item 7) |
| Qwiic J20/J25/J26: 1 GND, 2 3.3 V, 3 SDA, 4 SCL | pass, the SparkFun Qwiic order |
| Jetson UART header: 1 GND, 2 Jetson TX, 3 Jetson RX (net names follow the Jetson's pins: MCU TX goes to "JET_RX") | pass |
| ISP header: standard AVR 6-pin | pass |
| Jetson terminal J2: 1 5V_JET, 2 GND | pass, now marked + and - |

### Category 7: heat

| Part | Worst normal load | Estimate | Result |
|---|---|---|---|
| Q1 reverse-polarity FET | 8 A | about 0.4 W (after the part swap) | pass |
| R57 shunt | 15 A | 0.45 W in a 2 W 2512 | pass |
| DRV8874 (each) | 3 A at the limit | about 1.8 W, about 60 C rise on its exposed pad and 6 vias; has 175 C thermal shutdown | pass for short stalls; typical 1 A is about 0.2 W |
| U1 TPS54560B | 5 V 4 A from 16.8 V | about 0.8 W | pass |
| D4 B560C catch diode | 4 A at 16.8 V in | about 1.4 W in an SMC, anode on the GND planes | pass, the warmest part on the board; feel it at bring-up |
| U2 LMR33630A | 1.5 A | about 0.4 W | pass |
| U3 AMS1117 | 0.2 A | 0.34 W | pass |

### Category 8: silkscreen and documents

- Block outlines, names, IMU axes and the power polarity marks added (step 3). DRC silkscreen checks clean; text 1.0 mm (0.8 mm for "5V IO", the axis letters), lines 0.15 mm.
- Docs updated for every change in this review: design notes (Q1, IMODE, IMU axes), pin map (J1), test plan (J1 polarity check), assembly and BOM (Q1), README (new scripts and run order).

### Re-review after the part swaps (26 December 2026, evening)

Every category run again on the board as it stands after L1, SW1 and FB1 changed.

| Category | Result |
|---|---|
| 1 Manufacturability | thinnest track 0.19 mm; vias 0.6/0.3 (680), 0.8/0.4 (58), 1.1/0.7 (3); smallest via ring 0.13 mm, JLCPCB allows 0.05; closest holes 0.42 mm apart (rule 0.25); copper to edge 0.4 mm. Pass |
| 2 Power path | **fixed:** the battery current from J1 to the fuse ran in one 1 mm track (about 5 A comfortable), and the fuse-to-shunt pour narrowed to 1 mm. Now 5.1 mm and 2.8 mm at the narrowest (batt_path.py). **fixed:** the buck switch nodes changed layer through one small via each; now 4 in parallel (via_stitch.py). L1 Isat 18 A vs 5.65 A peak. Pass |
| 3 Motor drivers | outputs 0.45 mm in 2 oz: about 20 C rise at a 3 A stall, 1 to 2 C at 1 A. Second via added at most layer changes. Driver circuit unchanged. Pass |
| 4 MCU, clock, reset, USB | SW1 Alps SKQG pads within 0.05 mm of the footprint; nothing else changed. Pass |
| 5 Sensors, I2C | unchanged. Pass |
| 6 Connectors | unchanged; J1 polarity fix still in place (pin 1 GND, pin 2 VBAT_IN). Pass |
| 7 Heat | L1 9.5 mOhm (was 20): about 0.15 W less at 4 A. Battery path see category 2. Pass |
| 8 Silkscreen | block labels clear of part bodies; DRC silkscreen checks clean. Pass |
| 9 BOM | 89 lines, 71 with LCSC numbers. L1 C2041326, SW1 C116647, U10 C84681, U4-U7 C1855818 (Global Sourcing). J19 USB-C carries JLCPCB's $0.03 special-handling fee: accept. Pass |

DRC 0 errors, 0 warnings, 0 unconnected, 0 parity; ERC 0. Outputs re-exported.

### Category 9: BOM

- 89 lines. The review changed Q1 (IPD90P04P4L-04, LCSC C3289172), R19/R24/R29/R34 (0 ohm) and the U12-U14 footprint name.
- Step 4 (items 8 and 9), 2026-12-26: LCSC numbers chosen from JLCPCB's in-stock catalog (CDFER snapshot, about 612,000 parts) and kept in `scripts/lcsc.csv`; `export.py` writes them into the BOM. 70 of 89 lines filled.
  - DRV8874PWPR in stock (C1855818), replacing the pre-order automotive match. CH340C C84681 (no minimum). PCA9306DCUR, TXS0102DCUR, USBLC6-2SC6 now the TI/ST originals. Crystal C12668: 16 MHz, CL 12 pF, 20 ppm, matches the 18 pF load caps.
  - FB1: BLM18PG601SN1D is not stocked; GZ1608D601TF (C1002, Basic, 600 ohm at 100 MHz) instead.
  - L1: SRR1260-6R8Y is not in JLCPCB stock. Replaced by Bourns SRP1265A-6R8M (C2041326, in stock, checked live on JLCPCB): same 6.8 uH, Isat 18 A instead of 7.8 A, 9.5 mOhm. New project footprint from the Bourns recommended layout (3.1 x 5.0 mm pads, 14.2 mm outside); L1 turned 90 degrees so the wider pads miss a GND via and the U1_FB trace; SW_JET reaches pad 1 by a short B.Cu run and a new via. Block labels in silk.py now also stay off part bodies (JETSON 5V BUCK had landed under L1).
  - Stock checked live on JLCPCB at order time: CH340C use C84681 (in stock; C7464026 was a hand pick on the site); SW1 TL3342 out of stock, replaced by Alps SKQGADE010 C116647 (pads within 0.05 mm of the TL3342 footprint); DRV8874PWPR C1855818 and the -Q1 version out of stock at JLCPCB, ordered through Global Sourcing (no stocked driver matches its 200 mOhm switches at 4S voltage).
  - Left blank on purpose: hand-soldered through-hole parts (XT60, fuse holder and fuse, all 2.54 mm headers).
  - 62 unique parts, 35 of them Extended (about $3 setup fee each, about $105); parts themselves about $39 per board at one-piece prices. The seven odd 1 % resistors (regulator dividers) and the green/blue LEDs are Extended because no Basic part exists; swapping them would change output voltages or colours.

- 2026-12-27: JLCPCB Standard assembly chosen. The CPL file had listed surface-mount parts only, so JLCPCB had no position for any through-hole connector and dropped J2-J6 even though the BOM gave them LCSC numbers. `export.py` now also places every through-hole part that has an LCSC number, at the centre of its pads (KiCad puts their origin on pin 1). XT60 J1 now has C98733 (Amass XT60-M, male, the board side; the battery lead carries the female). Still hand-soldered: the fuse holder (Keystone 3568, not in JLCPCB's catalog) and the 2.54 mm pin headers.
- 2026-12-27 (later): every BOM line now has an LCSC number (89 of 89). Pin headers: XFCN PZ254V series (1x3 C2937625, 1x4 C2691448, 1x5 C492404, 2x3 C492420, 2x4 C492421, 2x10 C492427). Fuse holder F1: Keystone 3568, C5249699 (number supplied by the owner, confirmed on LCSC). The 15 A mini blade fuse itself is bought separately and pushed in by hand.
