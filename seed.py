
import json
from db import get_connection


# 25 labelled tickets: 5 examples per category.
TRAINING_TICKETS = [
    # BILLING
    {"text": "I was charged twice for my subscription", "category": "billing"},
    {"text": "I need a refund for my payment", "category": "billing"},
    {"text": "My invoice shows an incorrect amount", "category": "billing"},
    {"text": "Payment failed but money was deducted", "category": "billing"},
    {"text": "Please update my billing information", "category": "billing"},

    # LOGIN
    {"text": "I cannot login to my account", "category": "login"},
    {"text": "I forgot my password and cannot sign in", "category": "login"},
    {"text": "The login page rejects my credentials", "category": "login"},
    {"text": "I am not receiving the OTP to login", "category": "login"},
    {"text": "My account is locked after several attempts", "category": "login"},

    # BUG
    {"text": "The application crashes when I open it", "category": "bug"},
    {"text": "The dashboard displays an error message", "category": "bug"},
    {"text": "The page freezes when I click submit", "category": "bug"},
    {"text": "I found a software bug in the application", "category": "bug"},
    {"text": "The application is loading incorrectly", "category": "bug"},

    # FEATURE REQUEST
    {"text": "Please add dark mode to the application", "category": "feature_request"},
    {"text": "I want an option to download reports", "category": "feature_request"},
    {"text": "Please introduce a mobile application", "category": "feature_request"},
    {"text": "Add search filters to the dashboard", "category": "feature_request"},
    {"text": "I would like an export to Excel feature", "category": "feature_request"},

    # OTHER
    {"text": "I have a general question about your services", "category": "other"},
    {"text": "Where can I find your office address", "category": "other"},
    {"text": "I need information about your company", "category": "other"},
    {"text": "Please explain your support process", "category": "other"},
    {"text": "I want to know your business hours", "category": "other"},
]


CUSTOMERS = [
    ("Arun", "gold"),
    ("Priya", "silver"),
    ("Rahul", "bronze"),
    ("Divya", "gold"),
    ("Karthik", "silver"),
    ("Meena", "bronze"),
]


AGENTS = [
    ("Agent_1", ["billing", "login"]),
    ("Agent_2", ["bug", "feature_request"]),
    ("Agent_3", ["billing", "bug", "other"]),
    ("Agent_4", ["login", "feature_request", "other"]),
]


def seed_database():
    """Insert initial customers and agents into SQLite."""

    connection = get_connection()
    cursor = connection.cursor()

    # Insert customers only when the table is empty.
    cursor.execute("SELECT COUNT(*) FROM customers")

    if cursor.fetchone()[0] == 0:
        cursor.executemany(
            "INSERT INTO customers (name, tier) VALUES (?, ?)",
            CUSTOMERS
        )

    # Insert agents only when the table is empty.
    cursor.execute("SELECT COUNT(*) FROM agents")

    if cursor.fetchone()[0] == 0:
        agent_data = [
            (name, json.dumps(skills), 4)
            for name, skills in AGENTS
        ]

        cursor.executemany(
            """
            INSERT INTO agents (name, skills, max_tickets)
            VALUES (?, ?, ?)
            """,
            agent_data
        )

    connection.commit()
    connection.close()

    print("Seed data inserted successfully!")


if __name__ == "__main__":
    seed_database()
