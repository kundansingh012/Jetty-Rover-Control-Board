# Arduino Mega 2560 pin map

Motor and encoder pins match the current rover firmware
(`arduino/rover_arduino/rover_arduino.ino`). New on this board: encoder
channel B, driver fault and current-sense lines, driver sleep, IMU, Jetson UART.

| Mega pin | Net | Function | Direction |
| --- | --- | --- | --- |
| D6 / D5 | MA_IN1 / MA_IN2 | Motor A (back left) PWM | out |
| D8 / D7 | MB_IN1 / MB_IN2 | Motor B (front left) PWM | out |
| D12 / D11 | MC_IN1 / MC_IN2 | Motor C (front right) PWM | out |
| D46 / D44 | MD_IN1 / MD_IN2 | Motor D (back right) PWM | out |
| D2 / A8 | ENCA_A / ENCA_B | Encoder A: INT4 / PCINT16 | in |
| D3 / A9 | ENCB_A / ENCB_B | Encoder B: INT5 / PCINT17 | in |
| D18 / A10 | ENCC_A / ENCC_B | Encoder C: INT3 / PCINT18 | in |
| D19 / A11 | ENCD_A / ENCD_B | Encoder D: INT2 / PCINT19 | in |
| D22 D23 D24 D25 | Mx_NFAULT | Driver fault, active low, 10 k pull-up | in |
| A1 A2 A3 A4 | Mx_IPROPI | Motor current, 0.81 V per A | analog in |
| D26 | DRV_NSLEEP | All drivers awake when high, 100 k pull-down | out |
| A0 | VBAT_SENSE | Battery voltage x 22 / 122 | analog in |
| D20 / D21 | I2C_SDA_5V / I2C_SCL_5V | I2C to IMU and Qwiic through PCA9306 | bidir |
| A12 | IMU_INT1_5V | BMI088 accelerometer interrupt (PCINT20) | in |
| A13 | IMU_INT3_5V | BMI088 gyroscope interrupt (PCINT21) | in |
| D14 / D15 | UART_TX_5V / UART_RX_5V | Serial3 to the Jetson UART header (3.3 V side) | out / in |
| D27 / D28 | LED_USER1 / LED_USER2 | Blue user LEDs D9 / D10 | out |
| D4 D9 D10 D13 D45 | IO_Dx | 5 V IO ports J7-J11, PWM capable | any |
| A5 A6 A7 A14 A15 | IO_Ax | 5 V IO ports J12-J16, analog capable | any |
| RESET | MEGA_RST | Reset button SW1 (the Mega's own button is covered) | |
| 5V (all) | MEGA_5V | Powered from the logic buck through D7 | power |

Free for later use: D0/D1 (USB serial to the Jetson, as today), D16/D17
(Serial2), D29-D43, D47-D53, ICSP.

## Connectors

| Ref | Connector | Pins |
| --- | --- | --- |
| J1 | XT60 male, battery | 1 VBAT_IN (+), 2 GND |
| J2 | 5.08 mm screw terminal, Jetson power | 1 5 V, 2 GND |
| J3-J6 | JST-XH 6-pin, motors A-D | 1 M+, 2 GND, 3 enc A, 4 enc B, 5 5 V, 6 M- |
| J7-J16 | 3-pin 2.54 mm, 5 V IO | 1 GND, 2 5 V, 3 signal |
| J17 | 2x4 2.54 mm, 3.3 V out | odd pins 3.3 V, even pins GND |
| J18 | Qwiic (JST-SH 4-pin) | 1 GND, 2 3.3 V, 3 SDA, 4 SCL |
| J19 | 3-pin 2.54 mm, Jetson UART (3.3 V) | 1 GND, 2 Jetson TX (to Mega RX3), 3 Jetson RX (from Mega TX3) |

Jetson Nano 40-pin header: pin 8 is UART TX, pin 10 is UART RX, pin 6 GND.
Wire J19-2 to Jetson pin 8, J19-3 to pin 10, J19-1 to pin 6.
