import streamlit as st
import pandas as pd
import sqlite3
from datetime import date, timedelta
from calendar import monthrange


db = sqlite3.connect("roster.db", check_same_thread=False)

def run_query(sql, values=()):
    db.execute(sql, values)
    db.commit()

def get_data(sql, values=()):
    return pd.read_sql_query(sql, db, params=values)

def create_tables():
    run_query("""CREATE TABLE IF NOT EXISTS employees(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, pod TEXT, weekly_off TEXT, active INTEGER DEFAULT 1
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS brands(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT, working_days TEXT
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS processes(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        brand_id INTEGER, name TEXT, working_days TEXT, minimum_staff INTEGER
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS allocations(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER, process_id INTEGER
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS availability(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employee_id INTEGER, work_date TEXT, status TEXT
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS holidays(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        brand_id INTEGER, holiday_date TEXT, holiday_name TEXT
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS roster(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        work_date TEXT, employee_id INTEGER, process_id INTEGER
    )""")

    run_query("""CREATE TABLE IF NOT EXISTS coverage_gaps(
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        work_date TEXT, brand TEXT, process TEXT,
        required_staff INTEGER, assigned_staff INTEGER, reason TEXT
    )""")

def add_demo_data():
    count = get_data("SELECT COUNT(*) AS total FROM employees").iloc[0]["total"]
    if count > 0:
        return

    pod_names = ["Alpha", "Beta", "Gamma"]
    for pod in pod_names:
        for number in range(1, 11):
            employee_number = pod_names.index(pod) * 10 + number
            off_days = ["Sunday", "Monday", "Tuesday", "Wednesday",
                        "Thursday", "Friday", "Saturday"]
            run_query(
                "INSERT INTO employees(name,pod,weekly_off) VALUES(?,?,?)",
                (f"Employee {employee_number:02d}", pod, off_days[employee_number % 7])
            )

    brand_names = ["Nova Wear", "Urban Nest", "Glow Cart", "Daily Dose", "Pure Home"]
    brand_ids = []

    for name in brand_names:
        run_query("INSERT INTO brands(name,working_days) VALUES(?,?)",
                  (name, "All days"))
        brand_ids.append(get_data("SELECT id FROM brands WHERE name=?", (name,)).iloc[0]["id"])

    process_names = [
        ["Customer Support", "NDR"],
        ["Customer Support", "Accounts"],
        ["Customer Support", "Retention"],
        ["Customer Support", "NDR"],
        ["Customer Support", "Accounts"]
    ]

    for index, brand_id in enumerate(brand_ids):
        for process_name in process_names[index]:
            run_query(
                """INSERT INTO processes
                (brand_id,name,working_days,minimum_staff) VALUES(?,?,?,?)""",
                (int(brand_id), process_name, "All days", 1)
            )

    for brand_index, brand_id in enumerate(brand_ids):
        process_ids = get_data(
            "SELECT id FROM processes WHERE brand_id=?", (int(brand_id),)
        )["id"].tolist()

        if brand_index < 3:
            employee_ids = [brand_index + 1]
        else:
            first_employee = brand_index * 5 + 1
            employee_ids = [first_employee, first_employee + 1, first_employee + 2]

        for process_index, process_id in enumerate(process_ids):
            employee_id = employee_ids[process_index % len(employee_ids)]
            run_query(
                "INSERT INTO allocations(employee_id,process_id) VALUES(?,?)",
                (employee_id, int(process_id))
            )

        if brand_index >= 3 and len(process_ids) > 0:
            run_query(
                "INSERT INTO allocations(employee_id,process_id) VALUES(?,?)",
                (employee_ids[-1], int(process_ids[0]))
            )

def employee_is_available(employee_id, work_day, weekly_off):
    # First check if the manager has entered a special availability status.
    saved_status = get_data(
        "SELECT status FROM availability WHERE employee_id=? AND work_date=?",
        (employee_id, work_day.isoformat())
    )

    if not saved_status.empty:
        return saved_status.iloc[0]["status"] == "Available"

    # If there is no special entry, use the employee's weekly off.
    return work_day.strftime("%A") != weekly_off

def brand_is_open(brand_id, brand_rule, work_day):
    holiday = get_data(
        "SELECT id FROM holidays WHERE holiday_date=? AND (brand_id=? OR brand_id IS NULL)",
        (work_day.isoformat(), brand_id)
    )

    if not holiday.empty:
        return False

    if brand_rule == "Except Sundays" and work_day.weekday() == 6:
        return False

    if brand_rule == "Except Sundays and public holidays" and work_day.weekday() == 6:
        return False

    return True

def make_roster(year, month):
    first_day = date(year, month, 1)
    last_day = date(year, month, monthrange(year, month)[1])

    # Remove the old roster for the selected month before creating a new one.
    run_query("DELETE FROM roster WHERE work_date BETWEEN ? AND ?",
              (first_day.isoformat(), last_day.isoformat()))
    run_query("DELETE FROM coverage_gaps WHERE work_date BETWEEN ? AND ?",
              (first_day.isoformat(), last_day.isoformat()))

    process_list = get_data("""
        SELECT processes.id AS process_id, processes.name AS process_name,
               processes.working_days, processes.minimum_staff,
               brands.id AS brand_id, brands.name AS brand_name,
               brands.working_days AS brand_days
        FROM processes
        JOIN brands ON processes.brand_id = brands.id
    """)

    total_assignments = 0
    total_gaps = 0

    current_day = first_day
    while current_day <= last_day:
        employees_used_today = []

        for _, process in process_list.iterrows():
            brand_id = int(process["brand_id"])
            process_id = int(process["process_id"])

            if not brand_is_open(brand_id, process["brand_days"], current_day):
                continue

            if process["working_days"] == "Except Sundays" and current_day.weekday() == 6:
                continue

            assigned = 0
            required = int(process["minimum_staff"])

            team = get_data("""
                SELECT employees.id, employees.name, employees.weekly_off
                FROM allocations
                JOIN employees ON allocations.employee_id = employees.id
                WHERE allocations.process_id=? AND employees.active=1
            """, (process_id,))

            # Try each employee allocated to this process.
            for _, employee in team.iterrows():
                employee_id = int(employee["id"])

                if employee_id in employees_used_today:
                    continue

                if employee_is_available(employee_id, current_day, employee["weekly_off"]):
                    run_query(
                        "INSERT INTO roster(work_date,employee_id,process_id) VALUES(?,?,?)",
                        (current_day.isoformat(), employee_id, process_id)
                    )
                    employees_used_today.append(employee_id)
                    assigned += 1
                    total_assignments += 1

                if assigned == required:
                    break

            # Save a gap if the team cannot provide the required people.
            if assigned < required:
                run_query("""
                    INSERT INTO coverage_gaps
                    (work_date,brand,process,required_staff,assigned_staff,reason)
                    VALUES(?,?,?,?,?,?)
                """, (
                    current_day.isoformat(), process["brand_name"],
                    process["process_name"], required, assigned,
                    "Not enough available allocated employees"
                ))
                total_gaps += 1

        current_day += timedelta(days=1)

    return total_assignments, total_gaps

def show_roster(start_date, end_date):
    return get_data("""
        SELECT roster.work_date AS Date, employees.name AS Employee,
               employees.pod AS Pod, brands.name AS Brand,
               processes.name AS Process
        FROM roster
        JOIN employees ON roster.employee_id=employees.id
        JOIN processes ON roster.process_id=processes.id
        JOIN brands ON processes.brand_id=brands.id
        WHERE roster.work_date BETWEEN ? AND ?
        ORDER BY roster.work_date, brands.name, processes.name
    """, (start_date, end_date))


st.set_page_config(page_title="Smart Roster Management System", page_icon="📅", layout="wide")
create_tables()
add_demo_data()

st.title("Smart Roster Management System")
st.write("A simple application to manage employees and prepare monthly work rosters.")

menu = st.sidebar.selectbox(
    "Choose a page",
    ["Dashboard", "Employees", "Pods", "Brands and Processes",
     "Employee Allocation", "Availability and Holidays",
     "Generate Roster", "View Roster", "Check Conflicts", "Download Roster"]
)

if menu == "Dashboard":
    employees = get_data("SELECT COUNT(*) AS total FROM employees WHERE active=1").iloc[0]["total"]
    brands = get_data("SELECT COUNT(*) AS total FROM brands").iloc[0]["total"]
    processes = get_data("SELECT COUNT(*) AS total FROM processes").iloc[0]["total"]
    allocations = get_data("SELECT COUNT(*) AS total FROM allocations").iloc[0]["total"]

    a, b, c, d = st.columns(4)
    a.metric("Employees", employees)
    b.metric("Brands", brands)
    c.metric("Processes", processes)
    d.metric("Allocations", allocations)

    st.subheader("Employee list")
    st.dataframe(get_data("""
        SELECT id,name,pod,weekly_off FROM employees WHERE active=1
    """), use_container_width=True, hide_index=True)

elif menu == "Employees":
    st.subheader("Add a new employee")

    with st.form("employee_form"):
        name = st.text_input("Employee name")
        pod = st.selectbox("Pod", ["Alpha", "Beta", "Gamma"])
        weekly_off = st.selectbox(
            "Weekly off",
            ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"]
        )
        save = st.form_submit_button("Add employee")

    if save:
        if name.strip():
            run_query(
                "INSERT INTO employees(name,pod,weekly_off) VALUES(?,?,?)",
                (name.strip(), pod, weekly_off)
            )
            st.success("Employee added successfully.")
            st.rerun()
        else:
            st.error("Please enter employee name.")

    st.subheader("All employees")
    st.dataframe(get_data("SELECT id,name,pod,weekly_off,active FROM employees"),
                 use_container_width=True, hide_index=True)

    active_employees = get_data("SELECT id,name FROM employees WHERE active=1")
    if not active_employees.empty:
        selected_employee = st.selectbox(
            "Select employee to deactivate",
            active_employees["id"].tolist(),
            format_func=lambda x: active_employees[active_employees.id == x].iloc[0]["name"]
        )
        if st.button("Deactivate employee"):
            run_query("UPDATE employees SET active=0 WHERE id=?", (selected_employee,))
            st.success("Employee deactivated.")
            st.rerun()

elif menu == "Pods":
    st.subheader("Pod details")
    st.write("Each pod has a pod lead. Demo pods are Alpha, Beta and Gamma.")
    st.dataframe(pd.DataFrame([
        {"Pod": "Alpha", "Pod Lead": "Aarav Shah"},
        {"Pod": "Beta", "Pod Lead": "Meera Patil"},
        {"Pod": "Gamma", "Pod Lead": "Rohan Joshi"}
    ]), use_container_width=True, hide_index=True)

elif menu == "Brands and Processes":
    st.subheader("Add a brand")

    with st.form("brand_form"):
        brand_name = st.text_input("Brand name")
        brand_days = st.selectbox(
            "Brand working days",
            ["All days", "Except Sundays", "Except Sundays and public holidays"]
        )
        add_brand = st.form_submit_button("Add brand")

    if add_brand:
        if brand_name.strip():
            run_query("INSERT INTO brands(name,working_days) VALUES(?,?)",
                      (brand_name.strip(), brand_days))
            st.success("Brand added.")
            st.rerun()
        else:
            st.error("Enter a brand name.")

    st.divider()
    st.subheader("Add a process")

    brand_list = get_data("SELECT id,name FROM brands")
    if not brand_list.empty:
        with st.form("process_form"):
            selected_brand = st.selectbox(
                "Select brand", brand_list["id"].tolist(),
                format_func=lambda x: brand_list[brand_list.id == x].iloc[0]["name"]
            )
            process_name = st.text_input("Process name")
            process_days = st.selectbox("Process working days", ["All days", "Except Sundays"])
            minimum_staff = st.number_input("Minimum employees needed", 1, 20, 1)
            add_process = st.form_submit_button("Add process")

        if add_process:
            if process_name.strip():
                run_query("""
                    INSERT INTO processes(brand_id,name,working_days,minimum_staff)
                    VALUES(?,?,?,?)
                """, (selected_brand, process_name.strip(), process_days, int(minimum_staff)))
                st.success("Process added.")
                st.rerun()
            else:
                st.error("Enter a process name.")

    st.subheader("Current brands and processes")
    st.dataframe(get_data("""
        SELECT brands.name AS Brand, brands.working_days AS Brand_Calendar,
               processes.name AS Process, processes.working_days AS Process_Calendar,
               processes.minimum_staff AS Minimum_Staff
        FROM brands LEFT JOIN processes ON brands.id=processes.brand_id
        ORDER BY brands.name
    """), use_container_width=True, hide_index=True)

elif menu == "Employee Allocation":
    st.subheader("Connect an employee to a process")

    employee_list = get_data("SELECT id,name FROM employees WHERE active=1")
    process_list = get_data("""
        SELECT processes.id, brands.name AS brand, processes.name AS process
        FROM processes JOIN brands ON processes.brand_id=brands.id
    """)

    if not employee_list.empty and not process_list.empty:
        with st.form("allocation_form"):
            employee_id = st.selectbox(
                "Employee", employee_list["id"].tolist(),
                format_func=lambda x: employee_list[employee_list.id == x].iloc[0]["name"]
            )
            process_id = st.selectbox(
                "Brand and process", process_list["id"].tolist(),
                format_func=lambda x: process_list[process_list.id == x].iloc[0]["brand"]
                + " - " + process_list[process_list.id == x].iloc[0]["process"]
            )
            save_allocation = st.form_submit_button("Save allocation")

        if save_allocation:
            already_added = get_data(
                "SELECT id FROM allocations WHERE employee_id=? AND process_id=?",
                (employee_id, process_id)
            )
            if already_added.empty:
                run_query("INSERT INTO allocations(employee_id,process_id) VALUES(?,?)",
                          (employee_id, process_id))
                st.success("Allocation saved.")
                st.rerun()
            else:
                st.warning("This employee is already allocated to this process.")

    st.subheader("Saved allocations")
    st.dataframe(get_data("""
        SELECT allocations.id, employees.name AS Employee,
               brands.name AS Brand, processes.name AS Process
        FROM allocations
        JOIN employees ON allocations.employee_id=employees.id
        JOIN processes ON allocations.process_id=processes.id
        JOIN brands ON processes.brand_id=brands.id
        ORDER BY brands.name, processes.name
    """), use_container_width=True, hide_index=True)

elif menu == "Availability and Holidays":
    st.subheader("Employee availability")

    employee_list = get_data("SELECT id,name FROM employees WHERE active=1")
    if not employee_list.empty:
        with st.form("availability_form"):
            employee_id = st.selectbox(
                "Employee", employee_list["id"].tolist(),
                format_func=lambda x: employee_list[employee_list.id == x].iloc[0]["name"]
            )
            selected_date = st.date_input("Date", date.today() + timedelta(days=1))
            status = st.selectbox("Status", ["Available", "Leave", "Comp-off", "Unavailable"])
            save_status = st.form_submit_button("Save availability")

        if save_status:
            old_entry = get_data(
                "SELECT id FROM availability WHERE employee_id=? AND work_date=?",
                (employee_id, selected_date.isoformat())
            )
            if old_entry.empty:
                run_query(
                    "INSERT INTO availability(employee_id,work_date,status) VALUES(?,?,?)",
                    (employee_id, selected_date.isoformat(), status)
                )
            else:
                run_query(
                    "UPDATE availability SET status=? WHERE employee_id=? AND work_date=?",
                    (status, employee_id, selected_date.isoformat())
                )
            st.success("Availability saved.")
            st.rerun()

    st.dataframe(get_data("""
        SELECT employees.name AS Employee, availability.work_date AS Date,
               availability.status AS Status
        FROM availability JOIN employees ON availability.employee_id=employees.id
        ORDER BY availability.work_date
    """), use_container_width=True, hide_index=True)

    st.divider()
    st.subheader("Add public holiday")
    brand_list = get_data("SELECT id,name FROM brands")

    if not brand_list.empty:
        with st.form("holiday_form"):
            holiday_brand = st.selectbox(
                "Holiday for", ["All brands"] + brand_list["name"].tolist()
            )
            holiday_date = st.date_input("Holiday date", date.today() + timedelta(days=5))
            holiday_name = st.text_input("Holiday name")
            save_holiday = st.form_submit_button("Add holiday")

        if save_holiday:
            brand_id = None
            if holiday_brand != "All brands":
                brand_id = int(brand_list[brand_list.name == holiday_brand].iloc[0]["id"])
            if holiday_name.strip():
                run_query(
                    "INSERT INTO holidays(brand_id,holiday_date,holiday_name) VALUES(?,?,?)",
                    (brand_id, holiday_date.isoformat(), holiday_name.strip())
                )
                st.success("Holiday saved.")
                st.rerun()

            else:
                st.error("Enter holiday name.")

    st.dataframe(get_data("""
        SELECT COALESCE(brands.name,'All brands') AS Applies_To,
               holidays.holiday_date AS Date, holidays.holiday_name AS Holiday
        FROM holidays LEFT JOIN brands ON holidays.brand_id=brands.id
        ORDER BY holidays.holiday_date
    """), use_container_width=True, hide_index=True)

elif menu == "Generate Roster":
    st.subheader("Create a monthly roster")
    col1, col2 = st.columns(2)
    year = col1.number_input("Year", 2024, 2035, date.today().year)
    month = col2.selectbox("Month", list(range(1, 13)), format_func=lambda x: date(2000, x, 1).strftime("%B"))

    st.info("The selected month's old roster will be replaced with a new roster.")

    if st.button("Generate roster"):
        assignments, gaps = make_roster(int(year), int(month))

        st.success(f"Roster created. Assignments: {assignments}. Coverage gaps: {gaps}.")

elif menu == "View Roster":
    st.subheader("Monthly roster")
    col1, col2 = st.columns(2)
    start = col1.date_input("From date", date.today().replace(day=1))
    end = col2.date_input("To date", date.today().replace(day=monthrange(date.today().year, date.today().month)[1]))

    roster = show_roster(start.isoformat(), end.isoformat())

    if roster.empty:
        st.info("No roster found for these dates. Generate a roster first.")

    else:
        view_type = st.selectbox("Show roster by", ["All", "Pod", "Brand", "Process", "Employee"])
        if view_type == "Pod":
            roster = roster.sort_values(["Pod", "Date"])
        elif view_type == "Brand":
            roster = roster.sort_values(["Brand", "Date"])
        elif view_type == "Process":
            roster = roster.sort_values(["Process", "Date"])
        elif view_type == "Employee":
            roster = roster.sort_values(["Employee", "Date"])

        st.dataframe(roster, use_container_width=True, hide_index=True)

elif menu == "Check Conflicts":

    st.subheader("Check coverage gaps")
    gaps = get_data("""
        SELECT work_date AS Date, brand AS Brand, process AS Process,
               required_staff AS Required, assigned_staff AS Assigned, reason AS Reason
        FROM coverage_gaps ORDER BY work_date
    """)

    if gaps.empty:
        st.success("No saved coverage gaps. Generate the roster after entering availability changes.")
    
    else:
        st.warning("Some processes do not have enough employees on certain days.")
        st.dataframe(gaps, use_container_width=True, hide_index=True)

    double_bookings = get_data("""
        SELECT roster.work_date AS Date, employees.name AS Employee,
               COUNT(*) AS Assignments
        FROM roster JOIN employees ON roster.employee_id=employees.id
        GROUP BY roster.work_date, roster.employee_id
        HAVING COUNT(*) > 1
    """)

    if double_bookings.empty:
        st.success("No employee has been assigned to two processes on the same day.")

    else:
        st.error("Double-booking found.")
        st.dataframe(double_bookings, use_container_width=True, hide_index=True)


elif menu == "Download Roster":
    st.subheader("Download roster as CSV")
    chosen_month = st.date_input("Choose a month", date.today())
    first_day = chosen_month.replace(day=1)
    last_day = chosen_month.replace(day=monthrange(chosen_month.year, chosen_month.month)[1])

    roster = show_roster(first_day.isoformat(), last_day.isoformat())

    if roster.empty:
        st.info("No roster available. Generate the roster first.")

    else:
        csv_file = roster.to_csv(index=False).encode("utf-8")

        st.download_button("Download CSV file", csv_file, "monthly_roster.csv", "text/csv")
        st.dataframe(roster, use_container_width=True, hide_index=True)
