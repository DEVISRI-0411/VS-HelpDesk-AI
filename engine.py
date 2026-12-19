
import json
from datetime import datetime, timedelta, timezone

from db import get_connection
from nlp import TicketClassifier, SimpleTfidf, cosine_similarity
from seed import TRAINING_TICKETS


# Train the classifier using the 25 labelled examples.
CLASSIFIER = TicketClassifier(TRAINING_TICKETS)

# Train a separate vectorizer for duplicate detection.
DUPLICATE_VECTORIZER = SimpleTfidf()
DUPLICATE_VECTORIZER.fit(
    [ticket["text"] for ticket in TRAINING_TICKETS]
)


SLA_HOURS = {
    "P1": 4,
    "P2": 24,
    "P3": 72
}

VALID_CATEGORIES = {
    "billing",
    "login",
    "bug",
    "feature_request",
    "other"
}


def current_time():
    return datetime.now(timezone.utc)


def parse_time(value):
    parsed = datetime.fromisoformat(value)

    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)

    return parsed.astimezone(timezone.utc)


def classify_ticket(text):
    return CLASSIFIER.predict(text)


def detect_duplicate(text, customer_id, cursor):
    """Compare a new ticket with the customer's open tickets."""

    new_vector = DUPLICATE_VECTORIZER.transform_one(text)

    cursor.execute(
        """
        SELECT id, ticket_text
        FROM tickets
        WHERE customer_id = ? AND status = 'open'
        """,
        (customer_id,)
    )

    for existing in cursor.fetchall():
        old_vector = DUPLICATE_VECTORIZER.transform_one(
            existing["ticket_text"]
        )

        similarity = cosine_similarity(new_vector, old_vector)

        if similarity >= 0.80:
            return existing["id"]

    return None


def calculate_priority(text, category, customer_tier, open_count):
    """Apply the priority rules in the required order."""

    lower_text = text.lower()

    if "refund" in lower_text or "charged twice" in lower_text:
        priority = "P1"

    elif category == "login" and customer_tier.lower() == "gold":
        priority = "P1"

    elif category == "bug":
        priority = "P2"

    else:
        priority = "P3"

    # Escalate one level for customers with at least 3 open tickets.
    if open_count >= 3:
        if priority == "P3":
            priority = "P2"
        elif priority == "P2":
            priority = "P1"

    return priority


def find_available_agent(category, cursor):
    """Find a skilled agent with fewer than 4 open tickets."""

    cursor.execute("SELECT * FROM agents ORDER BY id ASC")
    agents = cursor.fetchall()

    candidates = []

    for agent in agents:
        skills = json.loads(agent["skills"])

        if category not in skills:
            continue

        cursor.execute(
            """
            SELECT COUNT(*) FROM tickets
            WHERE agent_id = ? AND status = 'open'
            """,
            (agent["id"],)
        )

        open_load = cursor.fetchone()[0]

        if open_load < agent["max_tickets"]:
            candidates.append((open_load, agent["id"]))

    if not candidates:
        return None

    # Fewest open tickets first, then lowest agent ID.
    candidates.sort(key=lambda item: (item[0], item[1]))

    return candidates[0][1]


def create_ticket(customer_id, text, now=None):
    """Classify, validate, prioritise and route a new ticket."""

    text = text.strip()

    if not text:
        raise ValueError("Ticket text cannot be empty")

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT * FROM customers WHERE id = ?",
            (customer_id,)
        )

        customer = cursor.fetchone()

        if customer is None:
            raise ValueError("Customer not found")

        duplicate_id = detect_duplicate(text, customer_id, cursor)

        if duplicate_id is not None:
            connection.rollback()
            return {
                "duplicate": True,
                "existing_ticket_id": duplicate_id
            }

        category, similarity = classify_ticket(text)

        cursor.execute(
            """
            SELECT COUNT(*) FROM tickets
            WHERE customer_id = ? AND status = 'open'
            """,
            (customer_id,)
        )

        open_count = cursor.fetchone()[0]

        priority = calculate_priority(
            text,
            category,
            customer["tier"],
            open_count
        )

        agent_id = find_available_agent(category, cursor)

        status = "open" if agent_id is not None else "queued"

        created = now or current_time()

        if isinstance(created, str):
            created = parse_time(created)

        deadline = created + timedelta(hours=SLA_HOURS[priority])

        cursor.execute(
            """
            INSERT INTO tickets (
                customer_id, ticket_text, category, similarity,
                priority, status, agent_id, created_at, sla_deadline
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                customer_id,
                text,
                category,
                similarity,
                priority,
                status,
                agent_id,
                created.isoformat(),
                deadline.isoformat()
            )
        )

        ticket_id = cursor.lastrowid

        connection.commit()

        return {
            "id": ticket_id,
            "customer_id": customer_id,
            "ticket_text": text,
            "category": category,
            "similarity": round(similarity, 4),
            "priority": priority,
            "status": status,
            "agent_id": agent_id,
            "created_at": created.isoformat(),
            "sla_deadline": deadline.isoformat()
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def close_ticket(ticket_id, now=None):
    """Close an open ticket and promote the oldest matching queued ticket."""

    connection = get_connection()
    cursor = connection.cursor()

    try:
        cursor.execute(
            "SELECT * FROM tickets WHERE id = ?",
            (ticket_id,)
        )

        ticket = cursor.fetchone()

        if ticket is None:
            raise ValueError("Ticket not found")

        if ticket["status"] != "open":
            raise ValueError("Only open tickets can be closed")

        closed = now or current_time()

        if isinstance(closed, str):
            closed = parse_time(closed)

        cursor.execute(
            """
            UPDATE tickets
            SET status = 'closed', closed_at = ?
            WHERE id = ?
            """,
            (closed.isoformat(), ticket_id)
        )

        promoted_ticket_id = None

        if ticket["agent_id"] is not None:
            cursor.execute(
                """
                SELECT id FROM tickets
                WHERE status = 'queued' AND category = ?
                ORDER BY created_at ASC, id ASC
                LIMIT 1
                """,
                (ticket["category"],)
            )

            queued_ticket = cursor.fetchone()

            if queued_ticket is not None:
                promoted_ticket_id = queued_ticket["id"]

                cursor.execute(
                    """
                    UPDATE tickets
                    SET status = 'open', agent_id = ?
                    WHERE id = ? AND status = 'queued'
                    """,
                    (ticket["agent_id"], promoted_ticket_id)
                )

        connection.commit()

        return {
            "closed_ticket_id": ticket_id,
            "promoted_ticket_id": promoted_ticket_id
        }

    except Exception:
        connection.rollback()
        raise

    finally:
        connection.close()


def get_ticket(ticket_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM tickets WHERE id = ?",
        (ticket_id,)
    )

    ticket = cursor.fetchone()
    connection.close()

    return dict(ticket) if ticket else None


def get_agent_load():
    """Return each agent's current open-ticket load."""

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT * FROM agents ORDER BY id ASC")
    agents = cursor.fetchall()

    result = []

    for agent in agents:
        cursor.execute(
            """
            SELECT COUNT(*) FROM tickets
            WHERE agent_id = ? AND status = 'open'
            """,
            (agent["id"],)
        )

        load = cursor.fetchone()[0]

        result.append({
            "agent_id": agent["id"],
            "name": agent["name"],
            "skills": json.loads(agent["skills"]),
            "open_tickets": load,
            "max_tickets": agent["max_tickets"]
        })

    connection.close()

    return result


def get_breached_tickets(now=None):
    """Return open tickets whose SLA deadline is strictly before now."""

    reference_time = now or current_time()

    if isinstance(reference_time, str):
        reference_time = parse_time(reference_time)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT * FROM tickets
        WHERE status = 'open'
          AND sla_deadline < ?
        ORDER BY sla_deadline ASC, id ASC
        """,
        (reference_time.isoformat(),)
    )

    tickets = [dict(row) for row in cursor.fetchall()]

    connection.close()

    return tickets


def get_stats():
    """Return overall ticket statistics."""

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("SELECT COUNT(*) FROM tickets")
    total = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM tickets WHERE status = 'open'"
    )
    open_count = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM tickets WHERE status = 'queued'"
    )
    queued = cursor.fetchone()[0]

    cursor.execute(
        "SELECT COUNT(*) FROM tickets WHERE status = 'closed'"
    )
    closed = cursor.fetchone()[0]

    cursor.execute(
        """
        SELECT priority, COUNT(*) AS count
        FROM tickets
        GROUP BY priority
        """
    )

    priority_counts = {
        row["priority"]: row["count"]
        for row in cursor.fetchall()
    }

    cursor.execute(
        """
        SELECT category, COUNT(*) AS count
        FROM tickets
        GROUP BY category
        """
    )

    category_counts = {
        row["category"]: row["count"]
        for row in cursor.fetchall()
    }

    connection.close()

    return {
        "total_tickets": total,
        "open_tickets": open_count,
        "queued_tickets": queued,
        "closed_tickets": closed,
        "priority_counts": priority_counts,
        "category_counts": category_counts
    }
