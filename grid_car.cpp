#include <Arduino.h>
#include <WiFi.h>
#include <WiFiUdp.h>
#include "esp_arduino_version.h"

const char* WIFI_SSID = "Hello";
const char* WIFI_PASSWORD = "123456789";

const int UDP_PORT = 4210;

WiFiUDP udp;

//left motor
const int ENA = 25;
const int IN1 = 26;
const int IN2 = 27;

// Right motor
const int ENB = 14;
const int IN3 = 32;
const int IN4 = 33;


const int PWM_FREQ = 1000;
const int PWM_RESOLUTION = 8;

const int PWM_CHANNEL_A = 0;
const int PWM_CHANNEL_B = 1;

int leftMotorSpeed = 0;
int rightMotorSpeed = 0;

unsigned long CELL_FORWARD_MS = 0;
unsigned long LEFT_TURN_MS = 0;
unsigned long RIGHT_TURN_MS = 0;
unsigned long COMMAND_DELAY_MS = 0;

// EMERGENCY STOP

bool emergencyStopRequested = false;

// PROGRESS REPORTING BACK TO THE GUI

IPAddress clientIP;
uint16_t clientPort = 0;
bool clientKnown = false;

void sendProgress(const String& msg) {

    if (!clientKnown) {
        return;
    }

    udp.beginPacket(clientIP, clientPort);
    udp.print(msg);
    udp.endPacket();
}




void setupPWM() {

#if ESP_ARDUINO_VERSION_MAJOR >= 3

    ledcAttach(ENA, PWM_FREQ, PWM_RESOLUTION);
    ledcAttach(ENB, PWM_FREQ, PWM_RESOLUTION);

#else

    ledcSetup(PWM_CHANNEL_A, PWM_FREQ, PWM_RESOLUTION);
    ledcSetup(PWM_CHANNEL_B, PWM_FREQ, PWM_RESOLUTION);

    ledcAttachPin(ENA, PWM_CHANNEL_A);
    ledcAttachPin(ENB, PWM_CHANNEL_B);

#endif
}

void setPWM(int pin, int channel, int speed) {

    speed = constrain(speed, 0, 255);

#if ESP_ARDUINO_VERSION_MAJOR >= 3
    ledcWrite(pin, speed);
#else
    ledcWrite(channel, speed);
#endif
}

// MOTORS
// direction: 1 = forward, -1 = backward, 0 = stopped


void leftMotor(int direction) {

    if (direction == 1) {
        digitalWrite(IN1, LOW);
        digitalWrite(IN2, HIGH);
    }
    else if (direction == -1) {
        digitalWrite(IN1, HIGH);
        digitalWrite(IN2, LOW);
    }
    else {
        digitalWrite(IN1, LOW);
        digitalWrite(IN2, LOW);
    }

    int pwm = (direction == 0) ? 0 : leftMotorSpeed;

    Serial.printf("L dir=%d pwm=%d\n", direction, pwm);

    setPWM(ENA, PWM_CHANNEL_A, pwm);
}

void rightMotor(int direction) {

    if (direction == 1) {
        digitalWrite(IN3, HIGH);
        digitalWrite(IN4, LOW);
    }
    else if (direction == -1) {
        digitalWrite(IN3, LOW);
        digitalWrite(IN4, HIGH);
    }
    else {
        digitalWrite(IN3, LOW);
        digitalWrite(IN4, LOW);
    }

    int pwm = (direction == 0) ? 0 : rightMotorSpeed;

    Serial.printf("R dir=%d pwm=%d\n", direction, pwm);

    setPWM(ENB, PWM_CHANNEL_B, pwm);
}

void moveForward() {
    leftMotor(1);
    rightMotor(1);
}

void moveBackward() {
    leftMotor(-1);
    rightMotor(-1);
}


void turnLeft() {
    leftMotor(-1);
    rightMotor(1);
}

void turnRight() {
    leftMotor(1);
    rightMotor(-1);
}

void stopMotors() {
    leftMotor(0);
    rightMotor(0);
}

bool checkEmergencyStop() {

    int packetSize = udp.parsePacket();

    if (packetSize <= 0) {
        return false;
    }

    char packet[64];

    int len = udp.read(packet, sizeof(packet) - 1);

    if (len <= 0) {
        return false;
    }

    packet[len] = '\0';

    String command = String(packet);
    command.trim();

    if (command == "STOP" || command == "S") {

        emergencyStopRequested = true;
        stopMotors();

        Serial.println("!!! EMERGENCY STOP !!!");

        return true;
    }

    Serial.println("Ignored while moving: " + command);

    return false;
}

bool safeDelay(unsigned long duration) {

    unsigned long startTime = millis();

    while (millis() - startTime < duration) {

        if (checkEmergencyStop()) {
            stopMotors();
            return false;
        }

        delay(1);
    }

    return true;
}


bool moveForTime(char direction, unsigned long duration) {

    if (emergencyStopRequested) {
        stopMotors();
        return false;
    }

    switch (direction) {

        case 'F': moveForward();  break;
        case 'B': moveBackward(); break;
        case 'L': turnLeft();     break;
        case 'R': turnRight();    break;

        default:
            stopMotors();
            Serial.println("INVALID MOVEMENT");
            return false;
    }

    unsigned long startTime = millis();

    while (millis() - startTime < duration) {

        if (checkEmergencyStop()) {
            stopMotors();
            return false;
        }

        delay(1);
    }

    stopMotors();

    return true;
}


bool executeCommand(char command) {

    switch (command) {

        case 'F':
            Serial.println("FORWARD");
            return moveForTime('F', CELL_FORWARD_MS);

        case 'B':
            Serial.println("BACKWARD");
            return moveForTime('B', CELL_FORWARD_MS);

        case 'L':
            Serial.println("SPIN LEFT");
            return moveForTime('L', LEFT_TURN_MS);

        case 'R':
            Serial.println("SPIN RIGHT");
            return moveForTime('R', RIGHT_TURN_MS);

        default:
            stopMotors();
            Serial.println("INVALID COMMAND");
            return false;
    }
}


void processManualCommand(String data) {

    int first  = data.indexOf('|');
    int second = data.indexOf('|', first + 1);
    int third  = data.indexOf('|', second + 1);
    int fourth = data.indexOf('|', third + 1);

    if (first < 0 || second < 0 || third < 0 || fourth < 0) {
        Serial.println("INVALID MANUAL PACKET");
        stopMotors();
        return;
    }

    String directionText = data.substring(first + 1, second);
    directionText.trim();

    int receivedLeftSpeed  = data.substring(second + 1, third).toInt();
    int receivedRightSpeed = data.substring(third + 1, fourth).toInt();
    unsigned long duration = data.substring(fourth + 1).toInt();

    if (
        directionText.length() != 1 ||
        receivedLeftSpeed < 1 || receivedLeftSpeed > 255 ||
        receivedRightSpeed < 1 || receivedRightSpeed > 255 ||
        duration < 1 || duration > 30000
    ) {
        Serial.println("INVALID MANUAL SETTINGS");
        stopMotors();
        return;
    }

    char direction = directionText.charAt(0);

    if (direction != 'F' && direction != 'B' &&
        direction != 'L' && direction != 'R') {
        Serial.println("INVALID DIRECTION");
        stopMotors();
        return;
    }

    leftMotorSpeed = receivedLeftSpeed;
    rightMotorSpeed = receivedRightSpeed;

    emergencyStopRequested = false;

    Serial.println();
    Serial.println("MANUAL MOTOR TEST");


    Serial.print("Left PWM: ");
    Serial.println(leftMotorSpeed);

    Serial.print("Right PWM: ");
    Serial.println(rightMotorSpeed);

    Serial.print("Direction: ");
    Serial.println(direction);

    Serial.print("Duration: ");
    Serial.println(duration);

    bool completed = moveForTime(direction, duration);

    stopMotors();

    Serial.println(completed ? "MOVEMENT COMPLETED" : "MOVEMENT STOPPED");
}


void processPath(String data) {

    int sep[7];
    int from = 0;

    for (int i = 0; i < 7; i++) {
        sep[i] = data.indexOf('|', from);

        if (sep[i] < 0) {
            Serial.println("INVALID PATH FORMAT");
            stopMotors();
            return;
        }

        from = sep[i] + 1;
    }

    int receivedLeftSpeed  = data.substring(sep[0] + 1, sep[1]).toInt();
    int receivedRightSpeed = data.substring(sep[1] + 1, sep[2]).toInt();

    unsigned long receivedForwardTime = data.substring(sep[2] + 1, sep[3]).toInt();
    unsigned long receivedLeftTime    = data.substring(sep[3] + 1, sep[4]).toInt();
    unsigned long receivedRightTime   = data.substring(sep[4] + 1, sep[5]).toInt();
    unsigned long receivedDelay       = data.substring(sep[5] + 1, sep[6]).toInt();

    String commands = data.substring(sep[6] + 1);
    commands.trim();

    if (
        receivedLeftSpeed < 1 || receivedLeftSpeed > 255 ||
        receivedRightSpeed < 1 || receivedRightSpeed > 255 ||
        receivedForwardTime < 1 || receivedForwardTime > 30000 ||
        receivedLeftTime < 1 || receivedLeftTime > 30000 ||
        receivedRightTime < 1 || receivedRightTime > 30000 ||
        receivedDelay > 30000 ||
        commands.length() == 0
    ) {
        Serial.println("INVALID PATH SETTINGS");
        stopMotors();
        return;
    }

   

    for (int i = 0; i < (int)commands.length(); i++) {

        char c = commands.charAt(i);

        if (c != 'F' && c != 'B' && c != 'L' && c != 'R' && c != ',') {
            Serial.println("INVALID PATH COMMAND");
            stopMotors();
            return;
        }

        if (c == ',' && (i == 0 || i == (int)commands.length() - 1)) {
            Serial.println("INVALID PATH SEPARATOR");
            stopMotors();
            return;
        }

        if (c == ',' && commands.charAt(i - 1) == ',') {
            Serial.println("EMPTY PATH COMMAND");
            stopMotors();
            return;
        }
    }


    leftMotorSpeed = receivedLeftSpeed;
    rightMotorSpeed = receivedRightSpeed;

    CELL_FORWARD_MS = receivedForwardTime;
    LEFT_TURN_MS = receivedLeftTime;
    RIGHT_TURN_MS = receivedRightTime;
    COMMAND_DELAY_MS = receivedDelay;

    emergencyStopRequested = false;

    Serial.println();
    Serial.println("GRID PATH EXECUTION STARTED");
   

    Serial.print("Left PWM: ");
    Serial.println(leftMotorSpeed);

    Serial.print("Right PWM: ");
    Serial.println(rightMotorSpeed);

    Serial.print("Forward ms: ");
    Serial.println(CELL_FORWARD_MS);

    Serial.print("Left turn ms: ");
    Serial.println(LEFT_TURN_MS);

    Serial.print("Right turn ms: ");
    Serial.println(RIGHT_TURN_MS);

    Serial.print("Step delay ms: ");
    Serial.println(COMMAND_DELAY_MS);

    Serial.print("Path: ");
    Serial.println(commands);

    // Count total steps for progress reporting.

    int total = 1;

    for (int i = 0; i < (int)commands.length(); i++) {
        if (commands.charAt(i) == ',') {
            total++;
        }
    }

    sendProgress("PROG|START|" + String(total));

    int start = 0;
    int step = 1;

    while (start < (int)commands.length()) {

        if (emergencyStopRequested) {
            stopMotors();
            Serial.println("PATH ABORTED");
            sendProgress("PROG|END|ABORTED");
            return;
        }

        int comma = commands.indexOf(',', start);

        if (comma == -1) {
            comma = commands.length();
        }

        String token = commands.substring(start, comma);
        token.trim();

        if (token.length() != 1) {
            stopMotors();
            Serial.println("INVALID PATH TOKEN");
            sendProgress("PROG|END|ERROR");
            return;
        }

        char command = token.charAt(0);

        Serial.print("Step ");
        Serial.print(step);
        Serial.print(": ");
        Serial.println(command);

        if (!executeCommand(command)) {
            stopMotors();
            Serial.println("PATH STOPPED");
            sendProgress("PROG|END|STOPPED");
            return;
        }

        
        sendProgress(
            "PROG|STEP|" + String(step) + "|" +
            String(total) + "|" + String(command)
        );

        step++;

        if (!safeDelay(COMMAND_DELAY_MS)) {
            stopMotors();
            Serial.println("PATH ABORTED");
            sendProgress("PROG|END|ABORTED");
            return;
        }

        start = comma + 1;
    }

    stopMotors();

    Serial.println();
    
    Serial.println("PATH COMPLETED");
    

    sendProgress("PROG|END|COMPLETED");
}


void setup() {

    Serial.begin(115200);

    Serial.println();
    Serial.println("Grid based robo");
    Serial.println(__DATE__ " " __TIME__);

    pinMode(ENA, OUTPUT);
    pinMode(ENB, OUTPUT);

    pinMode(IN1, OUTPUT);
    pinMode(IN2, OUTPUT);

    pinMode(IN3, OUTPUT);
    pinMode(IN4, OUTPUT);

    setupPWM();

    stopMotors();

    WiFi.mode(WIFI_AP);

    bool wifiStarted = WiFi.softAP(WIFI_SSID, WIFI_PASSWORD);

    Serial.println();
    Serial.println("ESP32 GRID ROBOT CONTROLLER");

    Serial.println(wifiStarted ? "WiFi Started Successfully" : "WiFi Startup Failed");

    Serial.print("WiFi Name: ");
    Serial.println(WIFI_SSID);

    Serial.print("IP Address: ");
    Serial.println(WiFi.softAPIP());

    udp.begin(UDP_PORT);

    Serial.print("UDP Port: ");
    Serial.println(UDP_PORT);

    Serial.println("Waiting for Python commands...");
}


void loop() {

    int packetSize = udp.parsePacket();

    if (packetSize <= 0) {
        return;
    }

   
    clientIP = udp.remoteIP();
    clientPort = udp.remotePort();
    clientKnown = true;

    char incomingPacket[1500];

    int len = udp.read(incomingPacket, sizeof(incomingPacket) - 1);

    if (len <= 0) {
        return;
    }

    incomingPacket[len] = '\0';

    String data = String(incomingPacket);
    data.trim();

    Serial.println();
    Serial.print("Received: ");
    Serial.println(data);

    if (data == "STOP" || data == "S") {

        emergencyStopRequested = true;
        stopMotors();

        Serial.println("ROBOT STOPPED");
    }
    else if (data.startsWith("MOVE|")) {
        processManualCommand(data);
    }
    else if (data.startsWith("PATH|")) {
        processPath(data);
    }
    else {
        Serial.println("UNKNOWN COMMAND");
        stopMotors();
    }
}

//platformio.ini


// [env:esp32doit-devkit-v1]
// platform = espressif32
// board = esp32doit-devkit-v1
// framework = arduino
// monitor_speed=115200
// upload_speed=115200

