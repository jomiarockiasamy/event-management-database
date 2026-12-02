"""Event Management Database System.

Three tiers:
- Presentation: templates/ and static/ (HTML, CSS, JavaScript)
- Application: this file (Flask routes, validation, SQL)
- Data: MySQL, reached through MySQL Connector/Python in db_util.py

Queries use %s placeholders. Values are passed separately so user input
is never pasted into the SQL string.
"""

import os
import re
import secrets
from datetime import datetime, date

import mysql.connector
from flask import (
    Flask,
    abort,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from mysql.connector import errorcode

from db_util import CapacityError, DatabaseError, execute, query_all, query_one, transaction

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "event-desk-dev-key")

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"[0-9+().\-\s]{7,20}")
STATUSES = ("Confirmed", "Waitlisted", "Cancelled")

# ORDER BY cannot be a query parameter, so only these fixed clauses are allowed.
EVENT_SORTS = {
    "date": "e.EventDate ASC, e.EventName ASC",
    "name": "e.EventName ASC",
    "location": "e.Location ASC, e.EventDate ASC",
}


def _seat_numbers(confirmed, capacity):
    try:
        return int(confirmed), int(capacity)
    except (TypeError, ValueError):
        return 0, 0


def seat_percent(confirmed, capacity):
    """Width of a capacity bar, capped at 100."""
    confirmed, capacity = _seat_numbers(confirmed, capacity)
    if capacity <= 0:
        return 0
    return min(100, round(confirmed * 100 / capacity))


def seats_open(confirmed, capacity):
    confirmed, capacity = _seat_numbers(confirmed, capacity)
    return max(capacity - confirmed, 0)


@app.template_filter("long_date")
def long_date(value):
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.strftime("%b %d, %Y").replace(" 0", " ")
    return value


@app.template_filter("month_abbr")
def month_abbr(value):
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return value.strftime("%b")
    return ""


@app.template_filter("day_num")
def day_num(value):
    if isinstance(value, datetime):
        value = value.date()
    if isinstance(value, date):
        return str(value.day)
    return ""


@app.context_processor
def inject_helpers():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {
        "csrf_token": session["csrf"],
        "seat_percent": seat_percent,
        "seats_open": seats_open,
    }


@app.before_request
def check_csrf():
    if request.method == "POST":
        token = request.form.get("csrf_token", "")
        if not token or token != session.get("csrf"):
            abort(400)


@app.errorhandler(DatabaseError)
def handle_database_error(exc):
    app.logger.exception("Database connection failed")
    return render_template(
        "error.html",
        title="Database connection",
        message=exc.message,
        show_setup=True,
    ), 503


@app.errorhandler(404)
def handle_not_found(_exc):
    return render_template(
        "error.html",
        title="Not found",
        message="That record is not in the database.",
    ), 404


@app.errorhandler(400)
def handle_bad_request(_exc):
    return render_template(
        "error.html",
        title="Form expired",
        message="Reload the page and submit the form again.",
    ), 400


def like_param(term):
    """Turn a search box value into a LIKE pattern, with % and _ treated as text."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_text():
    return request.args.get("q", "").strip()[:100]


def int_arg(name):
    raw = request.args.get(name, "").strip()
    return int(raw) if raw.isdigit() else 0


def form_values(source, keys):
    values = {}
    for key in keys:
        value = source.get(key, "")
        if isinstance(value, datetime):
            value = value.date()
        if isinstance(value, date):
            value = value.isoformat()
        values[key] = "" if value is None else str(value)
    return values


def safe_next(value, fallback):
    if value and value.startswith("/") and not value.startswith("//") and "\\" not in value:
        return value
    return fallback


def duplicate_message(exc, fallback):
    if getattr(exc, "errno", None) == errorcode.ER_DUP_ENTRY:
        return fallback
    return "The database rejected that change."


def is_referenced(exc):
    return getattr(exc, "errno", None) in (
        errorcode.ER_ROW_IS_REFERENCED_2,
        errorcode.ER_ROW_IS_REFERENCED,
    )


def require_text(form, errors, cleaned, key, label, max_length):
    value = form.get(key, "").strip()
    if not value:
        errors[key] = f"Enter {label}."
    elif len(value) > max_length:
        errors[key] = f"Use {max_length} characters or fewer."
    else:
        cleaned[key] = value


def require_email(form, errors, cleaned):
    email = form.get("Email", "").strip().lower()
    if not email:
        errors["Email"] = "Enter an email address."
    elif len(email) > 120 or not EMAIL_RE.match(email):
        errors["Email"] = "Enter a valid email address."
    else:
        cleaned["Email"] = email


def require_date(form, errors, cleaned, key, label):
    raw = form.get(key, "").strip()
    if not raw:
        errors[key] = f"Enter {label}."
        return
    try:
        cleaned[key] = datetime.strptime(raw, "%Y-%m-%d").date()
    except ValueError:
        errors[key] = "Enter a valid date."


def validate_organizer(form):
    errors = {}
    cleaned = {}
    require_text(form, errors, cleaned, "OrganizerName", "an organizer name", 100)
    require_email(form, errors, cleaned)
    phone = re.sub(r"\s+", " ", form.get("PhoneNumber", "")).strip()
    if not phone:
        errors["PhoneNumber"] = "Enter a phone number."
    elif not PHONE_RE.fullmatch(phone):
        errors["PhoneNumber"] = "Use digits, spaces, parentheses, plus signs, or dashes (7 to 20 characters)."
    else:
        cleaned["PhoneNumber"] = phone
    return cleaned, errors


def validate_attendee(form):
    errors = {}
    cleaned = {}
    require_text(form, errors, cleaned, "FirstName", "a first name", 60)
    require_text(form, errors, cleaned, "LastName", "a last name", 60)
    require_email(form, errors, cleaned)
    return cleaned, errors


def validate_event(form, event_id=None):
    errors = {}
    cleaned = {}
    require_text(form, errors, cleaned, "EventName", "an event name", 150)
    require_text(form, errors, cleaned, "Location", "a location", 150)
    require_date(form, errors, cleaned, "EventDate", "an event date")
    raw_capacity = form.get("Capacity", "").strip()
    try:
        capacity = int(raw_capacity)
    except ValueError:
        errors["Capacity"] = "Enter a whole number greater than 0."
    else:
        if capacity < 1 or capacity > 100000:
            errors["Capacity"] = "Enter a capacity from 1 to 100000."
        else:
            cleaned["Capacity"] = capacity
    if event_id is not None and "Capacity" in cleaned:
        seated = query_one(
            """
            SELECT COUNT(*) AS SeatCount
            FROM Registrations
            WHERE EventID = %s AND Status = 'Confirmed'
            """,
            (event_id,),
        )
        if seated and cleaned["Capacity"] < seated["SeatCount"]:
            errors["Capacity"] = (
                f"Capacity cannot be lower than the {seated['SeatCount']} confirmed registrations."
            )
            del cleaned["Capacity"]
    raw_organizer = form.get("OrganizerID", "").strip()
    if not raw_organizer.isdigit():
        errors["OrganizerID"] = "Choose an organizer."
    else:
        organizer = query_one(
            "SELECT OrganizerID FROM Organizers WHERE OrganizerID = %s",
            (int(raw_organizer),),
        )
        if organizer is None:
            errors["OrganizerID"] = "Choose an organizer that exists."
        else:
            cleaned["OrganizerID"] = organizer["OrganizerID"]
    return cleaned, errors


def validate_registration(form):
    errors = {}
    cleaned = {}
    raw_event = form.get("EventID", "").strip()
    raw_attendee = form.get("AttendeeID", "").strip()
    if not raw_event.isdigit():
        errors["EventID"] = "Choose an event."
    else:
        event = query_one(
            "SELECT EventID FROM Events WHERE EventID = %s",
            (int(raw_event),),
        )
        if event is None:
            errors["EventID"] = "Choose an event that exists."
        else:
            cleaned["EventID"] = event["EventID"]
    if not raw_attendee.isdigit():
        errors["AttendeeID"] = "Choose an attendee."
    else:
        attendee = query_one(
            "SELECT AttendeeID FROM Attendees WHERE AttendeeID = %s",
            (int(raw_attendee),),
        )
        if attendee is None:
            errors["AttendeeID"] = "Choose an attendee that exists."
        else:
            cleaned["AttendeeID"] = attendee["AttendeeID"]
    require_date(form, errors, cleaned, "RegistrationDate", "a registration date")
    status = form.get("Status", "").strip()
    if status not in STATUSES:
        errors["Status"] = "Choose Confirmed, Waitlisted, or Cancelled."
    else:
        cleaned["Status"] = status
    return cleaned, errors


def confirmed_count_sql():
    return """
        (SELECT COUNT(*)
         FROM Registrations r
         WHERE r.EventID = e.EventID AND r.Status = 'Confirmed') AS ConfirmedCount
    """


def load_organizers():
    return query_all(
        """
        SELECT OrganizerID, OrganizerName
        FROM Organizers
        ORDER BY OrganizerName
        """
    )


def load_attendees():
    return query_all(
        """
        SELECT AttendeeID, FirstName, LastName, Email
        FROM Attendees
        ORDER BY LastName, FirstName
        """
    )


def save_registration(cleaned):
    """Insert one registration after locking the event and checking capacity."""
    with transaction() as cursor:
        cursor.execute(
            "SELECT EventID, Capacity FROM Events WHERE EventID = %s FOR UPDATE",
            (cleaned["EventID"],),
        )
        event = cursor.fetchone()
        if event is None:
            raise CapacityError("That event no longer exists.")
        if cleaned["Status"] == "Confirmed":
            cursor.execute(
                """
                SELECT COUNT(*) AS SeatCount
                FROM Registrations
                WHERE EventID = %s AND Status = 'Confirmed'
                FOR UPDATE
                """,
                (cleaned["EventID"],),
            )
            seats = cursor.fetchone()["SeatCount"]
            if seats >= event["Capacity"]:
                raise CapacityError(
                    "That event has no confirmed seats left. Choose Waitlisted or Cancelled."
                )
        cursor.execute(
            """
            INSERT INTO Registrations (EventID, AttendeeID, RegistrationDate, Status)
            VALUES (%s, %s, %s, %s)
            """,
            (
                cleaned["EventID"],
                cleaned["AttendeeID"],
                cleaned["RegistrationDate"],
                cleaned["Status"],
            ),
        )
        return cursor.lastrowid


def update_registration_status(registration_id, status):
    with transaction() as cursor:
        cursor.execute(
            """
            SELECT RegistrationID, EventID, Status
            FROM Registrations
            WHERE RegistrationID = %s
            FOR UPDATE
            """,
            (registration_id,),
        )
        current = cursor.fetchone()
        if current is None:
            return False
        if status == "Confirmed" and current["Status"] != "Confirmed":
            cursor.execute(
                "SELECT Capacity FROM Events WHERE EventID = %s FOR UPDATE",
                (current["EventID"],),
            )
            event = cursor.fetchone()
            cursor.execute(
                """
                SELECT COUNT(*) AS SeatCount
                FROM Registrations
                WHERE EventID = %s AND Status = 'Confirmed'
                FOR UPDATE
                """,
                (current["EventID"],),
            )
            if cursor.fetchone()["SeatCount"] >= event["Capacity"]:
                raise CapacityError(
                    "That event has no confirmed seats left, so this registration stays as it is."
                )
        cursor.execute(
            "UPDATE Registrations SET Status = %s WHERE RegistrationID = %s",
            (status, registration_id),
        )
        return True


# ---------------------------------------------------------------------------
# Dashboard
# ---------------------------------------------------------------------------


@app.route("/")
def dashboard():
    counts = query_one(
        """
        SELECT
          (SELECT COUNT(*) FROM Organizers) AS Organizers,
          (SELECT COUNT(*) FROM Events) AS Events,
          (SELECT COUNT(*) FROM Attendees) AS Attendees,
          (SELECT COUNT(*) FROM Registrations) AS Registrations
        """
    )
    upcoming = query_all(
        f"""
        SELECT e.EventID, e.EventName, e.EventDate, e.Location, e.Capacity,
               o.OrganizerName, {confirmed_count_sql()}
        FROM Events e
        JOIN Organizers o ON o.OrganizerID = e.OrganizerID
        WHERE e.EventDate >= CURDATE()
        ORDER BY e.EventDate ASC, e.EventName ASC
        LIMIT 6
        """
    )
    latest = query_all(
        """
        SELECT r.RegistrationID, r.RegistrationDate, r.Status,
               e.EventName, a.FirstName, a.LastName
        FROM Registrations r
        JOIN Events e ON e.EventID = r.EventID
        JOIN Attendees a ON a.AttendeeID = r.AttendeeID
        ORDER BY r.RegistrationDate DESC, r.RegistrationID DESC
        LIMIT 6
        """
    )
    return render_template(
        "dashboard.html",
        active="home",
        today=date.today(),
        counts=counts,
        upcoming=upcoming,
        latest=latest,
    )


# ---------------------------------------------------------------------------
# Events
# ---------------------------------------------------------------------------


@app.route("/events")
def events():
    q = search_text()
    organizer_id = int_arg("organizer")
    sort = request.args.get("sort", "date")
    if sort not in EVENT_SORTS:
        sort = "date"
    clauses = ["1 = 1"]
    params = []
    if q:
        like = like_param(q)
        clauses.append("(e.EventName LIKE %s OR e.Location LIKE %s)")
        params.extend([like, like])
    if organizer_id:
        clauses.append("e.OrganizerID = %s")
        params.append(organizer_id)
    rows = query_all(
        f"""
        SELECT e.EventID, e.EventName, e.EventDate, e.Location, e.Capacity,
               o.OrganizerName, {confirmed_count_sql()}
        FROM Events e
        JOIN Organizers o ON o.OrganizerID = e.OrganizerID
        WHERE {' AND '.join(clauses)}
        ORDER BY {EVENT_SORTS[sort]}
        """,
        params,
    )
    return render_template(
        "events.html",
        active="events",
        events=rows,
        organizers=load_organizers(),
        q=q,
        organizer_id=organizer_id,
        sort=sort,
    )


@app.route("/events/new", methods=["GET", "POST"])
def event_new():
    organizers = load_organizers()
    form = form_values(request.form, ["EventName", "EventDate", "Location", "Capacity", "OrganizerID"])
    errors = {}
    if request.method == "POST":
        cleaned, errors = validate_event(request.form)
        if not errors:
            new_id = execute(
                """
                INSERT INTO Events (OrganizerID, EventName, EventDate, Location, Capacity)
                VALUES (%s, %s, %s, %s, %s)
                """,
                (
                    cleaned["OrganizerID"],
                    cleaned["EventName"],
                    cleaned["EventDate"],
                    cleaned["Location"],
                    cleaned["Capacity"],
                ),
            )
            flash("Event added.", "success")
            return redirect(url_for("event_detail", event_id=new_id))
    return render_template(
        "event_form.html",
        active="events",
        title="Add an event",
        form_action=url_for("event_new"),
        submit_label="Add event",
        form=form,
        errors=errors,
        organizers=organizers,
    )


@app.route("/events/<int:event_id>")
def event_detail(event_id):
    event = query_one(
        f"""
        SELECT e.EventID, e.OrganizerID, e.EventName, e.EventDate, e.Location, e.Capacity,
               o.OrganizerName, o.Email AS OrganizerEmail, {confirmed_count_sql()}
        FROM Events e
        JOIN Organizers o ON o.OrganizerID = e.OrganizerID
        WHERE e.EventID = %s
        """,
        (event_id,),
    )
    if event is None:
        abort(404)
    registrations = query_all(
        """
        SELECT r.RegistrationID, r.RegistrationDate, r.Status,
               a.AttendeeID, a.FirstName, a.LastName, a.Email
        FROM Registrations r
        JOIN Attendees a ON a.AttendeeID = r.AttendeeID
        WHERE r.EventID = %s
        ORDER BY FIELD(r.Status, 'Confirmed', 'Waitlisted', 'Cancelled'),
                 a.LastName, a.FirstName
        """,
        (event_id,),
    )
    return render_template(
        "event_detail.html",
        active="events",
        event=event,
        registrations=registrations,
        statuses=STATUSES,
    )


@app.route("/events/<int:event_id>/edit", methods=["GET", "POST"])
def event_edit(event_id):
    existing = query_one(
        """
        SELECT EventID, OrganizerID, EventName, EventDate, Location, Capacity
        FROM Events
        WHERE EventID = %s
        """,
        (event_id,),
    )
    if existing is None:
        abort(404)
    if request.method == "POST":
        form = form_values(request.form, ["EventName", "EventDate", "Location", "Capacity", "OrganizerID"])
        cleaned, errors = validate_event(request.form, event_id)
        if not errors:
            execute(
                """
                UPDATE Events
                SET OrganizerID = %s, EventName = %s, EventDate = %s,
                    Location = %s, Capacity = %s
                WHERE EventID = %s
                """,
                (
                    cleaned["OrganizerID"],
                    cleaned["EventName"],
                    cleaned["EventDate"],
                    cleaned["Location"],
                    cleaned["Capacity"],
                    event_id,
                ),
            )
            flash("Event updated.", "success")
            return redirect(url_for("event_detail", event_id=event_id))
    else:
        form = form_values(existing, ["EventName", "EventDate", "Location", "Capacity", "OrganizerID"])
        errors = {}
    return render_template(
        "event_form.html",
        active="events",
        title="Edit event",
        form_action=url_for("event_edit", event_id=event_id),
        submit_label="Save changes",
        form=form,
        errors=errors,
        organizers=load_organizers(),
    )


@app.route("/events/<int:event_id>/delete", methods=["POST"])
def event_delete(event_id):
    try:
        execute("DELETE FROM Events WHERE EventID = %s", (event_id,))
    except mysql.connector.IntegrityError as exc:
        if is_referenced(exc):
            flash("Remove this event's registrations before deleting it.", "error")
            return redirect(url_for("event_detail", event_id=event_id))
        flash(duplicate_message(exc, "That event could not be deleted."), "error")
        return redirect(url_for("events"))
    flash("Event deleted.", "success")
    return redirect(url_for("events"))


@app.route("/api/events/<int:event_id>/availability")
def event_availability(event_id):
    """JSON used by the registration form to show open seats without a reload."""
    row = query_one(
        f"""
        SELECT e.EventID, e.EventName, e.Capacity, {confirmed_count_sql()}
        FROM Events e
        WHERE e.EventID = %s
        """,
        (event_id,),
    )
    if row is None:
        return jsonify({"error": "Event not found."}), 404
    confirmed = int(row["ConfirmedCount"])
    capacity = int(row["Capacity"])
    return jsonify(
        {
            "event_id": row["EventID"],
            "name": row["EventName"],
            "capacity": capacity,
            "confirmed": confirmed,
            "remaining": max(capacity - confirmed, 0),
        }
    )


# ---------------------------------------------------------------------------
# Organizers
# ---------------------------------------------------------------------------


@app.route("/organizers")
def organizers():
    q = search_text()
    clauses = ["1 = 1"]
    params = []
    if q:
        like = like_param(q)
        clauses.append("(o.OrganizerName LIKE %s OR o.Email LIKE %s)")
        params.extend([like, like])
    rows = query_all(
        f"""
        SELECT o.OrganizerID, o.OrganizerName, o.Email, o.PhoneNumber,
               COUNT(e.EventID) AS EventCount
        FROM Organizers o
        LEFT JOIN Events e ON e.OrganizerID = o.OrganizerID
        WHERE {' AND '.join(clauses)}
        GROUP BY o.OrganizerID, o.OrganizerName, o.Email, o.PhoneNumber
        ORDER BY o.OrganizerName
        """,
        params,
    )
    return render_template("organizers.html", active="organizers", organizers=rows, q=q)


@app.route("/organizers/new", methods=["GET", "POST"])
def organizer_new():
    form = form_values(request.form, ["OrganizerName", "Email", "PhoneNumber"])
    errors = {}
    if request.method == "POST":
        cleaned, errors = validate_organizer(request.form)
        if not errors:
            try:
                new_id = execute(
                    """
                    INSERT INTO Organizers (OrganizerName, Email, PhoneNumber)
                    VALUES (%s, %s, %s)
                    """,
                    (cleaned["OrganizerName"], cleaned["Email"], cleaned["PhoneNumber"]),
                )
            except mysql.connector.IntegrityError as exc:
                errors["Email"] = duplicate_message(exc, "That email is already used by an organizer.")
            else:
                flash("Organizer added.", "success")
                return redirect(url_for("organizer_edit", organizer_id=new_id))
    return render_template(
        "organizer_form.html",
        active="organizers",
        title="Add an organizer",
        form_action=url_for("organizer_new"),
        submit_label="Add organizer",
        form=form,
        errors=errors,
    )


@app.route("/organizers/<int:organizer_id>/edit", methods=["GET", "POST"])
def organizer_edit(organizer_id):
    existing = query_one(
        """
        SELECT OrganizerID, OrganizerName, Email, PhoneNumber
        FROM Organizers
        WHERE OrganizerID = %s
        """,
        (organizer_id,),
    )
    if existing is None:
        abort(404)
    errors = {}
    if request.method == "POST":
        form = form_values(request.form, ["OrganizerName", "Email", "PhoneNumber"])
        cleaned, errors = validate_organizer(request.form)
        if not errors:
            try:
                execute(
                    """
                    UPDATE Organizers
                    SET OrganizerName = %s, Email = %s, PhoneNumber = %s
                    WHERE OrganizerID = %s
                    """,
                    (
                        cleaned["OrganizerName"],
                        cleaned["Email"],
                        cleaned["PhoneNumber"],
                        organizer_id,
                    ),
                )
            except mysql.connector.IntegrityError as exc:
                errors["Email"] = duplicate_message(exc, "That email is already used by an organizer.")
            else:
                flash("Organizer updated.", "success")
                return redirect(url_for("organizers"))
    else:
        form = form_values(existing, ["OrganizerName", "Email", "PhoneNumber"])
    return render_template(
        "organizer_form.html",
        active="organizers",
        title="Edit organizer",
        form_action=url_for("organizer_edit", organizer_id=organizer_id),
        submit_label="Save changes",
        form=form,
        errors=errors,
    )


@app.route("/organizers/<int:organizer_id>/delete", methods=["POST"])
def organizer_delete(organizer_id):
    try:
        execute("DELETE FROM Organizers WHERE OrganizerID = %s", (organizer_id,))
    except mysql.connector.IntegrityError as exc:
        if is_referenced(exc):
            flash("Reassign or delete this organizer's events before deleting the organizer.", "error")
        else:
            flash(duplicate_message(exc, "That organizer could not be deleted."), "error")
        return redirect(url_for("organizers"))
    flash("Organizer deleted.", "success")
    return redirect(url_for("organizers"))


# ---------------------------------------------------------------------------
# Attendees
# ---------------------------------------------------------------------------


@app.route("/attendees")
def attendees():
    q = search_text()
    clauses = ["1 = 1"]
    params = []
    if q:
        like = like_param(q)
        clauses.append("(a.FirstName LIKE %s OR a.LastName LIKE %s OR a.Email LIKE %s)")
        params.extend([like, like, like])
    rows = query_all(
        f"""
        SELECT a.AttendeeID, a.FirstName, a.LastName, a.Email,
               COUNT(r.RegistrationID) AS RegistrationCount
        FROM Attendees a
        LEFT JOIN Registrations r ON r.AttendeeID = a.AttendeeID
        WHERE {' AND '.join(clauses)}
        GROUP BY a.AttendeeID, a.FirstName, a.LastName, a.Email
        ORDER BY a.LastName, a.FirstName
        """,
        params,
    )
    return render_template("attendees.html", active="attendees", attendees=rows, q=q)


@app.route("/attendees/new", methods=["GET", "POST"])
def attendee_new():
    form = form_values(request.form, ["FirstName", "LastName", "Email"])
    errors = {}
    if request.method == "POST":
        cleaned, errors = validate_attendee(request.form)
        if not errors:
            try:
                new_id = execute(
                    """
                    INSERT INTO Attendees (FirstName, LastName, Email)
                    VALUES (%s, %s, %s)
                    """,
                    (cleaned["FirstName"], cleaned["LastName"], cleaned["Email"]),
                )
            except mysql.connector.IntegrityError as exc:
                errors["Email"] = duplicate_message(exc, "That email is already used by an attendee.")
            else:
                flash("Attendee added.", "success")
                return redirect(url_for("attendee_edit", attendee_id=new_id))
    return render_template(
        "attendee_form.html",
        active="attendees",
        title="Add an attendee",
        form_action=url_for("attendee_new"),
        submit_label="Add attendee",
        form=form,
        errors=errors,
    )


@app.route("/attendees/<int:attendee_id>/edit", methods=["GET", "POST"])
def attendee_edit(attendee_id):
    existing = query_one(
        """
        SELECT AttendeeID, FirstName, LastName, Email
        FROM Attendees
        WHERE AttendeeID = %s
        """,
        (attendee_id,),
    )
    if existing is None:
        abort(404)
    errors = {}
    if request.method == "POST":
        form = form_values(request.form, ["FirstName", "LastName", "Email"])
        cleaned, errors = validate_attendee(request.form)
        if not errors:
            try:
                execute(
                    """
                    UPDATE Attendees
                    SET FirstName = %s, LastName = %s, Email = %s
                    WHERE AttendeeID = %s
                    """,
                    (
                        cleaned["FirstName"],
                        cleaned["LastName"],
                        cleaned["Email"],
                        attendee_id,
                    ),
                )
            except mysql.connector.IntegrityError as exc:
                errors["Email"] = duplicate_message(exc, "That email is already used by an attendee.")
            else:
                flash("Attendee updated.", "success")
                return redirect(url_for("attendees"))
    else:
        form = form_values(existing, ["FirstName", "LastName", "Email"])
    return render_template(
        "attendee_form.html",
        active="attendees",
        title="Edit attendee",
        form_action=url_for("attendee_edit", attendee_id=attendee_id),
        submit_label="Save changes",
        form=form,
        errors=errors,
    )


@app.route("/attendees/<int:attendee_id>/delete", methods=["POST"])
def attendee_delete(attendee_id):
    try:
        execute("DELETE FROM Attendees WHERE AttendeeID = %s", (attendee_id,))
    except mysql.connector.IntegrityError as exc:
        if is_referenced(exc):
            flash("Remove this attendee's registrations before deleting the attendee.", "error")
        else:
            flash(duplicate_message(exc, "That attendee could not be deleted."), "error")
        return redirect(url_for("attendees"))
    flash("Attendee deleted.", "success")
    return redirect(url_for("attendees"))


# ---------------------------------------------------------------------------
# Registrations
# ---------------------------------------------------------------------------


@app.route("/registrations")
def registrations():
    q = search_text()
    event_id = int_arg("event")
    status = request.args.get("status", "").strip()
    if status not in STATUSES:
        status = ""
    clauses = ["1 = 1"]
    params = []
    if q:
        like = like_param(q)
        clauses.append("(a.FirstName LIKE %s OR a.LastName LIKE %s OR a.Email LIKE %s OR e.EventName LIKE %s)")
        params.extend([like, like, like, like])
    if event_id:
        clauses.append("r.EventID = %s")
        params.append(event_id)
    if status:
        clauses.append("r.Status = %s")
        params.append(status)
    rows = query_all(
        f"""
        SELECT r.RegistrationID, r.RegistrationDate, r.Status,
               e.EventID, e.EventName, a.AttendeeID, a.FirstName, a.LastName, a.Email
        FROM Registrations r
        JOIN Events e ON e.EventID = r.EventID
        JOIN Attendees a ON a.AttendeeID = r.AttendeeID
        WHERE {' AND '.join(clauses)}
        ORDER BY r.RegistrationDate DESC, r.RegistrationID DESC
        """,
        params,
    )
    return render_template(
        "registrations.html",
        active="registrations",
        registrations=rows,
        events=query_all("SELECT EventID, EventName FROM Events ORDER BY EventDate, EventName"),
        q=q,
        event_id=event_id,
        status=status,
        statuses=STATUSES,
    )


@app.route("/registrations/new", methods=["GET", "POST"])
def registration_new():
    events = query_all(
        """
        SELECT EventID, EventName, EventDate
        FROM Events
        ORDER BY EventDate, EventName
        """
    )
    attendees = load_attendees()
    if request.method == "POST":
        form = form_values(
            request.form,
            ["EventID", "AttendeeID", "RegistrationDate", "Status"],
        )
    else:
        form = {
            "EventID": request.args.get("event", ""),
            "AttendeeID": request.args.get("attendee", ""),
            "RegistrationDate": date.today().isoformat(),
            "Status": "Confirmed",
        }
    errors = {}
    if request.method == "POST":
        cleaned, errors = validate_registration(request.form)
        if not errors:
            try:
                new_id = save_registration(cleaned)
            except CapacityError as exc:
                errors["Status"] = str(exc)
            except mysql.connector.IntegrityError as exc:
                if getattr(exc, "errno", None) == errorcode.ER_DUP_ENTRY:
                    errors["form"] = "That attendee is already registered for this event."
                else:
                    errors["form"] = "The registration could not be saved."
            else:
                flash("Attendee registered.", "success")
                return redirect(url_for("event_detail", event_id=cleaned["EventID"]) + f"#registration-{new_id}")
    return render_template(
        "registration_form.html",
        active="registrations",
        form=form,
        errors=errors,
        events=events,
        attendees=attendees,
        statuses=STATUSES,
    )


@app.route("/registrations/<int:registration_id>/status", methods=["POST"])
def registration_status(registration_id):
    status = request.form.get("Status", "").strip()
    nxt = safe_next(request.form.get("next"), url_for("registrations"))
    if status not in STATUSES:
        flash("Choose a valid status.", "error")
        return redirect(nxt)
    try:
        found = update_registration_status(registration_id, status)
    except CapacityError as exc:
        flash(str(exc), "error")
        return redirect(nxt)
    if not found:
        abort(404)
    flash("Registration updated.", "success")
    return redirect(nxt)


@app.route("/registrations/<int:registration_id>/delete", methods=["POST"])
def registration_delete(registration_id):
    nxt = safe_next(request.form.get("next"), url_for("registrations"))
    execute("DELETE FROM Registrations WHERE RegistrationID = %s", (registration_id,))
    flash("Registration deleted.", "success")
    return redirect(nxt)


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=int(os.environ.get("PORT", "5050")),
        debug=True,
    )
