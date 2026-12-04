import tkinter as tk
from tkinter import messagebox, ttk
import heapq
import random
import socket


# CONFIGURATION

GRID_CONFIGS = {
    "4 x 4": {"rows": 4, "cols": 4, "start": (3, 0), "goal": (0, 3)},
    "12 x 12": {"rows": 12, "cols": 12, "start": (10, 1), "goal": (1, 10)},
}

ESP32_IP = "192.168.4.1"
UDP_PORT = 4210
LEFT_MOTOR_SPEED = 180
RIGHT_MOTOR_SPEED = 180

CELL_FORWARD_MS = 200
LEFT_TURN_MS = 330      
RIGHT_TURN_MS = 330
COMMAND_DELAY_MS = 500
CELL_SIZE_CM = 20


START_HEADING = 0



COLOR_EMPTY = "#FFFFFF"
COLOR_OBSTACLE = "#334155"
COLOR_PATH = "#86EFAC"
COLOR_PATH_LINE = "#16A34A"
COLOR_START = "#3B82F6"
COLOR_GOAL = "#F59E0B"
COLOR_GRID = "#CBD5E1"
COLOR_ROBOT = "#EF4444"

BG_COLOR = "#F1F5F9"
PANEL_COLOR = "#FFFFFF"
HEADER_COLOR = "#0F172A"
PRIMARY_COLOR = "#2563EB"
PRIMARY_DARK = "#1D4ED8"
SUCCESS_COLOR = "#16A34A"
SUCCESS_DARK = "#15803D"
DANGER_COLOR = "#DC2626"
TEXT_COLOR = "#1E293B"
SECONDARY_TEXT = "#64748B"
BORDER_COLOR = "#E2E8F0"
BTN_LIGHT = "#EFF6FF"
BTN_LIGHT_ACTIVE = "#DBEAFE"

FONT = "Segoe UI"

# UDP 


udp_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
udp_socket.bind(("", 0))
udp_socket.setblocking(False)


def send_udp(message):
    try:
        udp_socket.sendto(message.encode("utf-8"), (ESP32_IP, UDP_PORT))
        return True
    except OSError as error:
        messagebox.showerror("UDP Error", str(error))
        return False


# =====================================================
# GRID DATA
# =====================================================

current_grid = "12 x 12"

ROWS = GRID_CONFIGS[current_grid]["rows"]
COLS = GRID_CONFIGS[current_grid]["cols"]

# Cell size and offsets are computed from the available canvas space.
CELL_SIZE = 40
OFFSET_X = 0
OFFSET_Y = 0

current_start = GRID_CONFIGS[current_grid]["start"]
current_goal = GRID_CONFIGS[current_grid]["goal"]

obstacles = set()
calculated_path = []

selection_mode = "obstacle"
mode_buttons = {}

# =====================================================
# ROBOT TRACKING
# =====================================================

HEADING_NAMES = ["North", "East", "South", "West"]
HEADING_DIRS = [(-1, 0), (0, 1), (1, 0), (0, -1)]

robot_pos = None
robot_heading = START_HEADING
trail = []
run_states = []
run_total = 0
run_done = 0


def simulate_commands(start, commands):
    """Expected (position, heading) after each command. Index 0 = start."""
    pos, heading = start, START_HEADING
    states = [(pos, heading)]

    for c in commands:
        if c == "R":
            heading = (heading + 1) % 4
        elif c == "L":
            heading = (heading - 1) % 4
        elif c in ("F", "B"):
            dr, dc = HEADING_DIRS[heading]
            if c == "B":
                dr, dc = -dr, -dc
            pos = (pos[0] + dr, pos[1] + dc)
        states.append((pos, heading))

    return states


def reset_tracking():
    global robot_pos, robot_heading, trail, run_states, run_total, run_done
    robot_pos = None
    robot_heading = START_HEADING
    trail = []
    run_states = []
    run_total = 0
    run_done = 0
    progress_bar["value"] = 0
    progress_label.config(text="Robot not running")


def refresh_progress(status="Running"):
    progress_bar["value"] = (100 * run_done / run_total) if run_total else 0

    cells = sum(
        1 for i in range(1, run_done + 1)
        if run_states[i][0] != run_states[i - 1][0]
    )

    try:
        cm = float(cell_cm_var.get())
    except ValueError:
        cm = 0

    progress_label.config(
        text=f"{status}  |  Step {run_done}/{run_total}  |  "
             f"Cell {robot_pos}  |  Facing {HEADING_NAMES[robot_heading]}  |  "
             f"Travelled {cells} cells ({cells * cm:.0f} cm)"
    )


def start_tracking(commands):
    global robot_pos, robot_heading, trail, run_states, run_total, run_done
    run_states = simulate_commands(current_start, commands)
    run_total = len(commands)
    run_done = 0
    robot_pos = current_start
    robot_heading = START_HEADING
    trail = [current_start]
    refresh_progress("Sent")
    redraw_grid()


def handle_esp_message(msg):
    global robot_pos, robot_heading, run_done

    parts = msg.strip().split("|")

    if len(parts) < 2 or parts[0] != "PROG" or not run_states:
        return

    try:
        if parts[1] == "START":
            refresh_progress("Started")

        elif parts[1] == "STEP":
            n = int(parts[2])
            if 0 < n < len(run_states):
                run_done = n
                robot_pos, robot_heading = run_states[n]
                if not trail or trail[-1] != robot_pos:
                    trail.append(robot_pos)
                refresh_progress("Running")
                redraw_grid()

        elif parts[1] == "END":
            result = parts[2] if len(parts) > 2 else "ERROR"
            status = {
                "COMPLETED": "Completed",
                "STOPPED": "Stopped",
                "ABORTED": "Aborted",
            }.get(result, "Error")
            refresh_progress(status)
            update_status(f"Robot run: {status.lower()}.")

    except (ValueError, IndexError):
        pass


def poll_esp32():
    try:
        while True:
            data, _ = udp_socket.recvfrom(1024)
            handle_esp_message(data.decode("utf-8", errors="ignore"))
    except OSError:
        pass  # nothing to read right now

    root.after(50, poll_esp32)


def draw_robot():
    if robot_pos is None:
        return

    cx, cy = cell_center(robot_pos)
    r = CELL_SIZE * 0.32

    pts = [(0, -r), (-r, r), (r, r)]         
    for _ in range(robot_heading % 4):       
        pts = [(-y, x) for x, y in pts]

    flat = []
    for x, y in pts:
        flat.extend([cx + x, cy + y])

    canvas.create_polygon(*flat, fill=COLOR_ROBOT, outline="white", width=2)





def update_status(message):
    status_label.config(text=message)



def get_motor_settings():
    try:
        left_speed = int(left_speed_var.get())
        right_speed = int(right_speed_var.get())

        forward_time = int(forward_var.get())
        left_time = int(left_var.get())
        right_time = int(right_var.get())
        step_delay = int(delay_var.get())

        if not 1 <= left_speed <= 255:
            raise ValueError("Left PWM must be between 1 and 255.")

        if not 1 <= right_speed <= 255:
            raise ValueError("Right PWM must be between 1 and 255.")

        if not all(1 <= v <= 30000 for v in [forward_time, left_time, right_time]):
            raise ValueError("Duration must be between 1 and 30000 ms.")

        if not 0 <= step_delay <= 30000:
            raise ValueError("Step delay must be between 0 and 30000 ms.")

        return (left_speed, right_speed, forward_time,
                left_time, right_time, step_delay)

    except (ValueError, tk.TclError) as error:
        messagebox.showerror(
            "Invalid Settings",
            str(error) or "Please enter valid numbers."
        )
        return None



def manual_move(direction):
    settings = get_motor_settings()
    if settings is None:
        return

    left_speed, right_speed, forward_time, left_time, right_time, _ = settings

    durations = {
        "F": forward_time,
        "B": forward_time,
        "L": left_time,
        "R": right_time,
    }

    duration = durations[direction]

    packet = f"MOVE|{direction}|{left_speed}|{right_speed}|{duration}"
    print("Sending:", packet)

    if send_udp(packet):
        update_status(
            f"Command: {direction} | Left PWM: {left_speed} | "
            f"Right PWM: {right_speed} | Duration: {duration} ms"
        )


def manual_stop():
    if send_udp("STOP"):
        update_status("Emergency STOP command sent.")


def heuristic(a, b):
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def get_neighbors(position):
    row, col = position
    neighbors = []

    for dr, dc in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
        nr, nc = row + dr, col + dc
        if 0 <= nr < ROWS and 0 <= nc < COLS and (nr, nc) not in obstacles:
            neighbors.append((nr, nc))

    return neighbors


def astar(start, goal):
    open_list = []
    heapq.heappush(open_list, (heuristic(start, goal), start))

    came_from = {}
    g_score = {start: 0}
    visited = set()

    while open_list:
        _, current = heapq.heappop(open_list)

        if current in visited:
            continue

        visited.add(current)

        if current == goal:
            path = []
            while current in came_from:
                path.append(current)
                current = came_from[current]
            path.append(start)
            path.reverse()
            return path

        for neighbor in get_neighbors(current):
            tentative_g = g_score[current] + 1

            if tentative_g < g_score.get(neighbor, float("inf")):
                came_from[neighbor] = current
                g_score[neighbor] = tentative_g
                f_score = tentative_g + heuristic(neighbor, goal)
                heapq.heappush(open_list, (f_score, neighbor))

    return None



def path_to_commands(path):
    if not path or len(path) < 2:
        return []

    commands = []
    heading = START_HEADING

    for i in range(1, len(path)):
        previous = path[i - 1]
        current = path[i]

        dr = current[0] - previous[0]
        dc = current[1] - previous[1]

        if dr == -1:
            new_heading = 0
        elif dc == 1:
            new_heading = 1
        elif dr == 1:
            new_heading = 2
        elif dc == -1:
            new_heading = 3
        else:
            raise ValueError("Invalid path movement.")

        difference = (new_heading - heading) % 4

        if difference == 1:
            commands.append("R")
        elif difference == 2:
            commands.extend(["R", "R"])
        elif difference == 3:
            commands.append("L")

        commands.append("F")
        heading = new_heading

    return commands



def generate_maze(density):
    global calculated_path

    obstacles.clear()
    calculated_path = []
    reset_tracking()

    send_button.config(state=tk.DISABLED)

    for row in range(ROWS):
        for col in range(COLS):
            position = (row, col)

            if position in (current_start, current_goal):
                continue

            if random.random() < density:
                obstacles.add(position)

    # Ensure a route exists.
    if astar(current_start, current_goal) is None:
        row, col = current_start

        while (row, col) != current_goal:
            obstacles.discard((row, col))

            possible_moves = []

            if row > current_goal[0]:
                possible_moves.append((-1, 0))
            elif row < current_goal[0]:
                possible_moves.append((1, 0))

            if col > current_goal[1]:
                possible_moves.append((0, -1))
            elif col < current_goal[1]:
                possible_moves.append((0, 1))

            dr, dc = random.choice(possible_moves)
            row += dr
            col += dc

        obstacles.discard(current_goal)

    redraw_grid()
    update_status("Maze generated. Click START SOLVING.")


def random_maze():
    generate_maze(0.22)


def dense_maze():
    generate_maze(0.36)



def compute_layout():
    """Fit the grid into the available canvas space and center it."""
    global CELL_SIZE, OFFSET_X, OFFSET_Y

    w = canvas.winfo_width()
    h = canvas.winfo_height()

    if w <= 1 or h <= 1:
        return

    CELL_SIZE = max(8, min(w // COLS, h // ROWS))
    OFFSET_X = (w - COLS * CELL_SIZE) // 2
    OFFSET_Y = (h - ROWS * CELL_SIZE) // 2


def on_canvas_resize(event):
    compute_layout()
    redraw_grid()


def change_grid_size(size):
    global current_grid, ROWS, COLS
    global current_start, current_goal, calculated_path

    current_grid = size
    config = GRID_CONFIGS[size]

    ROWS = config["rows"]
    COLS = config["cols"]

    current_start = config["start"]
    current_goal = config["goal"]

    obstacles.clear()
    calculated_path = []
    reset_tracking()

    send_button.config(state=tk.DISABLED)

    compute_layout()
    redraw_grid()
    update_status(f"{size} grid selected.")




def cell_center(position):
    row, col = position
    return (
        OFFSET_X + col * CELL_SIZE + CELL_SIZE / 2,
        OFFSET_Y + row * CELL_SIZE + CELL_SIZE / 2,
    )


def redraw_grid():
    canvas.delete("all")

    font_size = max(8, CELL_SIZE // 3)

    for row in range(ROWS):
        for col in range(COLS):
            x1 = OFFSET_X + col * CELL_SIZE
            y1 = OFFSET_Y + row * CELL_SIZE
            x2 = x1 + CELL_SIZE
            y2 = y1 + CELL_SIZE

            position = (row, col)

            if position in obstacles:
                color = COLOR_OBSTACLE
            elif position == current_start:
                color = COLOR_START
            elif position == current_goal:
                color = COLOR_GOAL
            elif position in calculated_path:
                color = COLOR_PATH
            else:
                color = COLOR_EMPTY

            canvas.create_rectangle(
                x1, y1, x2, y2,
                fill=color, outline=COLOR_GRID, width=1
            )

            if position == current_start:
                canvas.create_text(
                    (x1 + x2) / 2, (y1 + y2) / 2,
                    text="S", fill="white",
                    font=(FONT, font_size, "bold")
                )
            elif position == current_goal:
                canvas.create_text(
                    (x1 + x2) / 2, (y1 + y2) / 2,
                    text="G", fill="white",
                    font=(FONT, font_size, "bold")
                )

   
    if len(calculated_path) > 1:
        points = []
        for cell in calculated_path:
            points.extend(cell_center(cell))

        canvas.create_line(
            *points,
            fill=COLOR_PATH_LINE,
            width=max(2, CELL_SIZE // 8),
            capstyle=tk.ROUND,
            joinstyle=tk.ROUND
        )

    
    if len(trail) > 1:
        points = []
        for cell in trail:
            points.extend(cell_center(cell))

        canvas.create_line(
            *points,
            fill=PRIMARY_COLOR,
            width=max(3, CELL_SIZE // 6),
            capstyle=tk.ROUND,
            joinstyle=tk.ROUND
        )

  
    draw_robot()



def on_grid_click(event):
    global current_start, current_goal, calculated_path

    col = (event.x - OFFSET_X) // CELL_SIZE
    row = (event.y - OFFSET_Y) // CELL_SIZE

    if not (0 <= row < ROWS and 0 <= col < COLS):
        return

    position = (row, col)

    if selection_mode == "start":
        if position == current_goal:
            messagebox.showwarning(
                "Invalid Selection",
                "Start and destination cannot be the same."
            )
            return

        obstacles.discard(position)
        current_start = position

    elif selection_mode == "goal":
        if position == current_start:
            messagebox.showwarning(
                "Invalid Selection",
                "Start and destination cannot be the same."
            )
            return

        obstacles.discard(position)
        current_goal = position

    else:
        if position in (current_start, current_goal):
            return

        if position in obstacles:
            obstacles.remove(position)
        else:
            obstacles.add(position)

    calculated_path = []
    reset_tracking()
    send_button.config(state=tk.DISABLED)

    redraw_grid()
    update_status("Grid changed. Solve the path again.")


def set_mode(mode):
    global selection_mode

    selection_mode = mode

    for name, button in mode_buttons.items():
        if name == mode:
            button.config(bg=PRIMARY_COLOR, fg="white")
        else:
            button.config(bg=BTN_LIGHT, fg=TEXT_COLOR)

    if mode == "start":
        update_status("Click a cell to select START.")
    elif mode == "goal":
        update_status("Click a cell to select DESTINATION.")
    else:
        update_status("Click cells to add/remove obstacles.")





def solve_path():
    global calculated_path

    calculated_path = []
    reset_tracking()
    send_button.config(state=tk.DISABLED)

    redraw_grid()

    path = astar(current_start, current_goal)

    if path is None:
        update_status("No valid path found.")
        messagebox.showwarning(
            "No Path",
            "There is no valid path to the destination."
        )
        return

    calculated_path = path
    commands = path_to_commands(path)

    redraw_grid()
    send_button.config(state=tk.NORMAL)

    update_status(
        f"Path found! Cells: {len(path)} | Commands: {len(commands)}"
    )

    print("\nCalculated path:", path)
    print("ESP32 commands:", commands)


# =====================================================
# SEND PATH TO ESP32
# =====================================================


def send_path_to_esp32():
    if not calculated_path:
        messagebox.showwarning("No Path", "Please solve the path first.")
        return

    commands = path_to_commands(calculated_path)

    if not commands:
        messagebox.showwarning(
            "Invalid Path",
            "The path does not contain movement."
        )
        return

    settings = get_motor_settings()
    if settings is None:
        return

    (left_speed, right_speed,
     forward_time, left_time, right_time, step_delay) = settings

    command_string = ",".join(commands)

    # PATH|leftPWM|rightPWM|fwdMs|leftMs|rightMs|delayMs|commands
    packet = (
        f"PATH|{left_speed}|{right_speed}|{forward_time}|"
        f"{left_time}|{right_time}|{step_delay}|{command_string}"
    )

    print("Sending:", packet)

    confirmation = messagebox.askyesno(
        "Send Path",
        f"Grid: {current_grid}\n\n"
        f"Left motor PWM: {left_speed}\n"
        f"Right motor PWM: {right_speed}\n"
        f"Forward: {forward_time} ms\n"
        f"Left turn: {left_time} ms\n"
        f"Right turn: {right_time} ms\n"
        f"Step delay: {step_delay} ms\n\n"
        f"Commands: {command_string}\n\n"
        "Send path to ESP32?"
    )

    if not confirmation:
        return

    if send_udp(packet):
        start_tracking(commands)
        update_status("Path sent to ESP32.")




def clear_grid():
    global calculated_path

    obstacles.clear()
    calculated_path = []
    reset_tracking()

    send_button.config(state=tk.DISABLED)

    redraw_grid()
    update_status("Grid cleared.")


root = tk.Tk()
root.title("ESP32 Autonomous Robot Controller")
root.configure(bg=BG_COLOR)

screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()

win_w = min(1150, screen_w - 60)
win_h = min(780, screen_h - 120)
pos_x = (screen_w - win_w) // 2
pos_y = max(0, (screen_h - win_h) // 2 - 20)

root.geometry(f"{win_w}x{win_h}+{pos_x}+{pos_y}")
root.minsize(900, 600)

main_frame = tk.Frame(root, bg=BG_COLOR, padx=12, pady=10)
main_frame.pack(fill=tk.BOTH, expand=True)


header = tk.Frame(main_frame, bg=HEADER_COLOR, height=50)
header.pack(side=tk.TOP, fill=tk.X, pady=(0, 10))
header.pack_propagate(False)

tk.Label(
    header,
    text="ESP32 ROBOT CONTROLLER",
    font=(FONT, 15, "bold"),
    fg="white",
    bg=HEADER_COLOR
).pack(side=tk.LEFT, padx=16)

tk.Label(
    header,
    text=f"UDP  {ESP32_IP}:{UDP_PORT}",
    font=(FONT, 10),
    fg="#93C5FD",
    bg=HEADER_COLOR
).pack(side=tk.RIGHT, padx=16)



status_frame = tk.Frame(main_frame, bg="#E2E8F0", padx=12, pady=7)
status_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(10, 0))

tk.Label(
    status_frame,
    text="STATUS",
    font=(FONT, 9, "bold"),
    bg="#E2E8F0",
    fg=TEXT_COLOR
).pack(side=tk.LEFT)

status_label = tk.Label(
    status_frame,
    text="Ready. Configure the grid or test the motors.",
    font=(FONT, 9),
    bg="#E2E8F0",
    fg=SECONDARY_TEXT,
    anchor="w"
)
status_label.pack(side=tk.LEFT, padx=12, fill=tk.X, expand=True)



dashboard = tk.Frame(main_frame, bg=BG_COLOR)
dashboard.pack(side=tk.TOP, fill=tk.BOTH, expand=True)

dashboard.grid_columnconfigure(0, weight=0, minsize=340)
dashboard.grid_columnconfigure(1, weight=1)
dashboard.grid_rowconfigure(0, weight=1)



left_panel = tk.Frame(
    dashboard,
    bg=PANEL_COLOR,
    highlightbackground=BORDER_COLOR,
    highlightthickness=1,
    padx=12,
    pady=10
)
left_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 8))

tk.Label(
    left_panel,
    text="MANUAL CONTROL",
    font=(FONT, 12, "bold"),
    bg=PANEL_COLOR,
    fg=TEXT_COLOR
).pack(anchor="w", pady=(0, 6))


calibration_frame = tk.LabelFrame(
    left_panel,
    text=" MOVEMENT CALIBRATION ",
    font=(FONT, 8, "bold"),
    bg=PANEL_COLOR,
    fg=SECONDARY_TEXT,
    padx=8,
    pady=4
)
calibration_frame.pack(fill=tk.X, pady=3)

forward_var = tk.StringVar(value=str(CELL_FORWARD_MS))
left_var = tk.StringVar(value=str(LEFT_TURN_MS))
right_var = tk.StringVar(value=str(RIGHT_TURN_MS))
delay_var = tk.StringVar(value=str(COMMAND_DELAY_MS))
cell_cm_var = tk.StringVar(value=str(CELL_SIZE_CM))


def add_setting(parent, label, variable, min_value=1):
    frame = tk.Frame(parent, bg=PANEL_COLOR)
    frame.pack(fill=tk.X, pady=2)

    tk.Label(
        frame,
        text=label,
        font=(FONT, 9),
        bg=PANEL_COLOR,
        fg=TEXT_COLOR,
        anchor="w"
    ).pack(side=tk.LEFT)

    tk.Spinbox(
        frame,
        from_=min_value,
        to=30000,
        width=9,
        textvariable=variable,
        font=(FONT, 9),
        relief=tk.SOLID,
        bd=1
    ).pack(side=tk.RIGHT)


add_setting(calibration_frame, "Forward / Back (ms)", forward_var)
add_setting(calibration_frame, "Left Turn (ms)", left_var)
add_setting(calibration_frame, "Right Turn (ms)", right_var)
add_setting(calibration_frame, "Step Delay (ms)", delay_var, min_value=0)
add_setting(calibration_frame, "Cell Size (cm)", cell_cm_var)


left_speed_var = tk.IntVar(value=LEFT_MOTOR_SPEED)
right_speed_var = tk.IntVar(value=RIGHT_MOTOR_SPEED)

motor_speed_frame = tk.LabelFrame(
    left_panel,
    text=" MOTOR SPEED (PWM) ",
    font=(FONT, 8, "bold"),
    bg=PANEL_COLOR,
    fg=SECONDARY_TEXT,
    padx=8,
    pady=4
)
motor_speed_frame.pack(fill=tk.X, pady=3)


def create_motor_slider(parent, title, initial_value, variable):
    frame = tk.Frame(parent, bg=PANEL_COLOR)
    frame.pack(fill=tk.X, pady=2)

    header_frame = tk.Frame(frame, bg=PANEL_COLOR)
    header_frame.pack(fill=tk.X)

    tk.Label(
        header_frame,
        text=title,
        font=(FONT, 9),
        bg=PANEL_COLOR,
        fg=TEXT_COLOR
    ).pack(side=tk.LEFT)

    value_label = tk.Label(
        header_frame,
        text=str(initial_value),
        font=(FONT, 10, "bold"),
        bg=PANEL_COLOR,
        fg=PRIMARY_COLOR
    )
    value_label.pack(side=tk.RIGHT)

    def update_value(value):
        value_label.config(text=str(int(float(value))))

    tk.Scale(
        frame,
        from_=1,
        to=255,
        orient=tk.HORIZONTAL,
        variable=variable,
        command=update_value,
        showvalue=False,
        resolution=1,
        bg=PANEL_COLOR,
        highlightthickness=0,
        troughcolor=BTN_LIGHT_ACTIVE,
        activebackground=PRIMARY_COLOR,
        sliderlength=18,
        width=12
    ).pack(fill=tk.X)


create_motor_slider(
    motor_speed_frame, "Left motor (ENA / GPIO 25)",
    LEFT_MOTOR_SPEED, left_speed_var
)
create_motor_slider(
    motor_speed_frame, "Right motor (ENB / GPIO 14)",
    RIGHT_MOTOR_SPEED, right_speed_var
)


direction_frame = tk.LabelFrame(
    left_panel,
    text=" DIRECTIONAL CONTROL ",
    font=(FONT, 8, "bold"),
    bg=PANEL_COLOR,
    fg=SECONDARY_TEXT,
    padx=8,
    pady=6
)
direction_frame.pack(fill=tk.X, pady=3)

direction_grid = tk.Frame(direction_frame, bg=PANEL_COLOR)
direction_grid.pack()

button_style = {
    "width": 9,
    "height": 1,
    "font": (FONT, 10, "bold"),
    "fg": "white",
    "relief": tk.FLAT,
    "cursor": "hand2",
    "pady": 4,
}


def direction_button(text, row, col, color, command):
    tk.Button(
        direction_grid,
        text=text,
        bg=color,
        activebackground=color,
        activeforeground="white",
        command=command,
        **button_style
    ).grid(row=row, column=col, padx=3, pady=3)


direction_button("↑ Forward", 0, 1, PRIMARY_COLOR, lambda: manual_move("F"))
direction_button("← Left", 1, 0, SUCCESS_COLOR, lambda: manual_move("L"))
direction_button("STOP", 1, 1, DANGER_COLOR, manual_stop)
direction_button("Right →", 1, 2, SUCCESS_COLOR, lambda: manual_move("R"))
direction_button("↓ Back", 2, 1, PRIMARY_COLOR, lambda: manual_move("B"))

right_panel = tk.Frame(
    dashboard,
    bg=PANEL_COLOR,
    highlightbackground=BORDER_COLOR,
    highlightthickness=1,
    padx=12,
    pady=10
)
right_panel.grid(row=0, column=1, sticky="nsew", padx=(8, 0))



top_row = tk.Frame(right_panel, bg=PANEL_COLOR)
top_row.pack(side=tk.TOP, fill=tk.X)

tk.Label(
    top_row,
    text="A* AUTONOMOUS NAVIGATION",
    font=(FONT, 12, "bold"),
    bg=PANEL_COLOR,
    fg=TEXT_COLOR
).pack(side=tk.LEFT)

grid_size_var = tk.StringVar(value=current_grid)

grid_size_menu = tk.OptionMenu(
    top_row,
    grid_size_var,
    "4 x 4",
    "12 x 12",
    command=change_grid_size
)
grid_size_menu.config(
    width=9,
    font=(FONT, 9),
    bg=BTN_LIGHT,
    fg=TEXT_COLOR,
    relief=tk.FLAT,
    highlightthickness=0
)
grid_size_menu.pack(side=tk.RIGHT)

tk.Label(
    top_row,
    text="Grid:",
    font=(FONT, 9, "bold"),
    bg=PANEL_COLOR,
    fg=SECONDARY_TEXT
).pack(side=tk.RIGHT, padx=(0, 6))

# ---- Toolbar: mode buttons + maze buttons ----

toolbar = tk.Frame(right_panel, bg=PANEL_COLOR)
toolbar.pack(side=tk.TOP, fill=tk.X, pady=(8, 0))


def toolbar_button(parent, text, command):
    return tk.Button(
        parent,
        text=text,
        command=command,
        font=(FONT, 9, "bold"),
        bg=BTN_LIGHT,
        fg=TEXT_COLOR,
        activebackground=BTN_LIGHT_ACTIVE,
        relief=tk.FLAT,
        padx=8,
        pady=5,
        cursor="hand2"
    )


for name, label in [("start", "Set Start"),
                    ("goal", "Set Goal"),
                    ("obstacle", "Obstacles")]:
    button = toolbar_button(toolbar, label, lambda m=name: set_mode(m))
    button.pack(side=tk.LEFT, padx=(0, 4))
    mode_buttons[name] = button

tk.Frame(toolbar, bg=BORDER_COLOR, width=1).pack(
    side=tk.LEFT, fill=tk.Y, padx=6, pady=2
)

for label, command in [("Random", random_maze),
                       ("Dense", dense_maze),
                       ("Clear", clear_grid)]:
    toolbar_button(toolbar, label, command).pack(side=tk.LEFT, padx=(0, 4))

# ---- Bottom widgets (packed BEFORE the canvas so they are always visible) ----

action_bar = tk.Frame(right_panel, bg=PANEL_COLOR)
action_bar.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))

action_bar.grid_columnconfigure(0, weight=1)
action_bar.grid_columnconfigure(1, weight=1)

solve_button = tk.Button(
    action_bar,
    text="START SOLVING",
    command=solve_path,
    font=(FONT, 10, "bold"),
    bg=PRIMARY_COLOR,
    fg="white",
    activebackground=PRIMARY_DARK,
    activeforeground="white",
    relief=tk.FLAT,
    pady=9,
    cursor="hand2"
)
solve_button.grid(row=0, column=0, sticky="ew", padx=(0, 4))

send_button = tk.Button(
    action_bar,
    text="SEND PATH TO ESP32",
    command=send_path_to_esp32,
    font=(FONT, 10, "bold"),
    bg=SUCCESS_COLOR,
    fg="white",
    activebackground=SUCCESS_DARK,
    activeforeground="white",
    disabledforeground="#BBF7D0",
    relief=tk.FLAT,
    pady=9,
    state=tk.DISABLED,
    cursor="hand2"
)
send_button.grid(row=0, column=1, sticky="ew", padx=(4, 0))

legend_frame = tk.Frame(right_panel, bg=PANEL_COLOR)
legend_frame.pack(side=tk.BOTTOM, pady=(6, 0))


def add_legend(color, label):
    item = tk.Frame(legend_frame, bg=PANEL_COLOR)
    item.pack(side=tk.LEFT, padx=8)

    tk.Label(item, width=2, bg=color, relief=tk.SOLID, bd=1).pack(side=tk.LEFT)

    tk.Label(
        item,
        text=label,
        font=(FONT, 8),
        bg=PANEL_COLOR,
        fg=TEXT_COLOR
    ).pack(side=tk.LEFT, padx=3)


add_legend(COLOR_START, "Start")
add_legend(COLOR_GOAL, "Goal")
add_legend(COLOR_OBSTACLE, "Obstacle")
add_legend(COLOR_PATH, "Planned path")
add_legend(PRIMARY_COLOR, "Travelled")
add_legend(COLOR_ROBOT, "Robot")

# ---- Progress bar ----

style = ttk.Style()
style.theme_use("clam")
style.configure(
    "Robot.Horizontal.TProgressbar",
    troughcolor=BTN_LIGHT_ACTIVE,
    background=SUCCESS_COLOR,
    bordercolor=BORDER_COLOR,
    lightcolor=SUCCESS_COLOR,
    darkcolor=SUCCESS_COLOR
)

progress_frame = tk.Frame(right_panel, bg=PANEL_COLOR)
progress_frame.pack(side=tk.BOTTOM, fill=tk.X, pady=(8, 0))

progress_label = tk.Label(
    progress_frame,
    text="Robot not running",
    font=(FONT, 9),
    bg=PANEL_COLOR,
    fg=TEXT_COLOR,
    anchor="w"
)
progress_label.pack(fill=tk.X)

progress_bar = ttk.Progressbar(
    progress_frame,
    style="Robot.Horizontal.TProgressbar",
    orient=tk.HORIZONTAL,
    mode="determinate",
    maximum=100
)
progress_bar.pack(fill=tk.X, pady=(3, 0))


canvas_container = tk.Frame(right_panel, bg="#F8FAFC", padx=4, pady=4)
canvas_container.pack(side=tk.TOP, fill=tk.BOTH, expand=True, pady=(8, 0))

canvas = tk.Canvas(
    canvas_container,
    width=300,
    height=300,
    bg="#F8FAFC",
    highlightthickness=0
)
canvas.pack(fill=tk.BOTH, expand=True)

canvas.bind("<Button-1>", on_grid_click)
canvas.bind("<Configure>", on_canvas_resize)


set_mode("obstacle")
update_status("Ready. Configure the grid or test the motors.")


def on_close():
    try:
        send_udp("STOP")
        udp_socket.close()
    finally:
        root.destroy()


root.protocol("WM_DELETE_WINDOW", on_close)

root.after(50, poll_esp32)
root.mainloop()