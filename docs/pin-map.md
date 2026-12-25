# Pin map (ATmega2560, Arduino Mega numbering)

Rev B puts the ATmega2560 on the board with the Arduino Mega pin mapping and
bootloader, so the pin numbers below are the ones used in Arduino code
(board "Arduino Mega or Mega 2560"). The port pin is given for reference.

Motor and encoder pins match the current rover firmware
(`arduino/rover_arduino/rover_arduino.ino`). New on this board: encoder
channel B, driver fault and current-sense lines, driver sleep, IMU, Jetson UART.

| Arduino pin (port) | Net | Function | Direction |
| --- | --- | --- | --- |
| D6 / D5 (PH3 / PE3) | MA_IN1 / MA_IN2 | Motor A (back left) PWM | out |
| D8 / D7 (PH5 / PH4) | MB_IN1 / MB_IN2 | Motor B (front left) PWM | out |
| D12 / D11 (PB6 / PB5) | MC_IN1 / MC_IN2 | Motor C (front right) PWM | out |
| D46 / D44 (PL3 / PL5) | MD_IN1 / MD_IN2 | Motor D (back right) PWM | out |
| D2 / A8 (PE4 / PK0) | ENCA_A / ENCA_B | Encoder A: INT4 / PCINT16 | in |
| D3 / A9 (PE5 / PK1) | ENCB_A / ENCB_B | Encoder B: INT5 / PCINT17 | in |
| D18 / A10 (PD3 / PK2) | ENCC_A / ENCC_B | Encoder C: INT3 / PCINT18 | in |
| D19 / A11 (PD2 / PK3) | ENCD_A / ENCD_B | Encoder D: INT2 / PCINT19 | in |
| D22-D25 (PA0-PA3) | Mx_NFAULT | Driver fault, active low, 10 k pull-up | in |
| A1-A4 (PF1-PF4) | Mx_IPROPI | Motor current, 0.81 V per A | analog in |
| D26 (PA4) | DRV_NSLEEP | All drivers awake when high, 100 k pull-down | out |
| A0 (PF0) | VBAT_SENSE | Battery voltage x 22 / 122 | analog in |
| D20 / D21 (PD1 / PD0) | I2C_SDA_5V / I2C_SCL_5V | I2C to IMU and Qwiic through PCA9306 | bidir |
| A12 (PK4) | IMU_INT1_5V | BMI088 accelerometer interrupt (PCINT20) | in |
| A13 (PK5) | IMU_INT3_5V | BMI088 gyroscope interrupt (PCINT21) | in |
| D14 / D15 (PJ1 / PJ0) | UART_TX_5V / UART_RX_5V | Serial3 to the Jetson UART header (3.3 V side) | out / in |
| D27 / D28 (PA5 / PA6) | LED_USER1 / LED_USER2 | Blue user LEDs D10 / D11 | out |
| A5 A6 | IO_A5, IO_A6 | 5 V IO ports J8, J9, analog capable | any |
| D4 D9 D10 D13 D45 | IO_Dx | 5 V IO ports J10, J11, J12, J13, J15; PWM capable | any |
| D47 D43 D42 | IO_Dx | 5 V IO ports J14, J16, J17, digital | any |
| D0 / D1 (PE0 / PE1) | MCU_RXD0 / MCU_TXD0 | Serial0 to the CH340C USB-serial (USB-C J19) through 1 k | in / out |
| D50 D51 D52 (PB3 PB2 PB1) | ISP_MISO / MOSI / SCK | ISP header J7 (free for SPI after programming) | |
| RESET | MCU_RST | Reset button SW1, ISP header, auto-reset from CH340C DTR | |
| VCC, AVCC | MCU_5V, AVCC | From the logic buck through D7 or USB through D12; AVCC through FB1 | power |

Free for later use (not routed on rev B): D16/D17 (Serial2), D29-D41, D48, D49, D53, A7, A14, A15.
Rev B moved three IO ports from A7/A14/A15 to D42/D43/D47: those pins leave the ATmega2560 on the
side facing the header row, which freed routing channels around the MCU.
D0/D1 are now the on-board USB-serial; to talk to the Jetson over USB as today,
plug the Jetson into the board's USB-C port.

## Connectors

| Ref | Connector | Pins |
| --- | --- | --- |
| J1 | XT60 male, battery | 1 VBAT_IN (+), 2 GND |
| J2 | 5.08 mm screw terminal, Jetson power | 1 5 V, 2 GND |
| J3-J6 | JST-XH 6-pin, motors A-D | 1 M- (driver OUT2), 2 GND, 3 enc A, 4 enc B, 5 5 V, 6 M+ (driver OUT1) |
| J7 | 2x3 2.54 mm, AVR ISP | 1 MISO, 2 5 V, 3 SCK, 4 MOSI, 5 RESET, 6 GND |
| J8-J17 | 3-pin 2.54 mm, 5 V IO | 1 GND, 2 5 V, 3 signal |
| J18 | 2x4 2.54 mm, 3.3 V out | odd pins 3.3 V, even pins GND |
| J19 | USB-C (USB 2.0 device) | programming and Serial0 through the CH340C |
| J20 | Qwiic (JST-SH 4-pin) | 1 GND, 2 3.3 V, 3 SDA, 4 SCL |
| J21 | 3-pin 2.54 mm, Jetson UART (3.3 V) | 1 GND, 2 Jetson TX (to MCU RX3), 3 Jetson RX (from MCU TX3) |

Jetson Nano 40-pin header: pin 8 is UART TX, pin 10 is UART RX, pin 6 GND.
Wire J21-2 to Jetson pin 8, J21-3 to pin 10, J21-1 to pin 6.
