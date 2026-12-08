#include <ESP32Servo.h>

// ----------------------------
// Pin Definitions
// ----------------------------
const int lightRelay = 21;   // Relay IN2
const int fanRelay   = 18;   // Relay IN1
const int servoPin   = 23;

// ----------------------------
// Servo
// ----------------------------
Servo doorServo;

// ----------------------------
// States
// ----------------------------
bool lightState = false;
bool fanState = false;
bool doorOpen = false;

void setup() {

  Serial.begin(115200);

  pinMode(lightRelay, OUTPUT);
  pinMode(fanRelay, OUTPUT);

  // Relay OFF (Most relay modules are Active LOW)
  digitalWrite(lightRelay, HIGH);
  digitalWrite(fanRelay, HIGH);

  doorServo.setPeriodHertz(50);
  doorServo.attach(servoPin, 500, 2400);

  // Door closed
  doorServo.write(0);

  Serial.println();
  Serial.println("=================================");
  Serial.println(" Smart Home Ready");
  Serial.println("=================================");
  Serial.println("Commands:");
  Serial.println("LIGHT_ON");
  Serial.println("LIGHT_OFF");
  Serial.println("FAN_ON");
  Serial.println("FAN_OFF");
  Serial.println("DOOR_OPEN");
  Serial.println("DOOR_CLOSE");
  Serial.println("STATUS");
  Serial.println("=================================");
}

void loop() {

  if (!Serial.available())
    return;

  String cmd = Serial.readStringUntil('\n');
  cmd.trim();
  cmd.toUpperCase();

  // ----------------------------
  // LIGHT
  // ----------------------------

  if (cmd == "LIGHT_ON") {

    digitalWrite(lightRelay, LOW);      // Relay ON
    lightState = true;

    Serial.println("Light ON");
  }

  else if (cmd == "LIGHT_OFF") {

    digitalWrite(lightRelay, HIGH);     // Relay OFF
    lightState = false;

    Serial.println("Light OFF");
  }

  // ----------------------------
  // FAN
  // ----------------------------

  else if (cmd == "FAN_ON") {

    digitalWrite(fanRelay, LOW);        // Relay ON
    fanState = true;

    Serial.println("Fan ON");
  }

  else if (cmd == "FAN_OFF") {

    digitalWrite(fanRelay, HIGH);       // Relay OFF
    fanState = false;

    Serial.println("Fan OFF");
  }

  // ----------------------------
  // DOOR
  // ----------------------------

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

  // ----------------------------
  // STATUS
  // ----------------------------

  else if (cmd == "STATUS") {

    Serial.println("----------- STATUS -----------");

    Serial.print("Light : ");
    Serial.println(lightState ? "ON" : "OFF");

    Serial.print("Fan   : ");
    Serial.println(fanState ? "ON" : "OFF");

    Serial.print("Door  : ");
    Serial.println(doorOpen ? "OPEN" : "CLOSED");

    Serial.println("------------------------------");
  }

  else {

    Serial.println("Unknown Command");

  }

}