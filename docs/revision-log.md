# Revision log

## Rev B (December 2026): designed, not yet fabricated

Fully custom board: the plug-in Arduino Mega is replaced by its processor on the board.

- ATmega2560-16AU (TQFP-100) with the Arduino Mega 2560 pin mapping and bootloader: every signal
  keeps its rev A Arduino pin, so `pin-map.md` and the rover firmware are unchanged
- 16 MHz crystal (CL 12 pF, 18 pF load capacitors), 100 nF at each VCC pin pair, ferrite-filtered
  AVCC, decoupled AREF, reset with pull-up, clamp diode and button
- USB-C with 5.1 k CC pull-downs, USBLC6 ESD protection, 500 mA polyfuse, CH340C USB-serial with
  DTR auto-reset; 6-pin ISP header to burn the bootloader
- USB powers only the MCU rail (through its own Schottky), so the board can be flashed without the
  battery and USB never back-feeds the logic buck
- Board 130 x 95 mm (rev A 150 x 100 mm): the Mega footprint and its headers are gone
- Four layers (rev A: two): In1.Cu solid GND plane, In2.Cu split into 5V_LOGIC, MCU_5V, 3V3 and
  VBAT regions. On two layers the autorouter left 6-20 connections open around the MCU, all on the
  power rails, and a solid return plane under the motor drivers and bucks is better practice anyway
- DRV8874s turned 180 degrees so their outputs face the motor connector; connector pin 1 is now
  OUT2 (M-) and pin 6 OUT1 (M+). Rev A motor cables need pins 1 and 6 swapped, or swap the motor leads
- IO ports J14, J16, J17 moved from A7/A14/A15 to D47/D43/D42 (see pin-map.md)
- Motor supply: VBAT copper pour along the driver row; each DRV8874's VM, VCP and charge-pump
  capacitors placed at its pins (rev A left them where the packer put them, about 8 mm away)
- Eight more test points (67): reset, AVCC, AREF, USB VBUS and D+/D-, Serial0 TX/RX, DTR; a new
  MCU bring-up stage in the test plan
- 3D model: KiCad 10 ships no model for four of the footprints used (DRV8874 HTSSOP-16 variant,
  both buck converter packages, the SRN8040 inductor), so they showed as bare footprints in the
  rev A STEP. `build_pcb.py` now substitutes the matching package model

Design review (26 December 2026), before ordering:

- Encoder connectors J3-J6: pins 2 and 5 swapped so they match the motors' cable (pin 2 encoder 5 V,
  pin 5 encoder GND); the review caught the encoder supply and ground reversed
- Battery current monitor: INA226 (U15, I2C 0x40) across a 2 mOhm 2512 shunt (R57) between the fuse
  and the reverse-polarity FET, with Kelvin sense lines and test point TP68 (68 test points)
- Two more Qwiic ports (J25, J26), so three in all
- Every unused Mega pin brought out: J22 (2x10, 16 digital pins in chip order, 5 V and GND), J23
  (Serial2 with 5 V and GND), J24 (A7, A14, A15 with 5 V and GND). An In2 5V_LOGIC island under the
  headers feeds their 5 V pins
- R3, R4, C3 moved to make room for the shunt
- Re-routed from scratch. Track repairs the autorouter could not do are in `scripts/review_fixes.py`;
  J18's 3V3 pins now join an arm of the In2 3V3 plane
- Copper weight checked on the routed board: 2 oz outer copper stays (0.45 mm motor tracks at a
  3 A stall rise about 20 C at 2 oz, about 60 C at 1 oz)
- ERC 0, DRC 0 errors and 0 warnings, 0 unconnected items, schematic parity clean


## Rev A (December 2026): designed, not yet fabricated

First design. Schematic, layout, design checks, test plan and functional-test sketch.

Design decisions made during rev A, and why:

- IMU: the TDK ICM-42688-P was the first choice, but its datasheet could not be downloaded at the
  time, so the design uses the Bosch BMI088, whose datasheet was checked pin by pin
- TVS diode moved from the fused input to after the reverse-polarity FET, so a reversed battery
  cannot forward-bias it through the fuse
- Motor net class narrowed to 0.45 mm so tracks can enter the DRV8874's 0.65 mm-pitch pads; the
  motor current is carried by copper pours and the VBAT trunk
- DRV8874 footprints without the library's thermal vias (their 0.2 mm holes are below the board
  house's standard minimum); 0.3 mm thermal vias are added in the pad instead
- BMI088 SDO pins pulled down through 10 k resistors rather than tied to ground, which fixes the
  I2C addresses at 0x18 and 0x68 and keeps the pins testable

## To check before ordering rev B

- Confirm stock and LCSC part numbers for every BOM line (the LCSC column is left blank),
  especially the ATmega2560, which is often the long-lead part
- Check the crystal's load capacitance against C48/C49 (18 pF assumes CL = 12 pF)
- Check the XT60, screw terminal, JST-XH and USB-C footprints against the parts ordered
- Review the autorouted signal tracks around the ATmega2560
- Confirm the 4-layer stackup and 2 oz outer copper option with the board house

## Next revision candidates

- Results from the test plan
- Hand-route the remaining motor current paths (outputs to the connectors)

- Full PCB review, nine categories (docs/review-notes.md). Changes from it:
  - J1 XT60: pin 1 GND / pin 2 VBAT_IN and footprint turned 180 degrees, so the chamfered (negative) contact meets GND; as first drawn a battery would have arrived reversed. + and - printed at J1 and J2.
  - Q1: IPD90P04P4L-04 (4.3 mOhm) instead of AOD4185 (15 mOhm), same DPAK footprint; the drain tab has too little copper for the old part at 10 A.
  - DRV8874 IMODE: 0 ohm instead of 20 k (fixed off-time chopping, works at 100 % PWM duty).
  - U12-U14: TI DCU0008A land pattern (0.30 mm pads) as project footprint rover:VSSOP-8_2.3x2mm_P0.5mm_TI_DCU, for the 2 oz solder-mask strip.
  - Two GND vias drilled inside the USB-C shell slots removed; route.py now keeps vias out of holes.
  - Silkscreen block outlines, names and IMU axis marks (scripts/silk.py).
  - LCSC numbers for 71 of 89 BOM lines (scripts/lcsc.csv); the rest are hand-soldered through-hole parts.
  - L1: Bourns SRP1265A-6R8M (Isat 18 A) instead of SRR1260-6R8Y (not stocked), project footprint, turned 90 degrees (scripts/l1_swap.py).
  - SW1: Alps SKQGADE010 instead of TL3342 (out of stock), same pads. FB1: Sunlord GZ1608D601TF instead of BLM18PG601SN1D.
  - Re-review after the part swaps (scripts/via_stitch.py, scripts/batt_path.py):
    - Buck switch nodes: 4 vias in parallel at each layer change (was 1); single vias at the IC pins widened to 1.1/0.7 mm.
    - Motor outputs: a second via at most layer changes, 0.8/0.4 mm.
    - Battery path: narrowest copper J1 -> fuse 5.1 mm (was 1.0 mm), fuse -> shunt 2.8 mm (was 1.0 mm); new VBAT_IN pour on B.Cu.
  - DRC 0 errors, 0 warnings, 0 unconnected, 0 parity; ERC 0.
