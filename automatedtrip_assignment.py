import sqlite3
import tkinter as tk
from tkinter import ttk, messagebox
from datetime import datetime


DB_NAME = "transport_tkinter.db"



# Database Setup

def connect_db():
    return sqlite3.connect(DB_NAME)


def create_tables():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS drivers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            vehicle_type TEXT NOT NULL,
            is_available INTEGER DEFAULT 1,
            current_status TEXT DEFAULT 'available'
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS trips (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            passenger_name TEXT NOT NULL,
            pickup_location TEXT NOT NULL,
            drop_location TEXT NOT NULL,
            required_vehicle_type TEXT NOT NULL,
            requested_time TEXT NOT NULL,
            status TEXT DEFAULT 'Pending',
            driver_id INTEGER,
            created_at TEXT,
            FOREIGN KEY(driver_id) REFERENCES drivers(id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS notifications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            driver_id INTEGER NOT NULL,
            message TEXT NOT NULL,
            is_read INTEGER DEFAULT 0,
            created_at TEXT,
            FOREIGN KEY(driver_id) REFERENCES drivers(id)
        )
    """)

    conn.commit()
    conn.close()


def seed_drivers():
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("SELECT COUNT(*) FROM drivers")
    count = cursor.fetchone()[0]

    if count == 0:
        sample_drivers = [
            ("John", "sedan", 1, "available"),
            ("Priya", "van", 1, "available"),
            ("David", "wheelchair", 1, "available")
        ]
        cursor.executemany("""
            INSERT INTO drivers (name, vehicle_type, is_available, current_status)
            VALUES (?, ?, ?, ?)
        """, sample_drivers)
        conn.commit()

    conn.close()


# Auto Assignment Logic

def auto_assign_trip(trip_id):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT id, required_vehicle_type, passenger_name
        FROM trips
        WHERE id = ?
    """, (trip_id,))
    trip = cursor.fetchone()

    if not trip:
        conn.close()
        return False

    _, required_vehicle_type, passenger_name = trip

    cursor.execute("""
        SELECT id, name
        FROM drivers
        WHERE vehicle_type = ? AND is_available = 1
        ORDER BY id ASC
        LIMIT 1
    """, (required_vehicle_type,))
    driver = cursor.fetchone()

    if driver:
        driver_id, driver_name = driver

        cursor.execute("""
            UPDATE trips
            SET driver_id = ?, status = 'Assigned'
            WHERE id = ?
        """, (driver_id, trip_id))

        cursor.execute("""
            UPDATE drivers
            SET is_available = 0, current_status = 'assigned'
            WHERE id = ?
        """, (driver_id,))

        notification_message = f"New trip assigned: Trip #{trip_id} for passenger {passenger_name}"

        cursor.execute("""
            INSERT INTO notifications (driver_id, message, is_read, created_at)
            VALUES (?, ?, 0, ?)
        """, (driver_id, notification_message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        conn.commit()
        conn.close()
        return True

    conn.close()
    return False


def assign_pending_trip_for_driver(driver_id):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT vehicle_type, is_available
        FROM drivers
        WHERE id = ?
    """, (driver_id,))
    driver = cursor.fetchone()

    if not driver:
        conn.close()
        return

    vehicle_type, is_available = driver

    if is_available != 1:
        conn.close()
        return

    cursor.execute("""
        SELECT id
        FROM trips
        WHERE status = 'Pending' AND required_vehicle_type = ?
        ORDER BY id ASC
        LIMIT 1
    """, (vehicle_type,))
    pending_trip = cursor.fetchone()

    if pending_trip:
        pending_trip_id = pending_trip[0]

        cursor.execute("""
            SELECT passenger_name
            FROM trips
            WHERE id = ?
        """, (pending_trip_id,))
        passenger_name = cursor.fetchone()[0]

        cursor.execute("""
            UPDATE trips
            SET driver_id = ?, status = 'Assigned'
            WHERE id = ?
        """, (driver_id, pending_trip_id))

        cursor.execute("""
            UPDATE drivers
            SET is_available = 0, current_status = 'assigned'
            WHERE id = ?
        """, (driver_id,))

        notification_message = f"New trip assigned: Trip #{pending_trip_id} for passenger {passenger_name}"

        cursor.execute("""
            INSERT INTO notifications (driver_id, message, is_read, created_at)
            VALUES (?, ?, 0, ?)
        """, (driver_id, notification_message, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))

        conn.commit()

    conn.close()



# Data Fetch Helpers

def get_all_drivers():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, vehicle_type, is_available, current_status
        FROM drivers
        ORDER BY id
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_all_trips():
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT t.id, t.passenger_name, t.pickup_location, t.drop_location,
               t.required_vehicle_type, t.requested_time, t.status,
               d.name
        FROM trips t
        LEFT JOIN drivers d ON t.driver_id = d.id
        ORDER BY t.id DESC
    """)
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_driver_trips(driver_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, passenger_name, pickup_location, drop_location,
               requested_time, status
        FROM trips
        WHERE driver_id = ?
        ORDER BY id DESC
    """, (driver_id,))
    rows = cursor.fetchall()
    conn.close()
    return rows


def get_driver_notifications(driver_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, message, created_at, is_read
        FROM notifications
        WHERE driver_id = ?
        ORDER BY id DESC
    """, (driver_id,))
    rows = cursor.fetchall()

    cursor.execute("""
        UPDATE notifications
        SET is_read = 1
        WHERE driver_id = ?
    """, (driver_id,))
    conn.commit()
    conn.close()
    return rows


def get_driver_info(driver_id):
    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT id, name, vehicle_type, is_available, current_status
        FROM drivers
        WHERE id = ?
    """, (driver_id,))
    row = cursor.fetchone()
    conn.close()
    return row



# Manager Actions

def add_driver(name, vehicle_type):
    if not name.strip() or not vehicle_type.strip():
        messagebox.showerror("Error", "Please fill all driver fields.")
        return

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO drivers (name, vehicle_type, is_available, current_status)
        VALUES (?, ?, 1, 'available')
    """, (name.strip(), vehicle_type.strip()))
    conn.commit()
    conn.close()

    messagebox.showinfo("Success", "Driver added successfully.")
    refresh_manager_tables()


def create_trip(passenger_name, pickup, drop, vehicle_type, requested_time):
    if not all([
        passenger_name.strip(),
        pickup.strip(),
        drop.strip(),
        vehicle_type.strip(),
        requested_time.strip()
    ]):
        messagebox.showerror("Error", "Please fill all trip fields.")
        return

    conn = connect_db()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO trips (
            passenger_name, pickup_location, drop_location,
            required_vehicle_type, requested_time, status, driver_id, created_at
        )
        VALUES (?, ?, ?, ?, ?, 'Pending', NULL, ?)
    """, (
        passenger_name.strip(),
        pickup.strip(),
        drop.strip(),
        vehicle_type.strip(),
        requested_time.strip(),
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))

    trip_id = cursor.lastrowid
    conn.commit()
    conn.close()

    assigned = auto_assign_trip(trip_id)

    if assigned:
        messagebox.showinfo("Success", "Trip created and auto-assigned successfully.")
    else:
        messagebox.showwarning("Pending", "Trip created. No compatible driver available right now.")

    refresh_manager_tables()


# Driver Actions

def update_driver_trip_status(driver_id, trip_id, new_status):
    conn = connect_db()
    cursor = conn.cursor()

    cursor.execute("""
        SELECT driver_id
        FROM trips
        WHERE id = ?
    """, (trip_id,))
    trip = cursor.fetchone()

    if not trip:
        conn.close()
        messagebox.showerror("Error", "Trip not found.")
        return

    assigned_driver_id = trip[0]

    if assigned_driver_id != driver_id:
        conn.close()
        messagebox.showerror("Error", "This trip is not assigned to the selected driver.")
        return

    cursor.execute("""
        UPDATE trips
        SET status = ?
        WHERE id = ?
    """, (new_status, trip_id))

    if new_status == "Accepted":
        cursor.execute("""
            UPDATE drivers
            SET current_status = 'accepted'
            WHERE id = ?
        """, (driver_id,))

    elif new_status == "In Progress":
        cursor.execute("""
            UPDATE drivers
            SET current_status = 'on_trip'
            WHERE id = ?
        """, (driver_id,))

    elif new_status in ["Completed", "Cancelled"]:
        cursor.execute("""
            UPDATE drivers
            SET is_available = 1, current_status = 'available'
            WHERE id = ?
        """, (driver_id,))

    conn.commit()
    conn.close()

    if new_status in ["Completed", "Cancelled"]:
        assign_pending_trip_for_driver(driver_id)

    messagebox.showinfo("Success", f"Trip #{trip_id} updated to {new_status}.")
    open_driver_dashboard(driver_id)


# GUI

root = tk.Tk()
root.title("Trip Management System")
root.geometry("1200x700")
root.configure(bg="#f4f7fb")

manager_driver_tree = None
manager_trip_tree = None


# Scrollable Main Area

main_canvas = tk.Canvas(root, bg="#f4f7fb", highlightthickness=0)
main_scrollbar = tk.Scrollbar(root, orient="vertical", command=main_canvas.yview)
scrollable_frame = tk.Frame(main_canvas, bg="#f4f7fb")

scrollable_frame.bind(
    "<Configure>",
    lambda e: main_canvas.configure(scrollregion=main_canvas.bbox("all"))
)

canvas_window = main_canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

main_canvas.configure(yscrollcommand=main_scrollbar.set)

main_canvas.pack(side="left", fill="both", expand=True)
main_scrollbar.pack(side="right", fill="y")


def resize_scrollable_frame(event):
    main_canvas.itemconfig(canvas_window, width=event.width)


main_canvas.bind("<Configure>", resize_scrollable_frame)


def _on_mousewheel_windows(event):
    main_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


def _on_mousewheel_linux_up(event):
    main_canvas.yview_scroll(-1, "units")


def _on_mousewheel_linux_down(event):
    main_canvas.yview_scroll(1, "units")


main_canvas.bind_all("<MouseWheel>", _on_mousewheel_windows)
main_canvas.bind_all("<Button-4>", _on_mousewheel_linux_up)
main_canvas.bind_all("<Button-5>", _on_mousewheel_linux_down)


def clear_window():
    for widget in scrollable_frame.winfo_children():
        widget.destroy()
    main_canvas.yview_moveto(0)


def create_title(title_text):
    title = tk.Label(
        scrollable_frame,
        text=title_text,
        font=("Arial", 22, "bold"),
        bg="#f4f7fb",
        fg="#1e3a5f"
    )
    title.pack(pady=15)


def create_button(parent, text, command, bg="#1e3a5f", fg="white", width=20):
    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        font=("Arial", 11, "bold"),
        width=width,
        relief="flat",
        padx=10,
        pady=8,
        cursor="hand2"
    )


def open_home():
    clear_window()
    create_title("Automate Trip Management System")

    subtitle = tk.Label(
        scrollable_frame,
        text="Manager Portal, Driver Portal, Auto Assignment, and Notifications",
        font=("Arial", 12),
        bg="#f4f7fb",
        fg="#444"
    )
    subtitle.pack(pady=5)

    btn_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    btn_frame.pack(pady=30)

    create_button(btn_frame, "Manager Portal", open_manager_portal, width=18).grid(row=0, column=0, padx=10)
    create_button(btn_frame, "Driver Portal", open_driver_login, bg="#2e7d32", width=18).grid(row=0, column=1, padx=10)


def open_manager_portal():
    clear_window()
    create_title("Manager Portal")

    top_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    top_frame.pack(fill="x", padx=20)

    create_button(top_frame, "Back to Home", open_home, width=15).pack(anchor="w", pady=5)

    forms_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    forms_frame.pack(fill="x", padx=20, pady=10)

    # Add Driver Frame
    driver_frame = tk.LabelFrame(
        forms_frame,
        text="Add Driver",
        font=("Arial", 12, "bold"),
        bg="white",
        padx=15,
        pady=15
    )
    driver_frame.grid(row=0, column=0, padx=10, sticky="nsew")

    tk.Label(driver_frame, text="Driver Name", bg="white", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky="w", pady=5)
    driver_name_entry = tk.Entry(driver_frame, width=30)
    driver_name_entry.grid(row=1, column=0, pady=5)

    tk.Label(driver_frame, text="Vehicle Type", bg="white", font=("Arial", 10, "bold")).grid(row=2, column=0, sticky="w", pady=5)
    driver_vehicle_combo = ttk.Combobox(driver_frame, values=["sedan", "van", "wheelchair"], state="readonly", width=27)
    driver_vehicle_combo.grid(row=3, column=0, pady=5)

    create_button(
        driver_frame,
        "Add Driver",
        lambda: add_driver(driver_name_entry.get(), driver_vehicle_combo.get()),
        width=15
    ).grid(row=4, column=0, pady=10)

    # Create Trip Frame
    trip_frame = tk.LabelFrame(
        forms_frame,
        text="Create Trip Request",
        font=("Arial", 12, "bold"),
        bg="white",
        padx=15,
        pady=15
    )
    trip_frame.grid(row=0, column=1, padx=10, sticky="nsew")

    tk.Label(trip_frame, text="Passenger Name", bg="white", font=("Arial", 10, "bold")).grid(row=0, column=0, sticky="w", pady=5)
    passenger_entry = tk.Entry(trip_frame, width=35)
    passenger_entry.grid(row=1, column=0, pady=5)

    tk.Label(trip_frame, text="Pickup Location", bg="white", font=("Arial", 10, "bold")).grid(row=2, column=0, sticky="w", pady=5)
    pickup_entry = tk.Entry(trip_frame, width=35)
    pickup_entry.grid(row=3, column=0, pady=5)

    tk.Label(trip_frame, text="Drop Location", bg="white", font=("Arial", 10, "bold")).grid(row=4, column=0, sticky="w", pady=5)
    drop_entry = tk.Entry(trip_frame, width=35)
    drop_entry.grid(row=5, column=0, pady=5)

    tk.Label(trip_frame, text="Required Vehicle Type", bg="white", font=("Arial", 10, "bold")).grid(row=6, column=0, sticky="w", pady=5)
    trip_vehicle_combo = ttk.Combobox(trip_frame, values=["sedan", "van", "wheelchair"], state="readonly", width=32)
    trip_vehicle_combo.grid(row=7, column=0, pady=5)

    tk.Label(trip_frame, text="Requested Time", bg="white", font=("Arial", 10, "bold")).grid(row=8, column=0, sticky="w", pady=5)
    requested_time_entry = tk.Entry(trip_frame, width=35)
    requested_time_entry.grid(row=9, column=0, pady=5)

    create_button(
        trip_frame,
        "Create Trip",
        lambda: create_trip(
            passenger_entry.get(),
            pickup_entry.get(),
            drop_entry.get(),
            trip_vehicle_combo.get(),
            requested_time_entry.get()
        ),
        width=15
    ).grid(row=10, column=0, pady=10)

    # Tables
    tables_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    tables_frame.pack(fill="both", expand=True, padx=20, pady=10)

    # Driver table
    driver_table_frame = tk.LabelFrame(
        tables_frame,
        text="Driver List",
        font=("Arial", 12, "bold"),
        bg="white",
        padx=10,
        pady=10
    )
    driver_table_frame.pack(fill="x", pady=10)

    global manager_driver_tree
    manager_driver_tree = ttk.Treeview(
        driver_table_frame,
        columns=("ID", "Name", "Vehicle Type", "Available", "Status"),
        show="headings",
        height=6
    )

    for col in ("ID", "Name", "Vehicle Type", "Available", "Status"):
        manager_driver_tree.heading(col, text=col)
        manager_driver_tree.column(col, width=150)

    driver_scrollbar_y = ttk.Scrollbar(driver_table_frame, orient="vertical", command=manager_driver_tree.yview)
    manager_driver_tree.configure(yscrollcommand=driver_scrollbar_y.set)

    manager_driver_tree.pack(side="left", fill="x", expand=True)
    driver_scrollbar_y.pack(side="right", fill="y")

    # Trip table
    trip_table_frame = tk.LabelFrame(
        tables_frame,
        text="Trip Assignment Status",
        font=("Arial", 12, "bold"),
        bg="white",
        padx=10,
        pady=10
    )
    trip_table_frame.pack(fill="both", expand=True, pady=10)

    global manager_trip_tree
    manager_trip_tree = ttk.Treeview(
        trip_table_frame,
        columns=("Trip ID", "Passenger", "Pickup", "Drop", "Vehicle", "Requested Time", "Status", "Assigned Driver"),
        show="headings",
        height=10
    )

    widths = {
        "Trip ID": 70,
        "Passenger": 120,
        "Pickup": 150,
        "Drop": 150,
        "Vehicle": 100,
        "Requested Time": 140,
        "Status": 100,
        "Assigned Driver": 120
    }

    for col in widths:
        manager_trip_tree.heading(col, text=col)
        manager_trip_tree.column(col, width=widths[col])

    trip_scrollbar_y = ttk.Scrollbar(trip_table_frame, orient="vertical", command=manager_trip_tree.yview)
    manager_trip_tree.configure(yscrollcommand=trip_scrollbar_y.set)

    manager_trip_tree.pack(side="left", fill="both", expand=True)
    trip_scrollbar_y.pack(side="right", fill="y")

    refresh_manager_tables()


def refresh_manager_tables():
    global manager_driver_tree, manager_trip_tree

    if manager_driver_tree is not None:
        for item in manager_driver_tree.get_children():
            manager_driver_tree.delete(item)

        drivers = get_all_drivers()
        for driver in drivers:
            driver_id, name, vehicle_type, is_available, current_status = driver
            manager_driver_tree.insert(
                "",
                "end",
                values=(
                    driver_id,
                    name,
                    vehicle_type,
                    "Yes" if is_available == 1 else "No",
                    current_status
                )
            )

    if manager_trip_tree is not None:
        for item in manager_trip_tree.get_children():
            manager_trip_tree.delete(item)

        trips = get_all_trips()
        for trip in trips:
            trip_id, passenger, pickup, drop, vehicle, requested_time, status, driver_name = trip
            manager_trip_tree.insert(
                "",
                "end",
                values=(
                    trip_id,
                    passenger,
                    pickup,
                    drop,
                    vehicle,
                    requested_time,
                    status,
                    driver_name if driver_name else "Not Assigned"
                )
            )


def open_driver_login():
    clear_window()
    create_title("Driver Portal")

    create_button(scrollable_frame, "Back to Home", open_home, width=15).pack(anchor="w", padx=20, pady=5)

    main_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    main_frame.pack(pady=30)

    tk.Label(
        main_frame,
        text="Select Driver",
        font=("Arial", 12, "bold"),
        bg="#f4f7fb"
    ).pack(pady=8)

    drivers = get_all_drivers()
    driver_map = {f"{driver[1]} ({driver[2]}) - ID {driver[0]}": driver[0] for driver in drivers}

    selected_driver = tk.StringVar()
    combo = ttk.Combobox(
        main_frame,
        values=list(driver_map.keys()),
        textvariable=selected_driver,
        state="readonly",
        width=40
    )
    combo.pack(pady=8)

    def go_to_dashboard():
        selected = selected_driver.get()
        if not selected:
            messagebox.showerror("Error", "Please select a driver.")
            return
        driver_id = driver_map[selected]
        open_driver_dashboard(driver_id)

    create_button(main_frame, "Go to Dashboard", go_to_dashboard, bg="#2e7d32", width=18).pack(pady=10)


def open_driver_dashboard(driver_id):
    clear_window()
    driver = get_driver_info(driver_id)

    if not driver:
        messagebox.showerror("Error", "Driver not found.")
        open_driver_login()
        return

    _, name, vehicle_type, is_available, current_status = driver

    create_title("Driver Dashboard")

    top_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    top_frame.pack(fill="x", padx=20)
    create_button(top_frame, "Back to Driver Login", open_driver_login, width=18).pack(anchor="w", pady=5)

    info_frame = tk.LabelFrame(scrollable_frame, text="Driver Information", font=("Arial", 12, "bold"), bg="white", padx=15, pady=15)
    info_frame.pack(fill="x", padx=20, pady=10)

    tk.Label(info_frame, text=f"Name: {name}", bg="white", font=("Arial", 11)).pack(anchor="w", pady=3)
    tk.Label(info_frame, text=f"Vehicle Type: {vehicle_type}", bg="white", font=("Arial", 11)).pack(anchor="w", pady=3)
    tk.Label(info_frame, text=f"Availability: {'Yes' if is_available == 1 else 'No'}", bg="white", font=("Arial", 11)).pack(anchor="w", pady=3)
    tk.Label(info_frame, text=f"Current Status: {current_status}", bg="white", font=("Arial", 11)).pack(anchor="w", pady=3)

    center_frame = tk.Frame(scrollable_frame, bg="#f4f7fb")
    center_frame.pack(fill="both", expand=True, padx=20, pady=10)

    # Notifications
    notification_frame = tk.LabelFrame(center_frame, text="Notifications", font=("Arial", 12, "bold"), bg="white", padx=10, pady=10)
    notification_frame.grid(row=0, column=0, sticky="nsew", padx=10)

    notification_listbox = tk.Listbox(notification_frame, width=55, height=12)
    notification_listbox.pack(fill="both", expand=True)

    notifications = get_driver_notifications(driver_id)
    if notifications:
        for _, message, created_at, _ in notifications:
            notification_listbox.insert("end", f"{message} - {created_at}")
    else:
        notification_listbox.insert("end", "No notifications available.")

    # Trips
    trips_frame = tk.LabelFrame(center_frame, text="Assigned Trips", font=("Arial", 12, "bold"), bg="white", padx=10, pady=10)
    trips_frame.grid(row=0, column=1, sticky="nsew", padx=10)

    center_frame.grid_columnconfigure(0, weight=1)
    center_frame.grid_columnconfigure(1, weight=1)

    trip_tree = ttk.Treeview(
        trips_frame,
        columns=("Trip ID", "Passenger", "Pickup", "Drop", "Requested Time", "Status"),
        show="headings",
        height=10
    )

    trip_columns = {
        "Trip ID": 60,
        "Passenger": 100,
        "Pickup": 120,
        "Drop": 120,
        "Requested Time": 130,
        "Status": 100
    }

    for col in trip_columns:
        trip_tree.heading(col, text=col)
        trip_tree.column(col, width=trip_columns[col])

    driver_trip_scrollbar = ttk.Scrollbar(trips_frame, orient="vertical", command=trip_tree.yview)
    trip_tree.configure(yscrollcommand=driver_trip_scrollbar.set)

    trip_tree.pack(side="left", fill="both", expand=True)
    driver_trip_scrollbar.pack(side="right", fill="y")

    trips = get_driver_trips(driver_id)
    for trip in trips:
        trip_tree.insert("", "end", values=trip)

    # Status update section
    update_frame = tk.LabelFrame(scrollable_frame, text="Update Trip Status", font=("Arial", 12, "bold"), bg="white", padx=15, pady=15)
    update_frame.pack(fill="x", padx=20, pady=10)

    tk.Label(update_frame, text="Trip ID", bg="white", font=("Arial", 10, "bold")).grid(row=0, column=0, padx=10, pady=5)
    trip_id_entry = tk.Entry(update_frame, width=15)
    trip_id_entry.grid(row=1, column=0, padx=10, pady=5)

    tk.Label(update_frame, text="New Status", bg="white", font=("Arial", 10, "bold")).grid(row=0, column=1, padx=10, pady=5)
    status_combo = ttk.Combobox(
        update_frame,
        values=["Accepted", "In Progress", "Completed", "Cancelled"],
        state="readonly",
        width=20
    )
    status_combo.grid(row=1, column=1, padx=10, pady=5)

    create_button(
        update_frame,
        "Update Status",
        lambda: handle_driver_status_update(driver_id, trip_id_entry.get(), status_combo.get()),
        bg="#2e7d32",
        width=18
    ).grid(row=1, column=2, padx=10, pady=5)


def handle_driver_status_update(driver_id, trip_id, new_status):
    if not trip_id.strip() or not new_status.strip():
        messagebox.showerror("Error", "Please enter trip ID and select status.")
        return

    if not trip_id.isdigit():
        messagebox.showerror("Error", "Trip ID must be a number.")
        return

    update_driver_trip_status(driver_id, int(trip_id), new_status)



# Start App

create_tables()
seed_drivers()
open_home()
root.mainloop()