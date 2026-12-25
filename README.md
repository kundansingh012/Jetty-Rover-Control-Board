# Jetty control board (rev A)

**Status: designed and checked in KiCad, not yet fabricated or tested.**

A control and power board for my [lane-following mecanum robot](https://github.com/kundansingh012/Engineering-Project/tree/main/Vision-Based%20Lane-Following%20Mecanum%20Robot), to replace its loose
wiring. It plugs onto the Arduino Mega 2560 as a shield, takes the 4S battery and gives:

- a 5 V, 5 A supply for the Jetson Nano, on its own buck converter
- four DRV8874 H-bridges for the encoder gear motors, with current sense and a 3 A limit
- an on-board BMI088 IMU on 3.3 V I2C, level-shifted to the Mega, plus a Qwiic port
- ten 3-pin 5 V IO ports and a 3.3 V header
- a level-shifted UART between the Jetson and the Mega
- 59 labelled test points for in-circuit and functional test

<p align="center">
  <img src="images/board-iso.png" width="760" alt="Rev A board in 3D, exported from KiCad with the component models">
</p>

## Power tree

```
4S LiPo 12.8-16.8 V -> XT60 -> 15 A fuse -> P-FET reverse-polarity block -> TVS -> VBAT
   VBAT -> TPS54560B buck  -> 5 V 5 A  -> Jetson Nano (screw terminal)
   VBAT -> LMR33630A buck  -> 5 V 3 A  -> Mega (through a Schottky), encoders, IO ports
                                 5 V -> AMS1117 -> 3.3 V -> IMU, level shifters, Qwiic, header
   VBAT -> 4 x DRV8874 -> motors
```

Every value, with the datasheet calculation behind it, is in [docs/design-notes.md](docs/design-notes.md).

## Design checks

| Check | Result |
| --- | --- |
| Electrical rules check (KiCad 10) | 0 errors, 0 warnings |
| Design rules check (JLCPCB 2-layer rules) | 0 errors, 0 warnings |
| Routing | every net routed, 0 unconnected; board matches the schematic (0 parity issues) |
| Size | 150 x 100 mm, two layers, 2 oz copper, 1.6 mm |
| Parts | 206 parts, 107 nets |

These are software checks. Nothing on this board has been built or measured yet; the test plan below
is what will be run when it arrives.

## Figures

<p align="center">
  <img src="images/board-top.png" width="760" alt="Top view: motor connectors along the top edge, power on the right, Mega headers and IO ports in the middle">
</p>
<p align="center">
  <img src="images/board-bottom.png" width="760" alt="Bottom view: ground pour and the Mega shield pins">
</p>
<p align="center">
  <img src="images/schematic-power.png" width="760" alt="Power sheet: battery protection, Jetson and logic buck converters, 3.3 V regulator">
</p>
<p align="center">
  <img src="images/schematic-motors.png" width="760" alt="Motor sheet: four DRV8874 H-bridges with current sense and encoder connectors">
</p>
<p align="center">
  <img src="images/schematic-mcu.png" width="760" alt="Microcontroller sheet: Arduino Mega shield connections, IO ports, reset and status LEDs">
</p>
<p align="center">
  <img src="images/schematic-sensors.png" width="760" alt="Sensor sheet: BMI088 IMU, I2C and UART level shifters, Qwiic port">
</p>
<p align="center">
  <img src="images/layout-front-copper.png" width="760" alt="Front copper: signal routing, the VBAT trunk to the motor drivers and the power pours">
</p>
<p align="center">
  <img src="images/layout-back-copper.png" width="760" alt="Back copper: ground plane with signal crossings">
</p>

## Testing when the board arrives

- [docs/test-plan.md](docs/test-plan.md): visual check, unpowered resistance and diode checks,
  powered rail checks with a current-limited supply, protection tests, rails under load, then the
  functional test, with limits and a results sheet
- [test/fct_jetty_board/](test/fct_jetty_board/fct_jetty_board.ino): Arduino sketch that runs the
  automatic functional tests (battery sense, motor drivers with encoders and current sense, IMU IDs
  and gravity, UART loopback, LEDs) and prints PASS or FAIL for each
- [docs/test-points.csv](docs/test-points.csv): every test point, its net and its position on the board

## Files

```
jetty-control-board.kicad_pro / .kicad_sch / .kicad_pcb   KiCad 10 project (root sheet + 4 sub-sheets)
power, motors, mcu, sensors .kicad_sch                    schematic sheets
lib/                        custom symbols (DRV8874, Mega shield) and the Mega shield footprint
scripts/design.py           the design as code: every part, value and net
scripts/gen_sch.py          writes the schematic and netlist from design.py
scripts/setup_rules.py      net classes and design rules
scripts/build_pcb.py        board outline and placement
scripts/route.py            thermal vias, power copper, Freerouting, copper pours
scripts/sync_nets.py        net names, fields and no-connect nets from the schematic; stub clean-up
scripts/trim_trunk.py       trims and splits the VBAT trunk at its branches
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
`gen_sch.py`, `setup_rules.py`, `build_pcb.py`, `route.py pre`, `route.py route`, `route.py post`,
`sync_nets.py`, `trim_trunk.py`, `place_refs.py` and `export.py` from `scripts/`.

## Credits

The Arduino Mega shield footprint is adapted from the Alarm-Siren
[arduino-kicad-library](https://github.com/Alarm-Siren/arduino-kicad-library), licensed CC BY-SA 4.0
(the adapted footprint in `lib/rover.pretty` is under the same licence). Routing was done with
[Freerouting](https://github.com/freerouting/freerouting). All other symbols and footprints are
KiCad 10's own libraries.
