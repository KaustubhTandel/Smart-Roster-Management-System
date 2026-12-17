# Smart Roster Management System

## Run this project

Open this folder in VS Code. Open Terminal and run these commands one by one:

```bash
python -m venv .venv
```

For Windows:
```bash
.venv\Scripts\activate
```

Install the two libraries:
```bash
pip install -r requirements.txt
```

Run the app:
```bash
streamlit run app.py
```

## Simple project explanation

This project helps a company plan which employee will work on which brand and process on each day.

- Employees are grouped into pods.
- A brand can have different processes such as Customer Support, NDR, Accounts and Retention.
- Employees are connected to the processes they can work on.
- Each employee has a weekly off.
- A manager can add leave, comp-off, availability and public holidays.
- The app creates a monthly roster.
- If enough employees are not available, the app shows a coverage gap.
- The roster can be viewed and downloaded as CSV.

## Assessment questions

1. **How is data stored?**  
   Employee, brand, process, allocation, availability, holiday and roster information is saved in separate SQLite tables.

2. **How is the roster created?**  
   The app checks each day, checks process working days, employee weekly off and availability, and then assigns an available employee from that process team.

3. **Single employee and multiple employee brands?**  
   A process can have one or more employees allocated. If the only employee is absent, the app reports a coverage gap. If a team has more employees, another available person can be assigned.

4. **What if the only employee is absent?**  
   The app does not assign an unavailable employee. It saves a coverage gap so the manager can allocate a backup employee.

5. **How are conflicts handled?**  
   The app avoids assigning one employee to two processes on the same day. It also shows days when the required number of employees is not available.

6. **What is automatic and what is manual?**  
   Roster generation and basic checks are automatic. Managers add employees, brands, processes, allocations, holidays and availability.

7. **What if the company becomes bigger?**  
   New employees, brands and processes can be added from the app. A larger system can move from SQLite to PostgreSQL and add more performance features.

8. **What would be improved with more time?**  
   I would add shift timings, manager approval, backup suggestions, better weekly-off balancing, login roles and more testing.

## Assumptions and limitations

- All sample employee details are fictional.
- Each employee can receive only one process assignment per day.
- The minimum staff number is checked separately for each process.
- Employee weekly off is used unless a special availability status is entered for that date.
- The demo app is a learning/assessment prototype, not a production HR system.
- Manual editing of generated roster rows, approval workflow and notifications are not included.
- Demo pods are displayed with their sample pod leads. New employee records can be added to the three demo pods.

## Project files

- `app.py` - Complete application
- `requirements.txt` - Python libraries
- `README.md` - Project explanation
- `APPROACH.md` - Design explanation
- `DEPLOYMENT_GUIDE.md` - Publishing steps
