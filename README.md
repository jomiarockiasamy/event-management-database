# Event Management Database System

Web application for organizers to keep events, attendees, and registrations in MySQL. The browser pages are the presentation layer. Flask routes run the SQL. MySQL stores the tables.

Team: Jomi Angelina Arockiasamy and Shivaji Ganesh.

Project directory:

`/Users/jomiarockiasamy/CS157A`

The app does not hard-code file paths. Templates, CSS, JavaScript, and SQL are read relative to this folder.

## What you need

- Python 3.11 or newer
- MySQL 8
- A browser

Python packages are listed in `requirements.txt`:

- Flask
- mysql-connector-python

## Database setup

Start MySQL, then create the tables and load the sample rows. This deletes an existing `event_management` database.

```bash
mysql -u root -p < /Users/jomiarockiasamy/CS157A/db/create_schema.sql
mysql -u root -p < /Users/jomiarockiasamy/CS157A/db/initialize_data.sql
```

If the root account has no password, press Enter at the password prompt. The sample file loads at least 15 complete rows in every table. No column is left NULL.

Connection settings come from the environment. The defaults match a local root account with an empty password:

```bash
export MYSQL_HOST=127.0.0.1
export MYSQL_PORT=3306
export MYSQL_USER=root
export MYSQL_PASSWORD=
export MYSQL_DATABASE=event_management
```

Copy `.env.example` if you want those names written down. The app reads the variables itself. It does not load a `.env` file.

## Run the application

```bash
cd /Users/jomiarockiasamy/CS157A
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

Open [http://127.0.0.1:5050](http://127.0.0.1:5050).

## Pages

- Desk: counts and the next events
- Events: search, sort, add, edit, delete
- Organizers: search, add, edit, delete
- Attendees: search, add, edit, delete
- Registrations: filter, add, change status, delete

Deleting an organizer who still has events, an event that still has registrations, or an attendee who still has registrations is refused by the foreign keys. The page explains what to remove first. A confirmed registration is refused when the event is already full.

## Layout

```
app.py                  Flask routes, validation, and SQL
db_util.py              MySQL Connector connection and transactions
db/create_schema.sql    Tables, keys, and constraints
db/initialize_data.sql  Sample rows
db/sample_queries.sql   Example SELECT, INSERT, UPDATE, and DELETE
templates/              HTML pages and forms
static/css/styles.css   Layout and visual design
static/js/main.js       Menu, confirmation, field messages, seat count
```
