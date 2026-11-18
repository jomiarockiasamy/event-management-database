"""Database connection helpers.

The presentation layer never opens MySQL itself. Flask routes call these
helpers, and the helpers talk to MySQL through MySQL Connector/Python.
SQL text stays in app.py so each query is visible next to the feature
that uses it.
"""

import os
from contextlib import contextmanager

import mysql.connector
from mysql.connector import errorcode


class DatabaseError(Exception):
    """Raised when the application cannot reach MySQL."""

    def __init__(self, message):
        super().__init__(message)
        self.message = message


class CapacityError(Exception):
    """Raised when a confirmed seat is requested and the event is full."""


def db_config():
    """Read connection settings from the environment, with local defaults."""
    return {
        "host": os.environ.get("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.environ.get("MYSQL_PORT", "3306")),
        "user": os.environ.get("MYSQL_USER", "root"),
        "password": os.environ.get("MYSQL_PASSWORD", ""),
        "database": os.environ.get("MYSQL_DATABASE", "event_management"),
        "charset": "utf8mb4",
        "connection_timeout": 5,
    }


def connect():
    """Open one MySQL connection.

    A connection error is turned into DatabaseError so the page can explain
    how to start MySQL instead of showing a stack trace. The password is
    never included in that message.
    """
    try:
        return mysql.connector.connect(**db_config())
    except mysql.connector.Error as exc:
        if exc.errno in (
            errorcode.CR_CONN_HOST_ERROR,
            errorcode.CR_CONNECTION_ERROR,
            errorcode.CR_UNKNOWN_HOST,
            errorcode.ER_ACCESS_DENIED_ERROR,
            errorcode.ER_BAD_DB_ERROR,
            2003,
            2002,
        ):
            raise DatabaseError(
                "The application could not connect to MySQL. Start MySQL, "
                "run db/create_schema.sql and db/initialize_data.sql, then "
                "check MYSQL_HOST, MYSQL_PORT, MYSQL_USER, and MYSQL_PASSWORD."
            ) from exc
        raise DatabaseError(
            "MySQL rejected the connection. Check the database settings and try again."
        ) from exc


def query_all(sql, params=()):
    """Run a SELECT and return a list of dictionaries."""
    conn = connect()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchall()
    finally:
        conn.close()


def query_one(sql, params=()):
    """Run a SELECT that should return one row, or None."""
    conn = connect()
    try:
        cursor = conn.cursor(dictionary=True)
        cursor.execute(sql, params)
        return cursor.fetchone()
    finally:
        conn.close()


def execute(sql, params=()):
    """Run INSERT, UPDATE, or DELETE and commit. Returns the new id when there is one."""
    conn = connect()
    try:
        cursor = conn.cursor()
        cursor.execute(sql, params)
        conn.commit()
        return cursor.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


@contextmanager
def transaction():
    """Run several statements in one transaction.

    Used when registering an attendee: the event row is locked, the
    confirmed count is checked, and then the insert is committed. If the
    event is full, or MySQL rejects the row, nothing is saved.
    """
    conn = connect()
    try:
        cursor = conn.cursor(dictionary=True)
        try:
            yield cursor
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
    finally:
        conn.close()
