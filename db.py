
import sqlite3
from pathlib import Path

# Store the database in the main project folder.
DB_PATH = Path(__file__).with_name("tickets.db")


def get_connection():
    """
    Create and return a connection to the SQLite database.
    """

    connection = sqlite3.connect(DB_PATH)

    # Enable foreign key checking.
    connection.execute("PRAGMA foreign_keys = ON")

    # Return rows that can be accessed using column names.
    connection.row_factory = sqlite3.Row

    return connection


def init_db(reset=False):
    """
    Create all three database tables.

    reset=True deletes existing tables and recreates them.
    """

    connection = get_connection()
    cursor = connection.cursor()

    if reset:
        cursor.execute("DROP TABLE IF EXISTS tickets")
        cursor.execute("DROP TABLE IF EXISTS agents")
        cursor.execute("DROP TABLE IF EXISTS customers")

    # 1. CUSTOMERS TABLE
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            tier TEXT NOT NULL
        )
    """)

    # 2. AGENTS TABLE
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            skills TEXT NOT NULL,
            max_tickets INTEGER NOT NULL DEFAULT 4
        )
    """)

    # 3. TICKETS TABLE
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            ticket_text TEXT NOT NULL,
            category TEXT NOT NULL,
            similarity REAL NOT NULL DEFAULT 0,
            priority TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'queued',
            agent_id INTEGER,
            created_at TEXT NOT NULL,
            sla_deadline TEXT NOT NULL,
            closed_at TEXT,

            FOREIGN KEY (customer_id) REFERENCES customers(id),
            FOREIGN KEY (agent_id) REFERENCES agents(id)
        )
    """)

    # Improve searches by customer and ticket status.
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_tickets_customer_status
        ON tickets(customer_id, status)
    """)

    connection.commit()
    connection.close()

    print("Database and tables created successfully!")


if __name__ == "__main__":
    init_db()
