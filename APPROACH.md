# Project Approach

I kept this project simple so that the code is easy to read and explain.

1. Streamlit is used to make the browser-based interface.
2. SQLite is used to save employee, brand, process and roster data.
3. Employees are connected to processes through the allocation table.
4. The roster function checks every day in the selected month.
5. It checks brand calendar, process calendar, weekly off and special availability.
6. It assigns an employee only if that employee is allocated and available.
7. If there are not enough people, it saves a coverage gap instead of hiding the problem.

The scheduler is rule-based and predictable. This makes it easier for a manager to understand why an employee was assigned or why a coverage gap appeared.
