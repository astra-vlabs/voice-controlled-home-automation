### Pin assignments

| Component                     | Arduino Nano Pin |
| ----------------------------- | ---------------- |
| SG90 Servo (signal)           | **D9**           |
| Fan control (via 2N3904)      | **D8**           |
| LED (+ through 220Ω resistor) | **D7**           |

### Complete wiring

#### SG90 Servo

* Brown → GND
* Red → 5V
* Orange → D9

#### 5V Fan (using 2N3904)

* Fan Red → 5V
* Fan Black → Collector (C)
* Emitter (E) → GND
* Base (B) → **1 kΩ resistor** → D8

#### LED

* D7 → **220 Ω resistor** → LED Anode (+, long leg)
* LED Cathode (−, short leg) → GND

### Running code

```cpp
#include <Servo.h>

// ---- Pin Definitions ----
const int lightPin = 7;
const int fanPin = 8;
const int servoPin = 9;

Servo doorServo;

// ---- State tracking ----
bool lightState = false;
bool fanState = false;
bool doorOpen = false;

void setup() {
  Serial.begin(9600);

  pinMode(lightPin, OUTPUT);
  pinMode(fanPin, OUTPUT);

  doorServo.attach(servoPin);
  doorServo.write(0);   // start closed

  digitalWrite(lightPin, LOW);
  digitalWrite(fanPin, LOW);

  Serial.println("Smart Home Ready.");
  Serial.println("Commands: LIGHT_ON, LIGHT_OFF, FAN_ON, FAN_OFF, DOOR_OPEN, DOOR_CLOSE");
}

void loop() {
  if (Serial.available()) {
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();

    if (cmd == "LIGHT_ON") {
      digitalWrite(lightPin, HIGH);
      lightState = true;
      Serial.println("Light ON");
    }
    else if (cmd == "LIGHT_OFF") {
      digitalWrite(lightPin, LOW);
      lightState = false;
      Serial.println("Light OFF");
    }
    else if (cmd == "FAN_ON") {
      digitalWrite(fanPin, HIGH);
      fanState = true;
      Serial.println("Fan ON");
    }
    else if (cmd == "FAN_OFF") {
      digitalWrite(fanPin, LOW);
      fanState = false;
      Serial.println("Fan OFF");
    }
    else if (cmd == "DOOR_OPEN") {
      doorServo.write(180);
      doorOpen = true;
      Serial.println("Door OPEN");
    }
    else if (cmd == "DOOR_CLOSE") {
      doorServo.write(0);
      doorOpen = false;
      Serial.println("Door CLOSED");
    }
    else {
      Serial.println("Unknown command");
    }
  }
}
```

### Summary

```
D9 → Servo signal
D8 → 1kΩ → Base of 2N3904
D7 → 220Ω → LED (+)

5V → Servo Red
5V → Fan Red

GND → Servo Brown
GND → 2N3904 Emitter
GND → LED (-)
```

