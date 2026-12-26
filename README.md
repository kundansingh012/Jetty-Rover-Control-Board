# Jetty control board (rev B)

**Status: designed and checked in KiCad, not yet fabricated or tested.**

A control and power board for my [lane-following mecanum robot](https://github.com/kundansingh012/Engineering-Project/tree/main/Vision-Based%20Lane-Following%20Mecanum%20Robot), to replace its loose
wiring. Rev B is a fully custom board: the Arduino Mega's processor, the ATmega2560, is on the board
itself, with the Mega's pin mapping and bootloader, so the rover firmware and the Arduino IDE work
unchanged. It takes the 4S battery and gives:

- an ATmega2560 at 16 MHz, programmed over USB-C (CH340C with auto-reset), with a 6-pin ISP header
- a 5 V, 5 A supply for the Jetson Nano, on its own buck converter
- four DRV8874 H-bridges for the encoder gear motors, with current sense and a 3 A limit
- an on-board BMI088 IMU on 3.3 V I2C, level-shifted to the MCU, plus three Qwiic ports
- an INA226 battery current monitor on a 2 mOhm shunt, reading everything the board draws
- ten 3-pin 5 V IO ports, a 3.3 V header, and every unused MCU pin on a header (19 digital and
  analog pins plus Serial2)
- a level-shifted UART between the Jetson and the MCU
- 68 labelled test points for in-circuit test, MCU bring-up and functional test

<p align="center">
  <img src="images/board-iso.png" width="760" alt="Rev B board in 3D, exported from KiCad with the component models">
</p>

## Rev A and rev B

| | Rev A | Rev B |
| --- | --- | --- |
| Controller | plug-in Arduino Mega 2560 (board is a shield) | ATmega2560 on the board |
| Programming | the Mega's USB-B | USB-C, CH340C, auto-reset; ISP header for the bootloader |
| Size | 150 x 100 mm | 130 x 95 mm |
| Layers | 2 | 4: signal / GND plane / split power plane / signal |
| Motor supply | autorouted tracks to each driver | VBAT copper pour along the driver row; driver capacitors at the pins; drivers turned so OUT1/OUT2 face their connector |
| Test points | 59 | 67 (adds reset, AVCC, AREF, USB and serial lines) |

Rev A is kept in this repository's history under the tag
[`rev-A`](https://github.com/kundansingh012/Jetty-Rover-Control-Board/tree/rev-A).

## Power tree

```
4S LiPo 12.8-16.8 V -> XT60 -> 15 A fuse -> P-FET reverse-polarity block -> TVS -> VBAT
   VBAT -> TPS54560B buck  -> 5 V 5 A  -> Jetson Nano (screw terminal)
   VBAT -> LMR33630A buck  -> 5 V 3 A  -> encoders, IO ports; MCU rail through a Schottky
   USB-C  -> 500 mA polyfuse -> Schottky -> MCU rail (flash and debug without the battery)
                                 5 V -> AMS1117 -> 3.3 V -> IMU, level shifters, Qwiic, header
   VBAT -> 4 x DRV8874 -> motors
```

Every value, with the datasheet calculation behind it, is in [docs/design-notes.md](docs/design-notes.md).

## Design checks

| Check | Result |
| --- | --- |
| Electrical rules check (KiCad 10) | 0 errors, 0 warnings |
| Design rules check (JLCPCB 4-layer rules) | 0 errors, 0 warnings |
| Routing | every net routed, 0 unconnected; board matches the schematic (0 parity issues) |
| Size | 130 x 95 mm, four layers (In1 GND plane, In2 split into 5V_LOGIC / MCU_5V / 3V3 / VBAT), 1.6 mm |
| Parts | 242 parts, 127 nets, 630 vias |

These are software checks. Nothing on this board has been built or measured yet; the test plan below
is what will be run when it arrives.

## Figures

<p align="center">
  <img src="images/board-top.png" width="760" alt="Top view: motor connectors and drivers along the top edge, power on the right, ATmega2560 and USB-C bottom left, IO headers along the bottom edge">
</p>
<p align="center">
  <img src="images/board-bottom.png" width="760" alt="Bottom view: ground pour stitched to the inner GND plane">
</p>
<p align="center">
  <img src="images/schematic-power.png" width="760" alt="Power sheet: battery protection, Jetson and logic buck converters, 3.3 V regulator">
</p>
<p align="center">
  <img src="images/schematic-motors.png" width="760" alt="Motor sheet: four DRV8874 H-bridges with current sense and encoder connectors">
</p>
<p align="center">
  <img src="images/schematic-mcu.png" width="760" alt="Microcontroller sheet: ATmega2560 with decoupling, 16 MHz crystal, reset and ISP header, IO ports, status LEDs">
</p>
<p align="center">
  <img src="images/schematic-usb.png" width="760" alt="USB sheet: USB-C with ESD protection and polyfuse, CH340C USB-serial with auto-reset">
</p>
<p align="center">
  <img src="images/schematic-sensors.png" width="760" alt="Sensor sheet: BMI088 IMU, I2C and UART level shifters, Qwiic port">
</p>
<p align="center">
  <img src="images/layout-front-copper.png" width="760" alt="Front copper: signal routing, the VBAT trunk to the motor drivers and the power pours">
</p>
<p align="center">
  <img src="images/layout-back-copper.png" width="760" alt="Back copper: signal routing and ground pour">
</p>
<p align="center">
  <img src="images/layout-power-plane.png" width="560" alt="Inner layer 2: power plane split into 5V_LOGIC, MCU_5V, 3V3 and VBAT regions">
</p>

## Testing when the board arrives

- [docs/test-plan.md](docs/test-plan.md): visual check, unpowered resistance and diode checks,
  powered rail checks with a current-limited supply, protection tests, rails under load, MCU
  bring-up (USB enumeration, ISP signature, burning the bootloader, first upload, clock check),
  then the functional test, with limits and a results sheet
- [test/fct_jetty_board/](test/fct_jetty_board/fct_jetty_board.ino): Arduino sketch that runs the
  automatic functional tests (battery sense, motor drivers with encoders and current sense, IMU IDs
  and gravity, UART loopback, LEDs) and prints PASS or FAIL for each
- [docs/test-points.csv](docs/test-points.csv): every test point, its net and its position on the board

## Files

```
jetty-control-board.kicad_pro / .kicad_sch / .kicad_pcb   KiCad 10 project (root sheet + 5 sub-sheets)
power, motors, mcu, usb, sensors .kicad_sch               schematic sheets
lib/                        custom DRV8874 symbol
scripts/design.py           the design as code: every part, value and net
scripts/gen_sch.py          writes the schematic and netlist from design.py
scripts/setup_rules.py      net classes and design rules
scripts/build_pcb.py        4-layer board, outline and placement (decoupling placed at the pins), 3D model fixes
scripts/route.py            thermal vias, GND fan-out, inner planes, Freerouting, pours and stitching
scripts/maze.py             grid router for the last few connections the autorouter leaves open
scripts/fix_route.py        finishing pass: via drill fixes, GND vias for pads the pours miss
scripts/review_fixes.py     hand repairs to this route (motor driver A pins, buck, bottom edge, U13 GND)
scripts/sync_nets.py        net names, fields and no-connect nets from the schematic; stub clean-up
scripts/trim_trunk.py       trims and splits the VBAT trunk at its branches
scripts/j1_polarity.py      turns the XT60 so its chamfered (negative) end sits on GND
scripts/make_fp_srp1265a.py writes the Bourns SRP1265A footprint (L1) into lib/rover.pretty
scripts/l1_swap.py          puts the SRP1265A in as L1, turned 90 degrees, with its SW_JET link
scripts/via_stitch.py       extra vias where the buck switch nodes and motor outputs change layer
scripts/batt_path.py        widens the battery path J1 -> fuse -> shunt (pours on F.Cu and B.Cu)
scripts/lcsc.csv            LCSC part numbers for the JLCPCB BOM (read by export.py)
scripts/silk.py             silkscreen block outlines and names, IMU axis marks, + and - at the power connectors
scripts/place_refs.py       moves reference designators to clear spots on the silkscreen
scripts/export.py           PDFs, Gerbers, drill, BOM, pick-and-place, STEP, GLB, renders
scripts/web_textures.py     bare-board renders for the 3D model on my portfolio site
export/                     manufacturing and CAD outputs (see below)
docs/                       design notes, pin map, test plan, assembly and BOM notes, revision log
test/fct_jetty_board/       functional-test sketch
```

`export/` holds the schematic and layout PDFs, a Gerber and drill zip for the board house, a BOM and a
pick-and-place file in JLCPCB's format, the 3D model as STEP and GLB, and renders.

To rebuild everything with KiCad 10's Python: `design.py` is imported by the others, then run
`gen_sch.py`, `setup_rules.py`, `build_pcb.py`, `route.py pre`, `route.py route`, then `route.py import`,
`route.py cont` and `route.py route` again until the count stops falling, `route.py import`, `maze.py`,
`route.py finish`, `fix_route.py`, `review_fixes.py`, `maze.py`, `fix_route.py`, `j1_polarity.py`, `l1_swap.py`, `via_stitch.py`, `batt_path.py`, `sync_nets.py`,
`trim_trunk.py`, `silk.py`, `place_refs.py` and `export.py` from `scripts/`. The autorouter's result varies from
run to run, so a fresh route may leave different connections to finish, and `review_fixes.py` repairs
the spots of the current route by their coordinates. Freerouting 2.6 tries six fallback strategies
after it stalls and saves only at the very end; `route.py` runs just the one that helped here
(`fanout-retry`), which takes the full route to about 45 minutes.

## Credits

Routing was done with [Freerouting](https://github.com/freerouting/freerouting). Symbols and
footprints are KiCad 10's own libraries, apart from the DRV8874 symbol in `lib/`. Rev A's Arduino
Mega shield footprint (tag `rev-A`) was adapted from the Alarm-Siren
[arduino-kicad-library](https://github.com/Alarm-Siren/arduino-kicad-library), CC BY-SA 4.0.
Where KiCad 10 has no 3D model for a footprint, `build_pcb.py` substitutes the matching package
model (for the L2 inductor, a scaled model of the same Bourns family).
