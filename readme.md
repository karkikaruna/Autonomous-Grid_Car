# 🤖 Autonomous Grid Navigation Robot

An ESP32-based autonomous robotic car that navigates through a configurable grid using the **A* (A-Star) pathfinding algorithm**. The system combines Python-based path planning and graphical control with ESP32-based motor control through Wi-Fi communication.

The robot calculates an optimal path from a starting position to a destination while avoiding obstacles, then executes the generated movement commands using two DC motors controlled by an L298N motor driver.

---

## Project Overview

The Autonomous Grid Car demonstrates the integration of robotics, embedded systems, wireless communication, and artificial intelligence algorithms.

The project consists of two major components:

- **Python GUI:** Provides an interactive interface for grid configuration, obstacle placement, pathfinding, motor calibration, and robot monitoring.
- **ESP32 Firmware:** Receives movement instructions through UDP communication and controls the DC motors using an L298N motor driver.

The system uses the A* algorithm to determine a valid path between the starting and destination cells. The calculated path is converted into directional commands and transmitted to the ESP32 for execution.

## ✨ Features

### 1. Interactive Graphical User Interface

- Built using Python Tkinter.
- Interactive grid visualization.
- Supports two grid configurations:
  - 4 × 4
  - 12 × 12
- Customizable starting and destination positions.
- Interactive obstacle placement and removal.
- Random and dense maze generation.

### 2. A* Pathfinding Algorithm

- Implements the A* search algorithm.
- Uses Manhattan distance as the heuristic function.
- Finds the shortest path in terms of grid movements.
- Avoids predefined obstacles.
- Converts the calculated path into directional movement commands.

### 3. Manual Robot Control

- Forward movement.
- Backward movement.
- Left rotation.
- Right rotation.
- Emergency stop functionality.

### 4. Motor Speed and Movement Calibration

The GUI provides real-time configuration of motor parameters:

| Parameter | Description |
|---|---|
| Left Motor PWM | Controls the left motor speed |
| Right Motor PWM | Controls the right motor speed |
| Forward/Backward Duration | Controls linear movement duration |
| Left Turn Duration | Controls left rotation duration |
| Right Turn Duration | Controls right rotation duration |
| Step Delay | Configures the delay between movements |
| Cell Size | Defines the estimated physical grid-cell size |

PWM values range from 1 to 255.

### 5. Autonomous Navigation

- Sends calculated paths to the ESP32.
- Executes forward, left, and right movement commands.
- Supports configurable movement durations.
- Includes emergency interruption during execution.
- Reports execution progress back to the GUI.

### 6. Robot Tracking and Visualization

- Displays the robot's estimated position on the grid.
- Visualizes the planned path.
- Tracks the robot's movement trail.
- Displays the current heading.
- Shows execution progress and estimated travel distance.

---

## Hardware Requirements

| Component | Quantity | Purpose |
|---|---:|---|
| ESP32 Development Board | 1 | Main controller and Wi-Fi communication |
| L298N Motor Driver | 1 | Controls DC motor direction and speed |
| DC Geared Motors | 2 | Robot movement |
| Robot Chassis | 1 | Mechanical structure |
| Wheels | 2 | Robot locomotion |
| Battery | 1 | Motor and system power supply |
| Jumper Wires | As required | Electrical connections |

---

## 💻 Software Requirements

| Software / Library | Purpose |
|---|---|
| Python 3 | GUI and pathfinding |
| Tkinter | Graphical user interface |
| Heapq | Priority queue for A* |
| Random | Maze generation |
| Socket | UDP communication |
| Arduino Framework | ESP32 firmware |
| PlatformIO / Arduino IDE | ESP32 development and uploading |

Most Python dependencies are included in the Python standard library.

---

## System Architecture

The project follows a two-way communication architecture between the Python application and ESP32.

**1. Python GUI Layer**

The user interacts with the GUI to configure the grid, select obstacles, calibrate motor parameters, and initiate pathfinding.

**2. Path Planning Layer**

The A* algorithm calculates the shortest available route. The resulting path is converted into directional commands based on the robot's initial heading.

**3. Wireless Communication Layer**

The Python application sends movement instructions to the ESP32 using UDP over Wi-Fi.

**4. Embedded Control Layer**

The ESP32 receives and processes commands, controls motor direction and speed, and executes the movement sequence.

**5. Feedback Layer**

The ESP32 sends execution progress and completion status back to the Python GUI.

---

## Circuit Diagram

The robot uses an ESP32 development board connected to an L298N motor driver, which controls two DC motors.

### ESP32 to L298N Connections

| ESP32 GPIO | L298N Pin | Description |
|---|---|---|
| GPIO 25 | ENA | Left motor speed control (PWM) |
| GPIO 26 | IN1 | Left motor direction |
| GPIO 27 | IN2 | Left motor direction |
| GPIO 14 | ENB | Right motor speed control (PWM) |
| GPIO 32 | IN3 | Right motor direction |
| GPIO 33 | IN4 | Right motor direction |

### L298N to Motors

| L298N Output | Connection |
|---|---|
| OUT1, OUT2 | Left DC Motor |
| OUT3, OUT4 | Right DC Motor |

### Power Connections

- Connect the motor power supply to the L298N motor supply input.
- Connect the ESP32 GND and L298N GND together.
- Power the ESP32 through an appropriate USB or regulated power source.
- Ensure the motor supply voltage is compatible with the motors.

**Note:** The ENA and ENB enable jumpers must be removed when using ESP32 PWM signals to control motor speed through these pins.

### Circuit Diagram Illustration

![Autonomous Grid Car Circuit Diagram](images/circuit_diagram.png)

---

##  GUI Interaction

The Python application provides an interactive interface for configuring the grid, visualizing the A* path, calibrating motor parameters, and controlling autonomous execution.

![Autonomous Grid Car GUI](images/gui_screenshot.png)

---

## Robot

The assembled robot uses an ESP32, an L298N motor driver, and two DC motors for differential-drive movement.

![Autonomous Grid Car Robot](images/robot.jpeg)

---

## ⚙️ Working Principle

### Step 1: Wi-Fi Initialization

The ESP32 operates as a Wi-Fi Access Point (AP).

The default configuration in the firmware is:

| Parameter | Value |
|---|---|
| Wi-Fi Mode | Access Point |
| SSID | Hello |
| Password | 123456789 |
| ESP32 IP Address | 192.168.4.1 |
| UDP Port | 4210 |

The computer running the Python application connects to this Wi-Fi network.

### Step 2: Grid Configuration

The user selects a grid size, defines the starting and destination cells, and places obstacles.

### Step 3: Path Calculation

The A* algorithm calculates a route using the following evaluation function:

**f(n) = g(n) + h(n)**

Where:

- `g(n)` represents the actual movement cost from the starting node to the current node.
- `h(n)` represents the estimated cost from the current node to the destination.
- `f(n)` represents the total estimated cost.

The Manhattan distance is used as the heuristic:

**h(n) = |x₁ - x₂| + |y₁ - y₂|**

Each horizontal or vertical movement has a cost of 1.

### Step 4: Movement Command Generation

The calculated path is converted into directional commands:

| Command | Action |
|---|---|
| F | Move Forward |
| B | Move Backward |
| L | Rotate Left |
| R | Rotate Right |
| STOP | Stop Motors |

The robot initially faces North.

The Python application determines the required rotations and forward movements based on consecutive grid positions.

### Step 5: UDP Communication

The Python application sends commands to the ESP32 using UDP packets.

**Manual movement packet:**

```text
MOVE|direction|leftPWM|rightPWM|duration
```

Example:

```text
MOVE|F|180|180|200
```

**Autonomous navigation packet:**

```text
PATH|leftPWM|rightPWM|forwardMs|leftMs|rightMs|delayMs|commands
```

Example:

```text
PATH|180|180|200|330|330|500|R,F,R,F
```

The ESP32 parses the received packet and executes the corresponding motor operations.

### Step 6: Motor Control

The ESP32 controls the L298N motor driver using:

- GPIO direction signals.
- PWM signals for motor speed.
- Time-based movement durations.

The robot uses differential drive. Both motors move in the same direction for forward and backward movement, while opposite motor directions produce left and right rotations.

### Step 7: Execution Feedback

During autonomous navigation, the ESP32 sends progress messages to the Python application.

The feedback protocol includes:

| Message | Description |
|---|---|
| `PROG|START` | Path execution started |
| `PROG|STEP` | Movement step completed |
| `PROG|END|COMPLETED` | Path completed |
| `PROG|END|STOPPED` | Execution stopped |
| `PROG|END|ABORTED` | Execution aborted |

The GUI uses these messages to update the robot's estimated position and progress visualization.

---


## 🚀 Installation and Setup

### 1. Clone the Repository

```bash
git clone https://github.com/karkikaruna/Autonomous-Grid_Car.git

cd Autonomous-Grid_Car
```

### 2. Install Python and Create a Virtual Environment

Make sure Python is installed.

```

#### Option A: Using Python Virtual Environment (venv)

Create a virtual environment:

```bash
python3 -m venv venv
```

Activate the environment:

**Ubuntu / Linux:**
```bash
source venv/bin/activate
```

**Windows:**
```bash
venv\Scripts\activate
```

#### Option B: Using Conda Environment

Alternatively, you can create a Conda environment:

```bash
conda create -n gridcar python=3.11
```

Activate it:

```bash
conda activate gridcar
```

#### Install Required Dependencies

Upgrade pip:

```bash
python -m pip install --upgrade pip
```

Install Tkinter if it is not already available.

**Ubuntu / Linux:**

```bash
sudo apt update
sudo apt install python3-tk
```

### 3. Configure the ESP32

Open `grid_car.cpp` in PlatformIO or Arduino IDE.

Configure the Wi-Fi credentials:

```cpp
const char* WIFI_SSID = "Hello";
const char* WIFI_PASSWORD = "123456789";
```

Upload the firmware to the ESP32.

### 4. Connect to the ESP32

Connect your computer to the ESP32 Wi-Fi Access Point.

Default credentials:

- **SSID:** Hello
- **Password:** 123456789

### 5. Run the Python GUI

Make sure your virtual environment or Conda environment is activated.

Execute:

```bash
python grid_car.py
```

The graphical interface should now appear.

```


## Project Structure

```text
/
│
├── grid_car.py
├── grid_car.cpp
│
├── images/
│   ├── circuit_diagram.png
│   ├── gui_screenshot.png
│   └── robot.jpeg
│
└── README.md
```

---

## Important Notes and Limitations

- The robot uses time-based movement rather than encoder-based distance measurement.
- Actual movement distance and turning angles depend on motor speed, battery voltage, surface friction, and mechanical alignment.
- Motor PWM and movement durations should be calibrated before autonomous operation.
- The robot's displayed position is estimated from completed commands, not measured using physical localization sensors.
- The current system uses predefined grid obstacles rather than real-time obstacle detection.
- The emergency stop command interrupts ongoing movement and stops the motors.

---
