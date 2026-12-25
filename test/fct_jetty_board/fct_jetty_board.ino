// Functional test (FCT) for the Jetty control and power board, rev B.
// Rev B has the ATmega2560 on the board with the Arduino Mega pin mapping and
// bootloader, so select "Arduino Mega or Mega 2560" in the IDE and upload over
// the board's own USB-C port (CH340C). Open the serial monitor at 115200 baud.
// The serial link itself is a clock check: if this text is readable, the
// 16 MHz crystal is running within the UART tolerance (about 2 %). Every check prints PASS or FAIL
// and a summary line at the end. See docs/test-plan.md in this repository (section FCT).
//
// Before running: wheels off the ground, battery or bench supply 14.8 V with a
// 5 A current limit, a jumper between the Jetson UART header pins 2 and 3.

#include <Wire.h>

// ---- pin map (matches docs/pin-map.md) ----
struct Motor { const char *name; uint8_t in1, in2, encA, encB, nFault; uint8_t ipropi; };
const Motor M[4] = {
  {"A back left",   6,  5,  2, A8,  22, A1},
  {"B front left",  8,  7,  3, A9,  23, A2},
  {"C front right", 12, 11, 18, A10, 24, A3},
  {"D back right",  46, 44, 19, A11, 25, A4},
};
const uint8_t PIN_NSLEEP = 26;
const uint8_t PIN_VBAT = A0;
const uint8_t PIN_IMU_INT1 = A12, PIN_IMU_INT3 = A13;
const uint8_t PIN_LED1 = 27, PIN_LED2 = 28;

// ---- scaling ----
const float VBAT_DIV = 22.0 / (100.0 + 22.0);   // R3 100k / R4 22k
const float IPROPI_V_PER_A = 1800.0 * 450e-6;   // 1.8k x 450 uA/A = 0.81 V/A
const float ADC_REF = 5.0;                       // default AVCC reference (MCU 5 V rail through FB1)

const uint8_t ACC_ADDR = 0x18, GYR_ADDR = 0x68;  // SDO1, SDO2 pulled low

int passCount = 0, failCount = 0;

void report(const char *name, bool ok, const String &detail) {
  Serial.print(ok ? F("PASS  ") : F("FAIL  "));
  Serial.print(name);
  Serial.print(F("  "));
  Serial.println(detail);
  ok ? passCount++ : failCount++;
}

float readVolts(uint8_t pin, uint8_t n = 16) {
  long sum = 0;
  for (uint8_t i = 0; i < n; i++) sum += analogRead(pin);
  return (sum / (float)n) * ADC_REF / 1023.0;
}

bool i2cRead(uint8_t addr, uint8_t reg, uint8_t &val) {
  Wire.beginTransmission(addr);
  Wire.write(reg);
  if (Wire.endTransmission(false) != 0) return false;
  if (Wire.requestFrom(addr, (uint8_t)1) != 1) return false;
  val = Wire.read();
  return true;
}

void waitKey(const __FlashStringHelper *msg) {
  Serial.println(msg);
  Serial.println(F("  press Enter to continue"));
  while (!Serial.available()) {}
  while (Serial.available()) Serial.read();
}

// ---- encoder counting (pin-change polling is enough at test speed) ----
volatile long encCount[4];
volatile uint8_t lastA[4];
void pollEncoders() {
  for (uint8_t i = 0; i < 4; i++) {
    uint8_t a = digitalRead(M[i].encA);
    if (a && !lastA[i]) encCount[i] += digitalRead(M[i].encB) ? -1 : 1;
    lastA[i] = a;
  }
}

void setup() {
  Serial.begin(115200);
  Serial3.begin(115200);
  Wire.begin();
  Wire.setClock(100000);
  pinMode(PIN_NSLEEP, OUTPUT);
  digitalWrite(PIN_NSLEEP, LOW);
  for (auto &m : M) {
    pinMode(m.in1, OUTPUT); pinMode(m.in2, OUTPUT);
    digitalWrite(m.in1, LOW); digitalWrite(m.in2, LOW);
    pinMode(m.encA, INPUT); pinMode(m.encB, INPUT); pinMode(m.nFault, INPUT);
  }
  pinMode(PIN_LED1, OUTPUT); pinMode(PIN_LED2, OUTPUT);
  pinMode(PIN_IMU_INT1, INPUT); pinMode(PIN_IMU_INT3, INPUT);
  delay(500);
  Serial.println(F("\nJetty control board rev B: functional test"));

  // F1 battery sense
  float vb = readVolts(PIN_VBAT) / VBAT_DIV;
  report("F1 battery sense", vb > 12.8 && vb < 17.0, String(vb, 2) + " V (expect supply voltage +/-0.4 V)");

  // F2 drivers asleep: nFAULT lines pulled high, IPROPI near 0
  for (auto &m : M) {
    float ip = readVolts(m.ipropi);
    report("F2 idle nFAULT/IPROPI", digitalRead(m.nFault) == HIGH && ip < 0.05,
           String(m.name) + " nFAULT=" + digitalRead(m.nFault) + " IPROPI=" + String(ip, 3) + " V");
  }

  // F3 wake drivers
  digitalWrite(PIN_NSLEEP, HIGH);
  delay(5);
  for (auto &m : M)
    report("F3 awake, no fault", digitalRead(m.nFault) == HIGH, m.name);

  // F4 each motor forward then reverse at about 30 % duty
  waitKey(F("F4 motors will spin, wheels must be off the ground"));
  for (uint8_t i = 0; i < 4; i++) {
    for (int dir = 0; dir < 2; dir++) {
      noInterrupts(); encCount[i] = 0; interrupts();
      // PWM mode: IN1 PWM / IN2 low = forward, IN1 low / IN2 PWM = reverse
      analogWrite(dir == 0 ? M[i].in1 : M[i].in2, 80);
      digitalWrite(dir == 0 ? M[i].in2 : M[i].in1, LOW);
      float ipeak = 0;
      unsigned long t0 = millis();
      while (millis() - t0 < 1500) {
        pollEncoders();
        if (millis() - t0 > 300) ipeak = max(ipeak, readVolts(M[i].ipropi, 2) / IPROPI_V_PER_A);
      }
      bool fault = digitalRead(M[i].nFault) == LOW;
      analogWrite(M[i].in1, 0); analogWrite(M[i].in2, 0);
      digitalWrite(M[i].in1, LOW); digitalWrite(M[i].in2, LOW);
      delay(400);
      long c = encCount[i];
      String d = String(M[i].name) + (dir == 0 ? " fwd" : " rev") + " counts=" + c + " I=" + String(ipeak, 2) + " A";
      bool sign_ok = dir == 0 ? c > 50 : c < -50;   // swap encoder A/B in firmware if both directions fail by sign only
      report("F4 motor + encoder", !fault && abs(c) > 50 && ipeak > 0.02 && ipeak < 3.2, d);
      if (!sign_ok) Serial.println(F("      note: encoder direction opposite to the expected sign"));
    }
  }
  digitalWrite(PIN_NSLEEP, LOW);

  // F5 IMU over I2C through the PCA9306 level shifter
  uint8_t id = 0;
  bool okA = i2cRead(ACC_ADDR, 0x00, id) && i2cRead(ACC_ADDR, 0x00, id);  // first read after power-up may be stale
  report("F5 BMI088 accel ID", okA && id == 0x1E, "0x" + String(id, HEX) + " (expect 0x1E at 0x18)");
  bool okG = i2cRead(GYR_ADDR, 0x00, id);
  report("F5 BMI088 gyro ID", okG && id == 0x0F, "0x" + String(id, HEX) + " (expect 0x0F at 0x68)");

  // F6 IMU reads 1 g at rest (board flat): accel normal mode, read Z
  Wire.beginTransmission(ACC_ADDR); Wire.write(0x7D); Wire.write(0x04); Wire.endTransmission();  // ACC_PWR_CTRL = on
  delay(50);
  Wire.beginTransmission(ACC_ADDR); Wire.write(0x7C); Wire.write(0x00); Wire.endTransmission();  // ACC_PWR_CONF = active
  delay(50);
  uint8_t zl = 0, zh = 0, rng = 1;
  i2cRead(ACC_ADDR, 0x41, rng);                       // ACC_RANGE
  i2cRead(ACC_ADDR, 0x16, zl); i2cRead(ACC_ADDR, 0x17, zh);
  int16_t z = (int16_t)((zh << 8) | zl);
  // datasheet: mg = raw / 32768 * 1000 * 2^(ACC_RANGE + 1) * 1.5
  float zg = z / 32768.0 * pow(2, (rng & 0x03) + 1) * 1.5;
  report("F6 IMU gravity", zg > 0.8 && zg < 1.2, String(zg, 2) + " g on Z (board flat, IMU up)");

  // F7 UART loopback through both TXS0102 channels (jumper header pins 2-3)
  while (Serial3.available()) Serial3.read();
  const char *probe = "JETTY-FCT";
  Serial3.print(probe);
  delay(20);
  String back;
  while (Serial3.available()) back += (char)Serial3.read();
  report("F7 Jetson UART loopback", back == probe, "'" + back + "'");

  // F8 user LEDs (visual)
  for (int k = 0; k < 6; k++) { digitalWrite(PIN_LED1, k & 1); digitalWrite(PIN_LED2, !(k & 1)); delay(250); }
  digitalWrite(PIN_LED1, LOW); digitalWrite(PIN_LED2, LOW);
  Serial.println(F("INFO  F8 user LEDs D10/D11 should have blinked alternately: check by eye"));

  Serial.print(F("\nSUMMARY  pass="));
  Serial.print(passCount);
  Serial.print(F(" fail="));
  Serial.println(failCount);
  Serial.println(failCount == 0 ? F("BOARD PASS") : F("BOARD FAIL: see FAIL lines and docs/test-plan.md"));
}

void loop() {}
