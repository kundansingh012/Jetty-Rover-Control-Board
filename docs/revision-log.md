# Revision log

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

## To check before ordering

- Confirm stock and LCSC part numbers for every BOM line (the LCSC column is left blank)
- Check the Mega shield footprint against a physical Mega and the stacking headers to be used
- Check XT60, screw terminal and JST-XH footprints against the parts ordered

## Rev B candidates (after testing rev A)

- Hand-route the motor current loops and review the autorouted signal tracks
- Results from the test plan
