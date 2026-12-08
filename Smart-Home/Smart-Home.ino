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



// void setup() {
//   pinMode(7, OUTPUT);
// }

// void loop() {
//   digitalWrite(7, HIGH); // LED ON
//   delay(1000);

//   digitalWrite(7, LOW);  // LED OFF
//   delay(1000);
// }


// const int fanPin = 8;

// void setup() {
//   pinMode(fanPin, OUTPUT);
// }

// void loop() {
//   digitalWrite(fanPin, HIGH); // Apply 5V to D8
// }

// #include <Servo.h>

// Servo myServo;

// void setup() {
//   myServo.attach(9);   // Signal pin
// }

// void loop() {
//   myServo.write(0);    // Move to 0°
//   delay(1000);

//   myServo.write(90);   // Move to 90°
//   delay(1000);

//   myServo.write(180);  // Move to 180°
//   delay(1000);
// }


// // #include <Servo.h>

// // Servo servo;

// // const int servoPin = 9;
// // const int fanPin = 3;
// // const int ledPin = 2;

// // void setup() {
// //   servo.attach(servoPin);
// //   pinMode(fanPin, OUTPUT);
// //   pinMode(ledPin, OUTPUT);
// // }

// // void loop() {
// //   // ON
// //   servo.write(90);
// //   digitalWrite(fanPin, HIGH);
// //   digitalWrite(ledPin, HIGH);
// //   delay(3000);

// //   // OFF
// //   servo.write(0);
// //   digitalWrite(fanPin, LOW);
// //   digitalWrite(ledPin, LOW);
// //   delay(3000);
// // }


// // // #include <SoftwareSerial.h>

// // // SoftwareSerial Bluetooth(2, 3); 
// // // // RX, TX

// // // void setup() {
// // //   Serial.begin(9600);
// // //   Bluetooth.begin(9600);

// // //   Serial.println("HC-05 Ready");
// // // }

// // // void loop() {

// // //   if (Bluetooth.available()) {
// // //     char data = Bluetooth.read();
// // //     Serial.println(data);
// // //   }

// // //   if (Serial.available()) {
// // //     char data = Serial.read();
// // //     Bluetooth.write(data);
// // //   }
// // // }