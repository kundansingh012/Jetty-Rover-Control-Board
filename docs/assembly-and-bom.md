# Fabrication, assembly and BOM notes

## Fabrication (JLCPCB standard 2-layer)

| Item | Value |
| --- | --- |
| Size | 150 x 100 mm, 3 mm corner radius |
| Layers | 2 |
| Copper | 2 oz (70 um) outer layers: motor and battery currents |
| Thickness | 1.6 mm FR-4 |
| Min track / clearance | 0.25 mm signal tracks, 0.15 mm clearance (0.5-2.5 mm power tracks) |
| Min drill | 0.3 mm vias, 0.6 mm via pad |
| Finish | HASL lead-free (ENIG optional, flatter for the 0.5 mm pitch parts) |
| Solder mask / silk | green / white |

Files: `export/gerbers/` (Gerbers + Excellon drill, zipped as
`export/jetty-control-board-gerbers.zip`).

## Assembly

- SMT parts on the top side only: suitable for JLCPCB economic or standard
  PCBA. Files: `export/jetty-control-board-bom-jlc.csv` and
  `export/jetty-control-board-cpl-jlc.csv`.
- Through-hole parts are hand-soldered after SMT: XT60 J1, fuse holder F1,
  screw terminal J2, JST-XH J3-J6, pin headers J7-J17 and J19, and the Mega
  stacking headers.
- **Mega headers.** Solder long-tail male headers into the A1 footprint from
  the top, pins pointing down into the Mega's female headers: 1 x 8 (power),
  2 x 1 x 8 (A0-A15), 1 x 10 (D8-D13, GND, AREF, SDA, SCL), 2 x 1 x 8 (D0-D7,
  D14-D21) and the 2 x 18 double row (D22-D53). Use the Mega itself as the jig so
  the pins come out straight.
- The ICSP 2 x 3 position is left empty; its holes give the Mega's ICSP pins clearance.
- Fit the 15 A ATM mini blade fuse last, after ICT stage A.

## BOM notes

Part numbers are given as manufacturer part numbers (MPN). JLCPCB's BOM tool
matches MPNs to LCSC stock; confirm each match before ordering, especially:

| Ref | Part | Why this part | Check when ordering |
| --- | --- | --- | --- |
| U4-U7 | TI DRV8874PWPR | 37 V / 6 A peak H-bridge with built-in current mirror (no shunt resistors) and cycle-by-cycle limit | stock; HTSSOP-16 with exposed pad |
| U1 | TI TPS54560BDDAR | 60 V input headroom over a 16.8 V pack, 5 A for the Jetson, adjustable UVLO | HSOP-8 PowerPAD |
| U2 | TI LMR33630ADDAR | 3 A synchronous, 400 kHz, small external part count | "A" suffix = 400 kHz |
| U3 | AMS1117-3.3 | common, SOT-223, plenty for a light 3.3 V rail | JLC basic part |
| U8 | Bosch BMI088 | IMU designed for drones and robots with motor vibration | LGA-16, needs PCBA (not hand-solderable) |
| U9 | TI PCA9306DCUR | I2C level translation that keeps the open-drain behaviour | VSSOP-8 |
| U10, U11 | TI TXS0102DCUR | auto-direction translators for interrupts and UART | VSSOP-8 |
| Q1 | AOS AOD4185 | 40 V P-FET, low Rds(on), DPAK | Rds(on) at VGS -10 V, VGS max +/-20 V |
| L1 | Bourns SRR1260-6R8Y | 12 x 12 mm shielded, 6.8 uH | Isat >= 7 A |
| L2 | Bourns SRN8040-8R2Y | 8 x 8 mm, 8.2 uH | Isat >= 4 A |
| D4 | Diodes B560C-13-F | 60 V 5 A Schottky catch diode | SMC |
| D1 | SMBJ20A | 20 V stand-off TVS | unidirectional |
| C1, C2 | 330 uF 35 V electrolytic, 10 x 10.5 mm | bulk for motor PWM and braking | low ESR, 105 C |
| C4, C5, C13 | 4.7 uF / 10 uF 50 V X7R 1210 | buck input capacitors | 50 V rating keeps capacitance at 16.8 V |
| C8-C10 | 47 uF 10 V X5R 1210 | Jetson buck output | |
| F1 | Keystone 3568 holder + 15 A ATM mini blade fuse | replaceable, high current | |
| J1 | AMASS XT60-M (male, PCB) | matches the battery's female XT60 | |
| A1 | Mega 2560 shield header set | | long-tail stacking headers |

Resistors 0603 1 % unless noted, capacitors 0603 X7R unless noted.
