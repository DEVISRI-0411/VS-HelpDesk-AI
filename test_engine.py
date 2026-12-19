
import pytest
from fastapi.testclient import TestClient

from app import app
from db import get_connection, init_db
from seed import seed_database, TRAINING_TICKETS
from nlp import TicketClassifier, cosine_similarity
from engine import (
    create_ticket,
    close_ticket,
    get_ticket,
    get_agent_load,
    get_breached_tickets,
    get_stats,
    calculate_priority,
)


@pytest.fixture
def client():
    """Start every test with a clean database."""
    init_db(reset=True)
    seed_database()

    with TestClient(app) as test_client:
        yield test_client


def create_sample(customer_id, text, now=None):
    return create_ticket(customer_id, text, now=now)


# TEST 1: Check that 25 training examples exist.
def test_training_data_count():
    assert len(TRAINING_TICKETS) >= 25


# TEST 2: Check that every category has at least 5 examples.
def test_training_category_counts():
    categories = [
        "billing",
        "login",
        "bug",
        "feature_request",
        "other"
    ]

    for category in categories:
        count = sum(
            1 for item in TRAINING_TICKETS
            if item["category"] == category
        )
        assert count >= 5


# TEST 3: Check TF-IDF classification.
def test_ticket_classification():
    classifier = TicketClassifier(TRAINING_TICKETS)

    category, score = classifier.predict(
        "I need a refund for my payment"
    )

    assert category == "billing"
    assert score > 0.15


# TEST 4: Check cosine similarity.
def test_cosine_similarity():
    assert cosine_similarity(
        {"payment": 1.0},
        {"payment": 1.0}
    ) == pytest.approx(1.0)


# TEST 5: Check empty ticket validation.
def test_empty_ticket_returns_422(client):
    response = client.post(
        "/tickets",
        json={"customer_id": 1, "text": "   "}
    )

    assert response.status_code == 422


# TEST 6: Check successful ticket creation.
def test_create_ticket(client):
    response = client.post(
        "/tickets",
        json={
            "customer_id": 1,
            "text": "I need a refund for my payment"
        }
    )

    assert response.status_code == 201
    assert response.json()["category"] == "billing"


# TEST 7: Refund tickets must have P1 priority.
def test_refund_priority(client):
    ticket = create_sample(
        1, "Please refund my subscription payment"
    )

    assert ticket["priority"] == "P1"


# TEST 8: Gold customer's login issue must be P1.
def test_gold_login_priority(client):
    ticket = create_sample(
        1, "I cannot login to my account"
    )

    assert ticket["category"] == "login"
    assert ticket["priority"] == "P1"


# TEST 9: Bug tickets must have P2 priority.
def test_bug_priority(client):
    ticket = create_sample(
        3, "The application crashes when I open it"
    )

    assert ticket["category"] == "bug"
    assert ticket["priority"] == "P2"


# TEST 10: Three existing open tickets escalate priority.
def test_customer_priority_escalation(client):
    create_sample(3, "Where is my company invoice?")
    create_sample(3, "Please update my billing address")
    create_sample(3, "My payment receipt is missing")

    ticket = create_sample(
        3, "Please provide another billing statement"
    )

    assert ticket["priority"] == "P2"


# TEST 11: Duplicate open tickets must return HTTP 409.
def test_duplicate_ticket(client):
    first = client.post(
        "/tickets",
        json={
            "customer_id": 1,
            "text": "I need a refund for my payment"
        }
    )

    second = client.post(
        "/tickets",
        json={
            "customer_id": 1,
            "text": "I need a refund for my payment"
        }
    )

    assert first.status_code == 201
    assert second.status_code == 409


# TEST 12: Ticket retrieval.
def test_get_ticket(client):
    created = client.post(
        "/tickets",
        json={
            "customer_id": 2,
            "text": "I cannot login to my account"
        }
    )

    ticket_id = created.json()["id"]

    response = client.get(f"/tickets/{ticket_id}")

    assert response.status_code == 200
    assert response.json()["id"] == ticket_id


# TEST 13: Invalid ticket retrieval.
def test_ticket_not_found(client):
    response = client.get("/tickets/99999")

    assert response.status_code == 404


# TEST 14: Check SLA deadline calculation.
def test_sla_deadline(client):
    ticket = create_sample(
        1,
        "I need a refund for my payment",
        now="2026-01-01T00:00:00+00:00"
    )

    assert ticket["sla_deadline"] == "2026-01-01T04:00:00+00:00"


# TEST 15: Check SLA breach detection.
def test_breached_ticket(client):
    ticket = create_sample(
        1,
        "I need a refund for my payment",
        now="2026-01-01T00:00:00+00:00"
    )

    breached = get_breached_tickets(
        "2026-01-01T05:00:00+00:00"
    )

    assert any(
        item["id"] == ticket["id"]
        for item in breached
    )


# TEST 16: SLA deadline equal to now is not breached.
def test_sla_exact_deadline_not_breached(client):
    ticket = create_sample(
        1,
        "I need a refund for my payment",
        now="2026-01-01T00:00:00+00:00"
    )

    breached = get_breached_tickets(
        "2026-01-01T04:00:00+00:00"
    )

    assert not any(
        item["id"] == ticket["id"]
        for item in breached
    )


# TEST 17: Check agent load endpoint.
def test_agent_load(client):
    response = client.get("/agents/load")

    assert response.status_code == 200
    assert len(response.json()) == 4


# TEST 18: Check statistics endpoint.
def test_statistics(client):
    response = client.get("/stats")

    assert response.status_code == 200
    assert response.json()["total_tickets"] == 0


# TEST 19: Closing a ticket.
def test_close_ticket(client):
    ticket = create_sample(
        1, "I need a refund for my payment"
    )

    result = close_ticket(ticket["id"])

    assert result["closed_ticket_id"] == ticket["id"]
    assert get_ticket(ticket["id"])["status"] == "closed"


# TEST 20: Invalid customer must be rejected.
def test_invalid_customer(client):
    with pytest.raises(ValueError):
        create_sample(
            99999, "I need a refund for my payment"
        )


# TEST 21: Agent capacity is limited to four tickets.
def test_agent_capacity_limit(client):
    connection = get_connection()
    cursor = connection.cursor()

    # Agent 1 handles billing tickets.
    for index in range(4):
        cursor.execute(
            """
            INSERT INTO tickets (
                customer_id, ticket_text, category,
                similarity, priority, status, agent_id,
                created_at, sla_deadline
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                1,
                f"Existing billing ticket {index}",
                "billing",
                0.9,
                "P3",
                "open",
                1,
                "2026-01-01T00:00:00+00:00",
                "2026-01-04T00:00:00+00:00"
            )
        )

    connection.commit()
    connection.close()

    agent_load = get_agent_load()

    agent_one = next(
        agent for agent in agent_load
        if agent["agent_id"] == 1
    )

    assert agent_one["open_tickets"] == 4


# TEST 22: Statistics must reflect created tickets.
def test_statistics_after_creation(client):
    create_sample(
        1, "I need a refund for my payment"
    )

    stats = get_stats()

    assert stats["total_tickets"] == 1
    assert stats["open_tickets"] + stats["queued_tickets"] == 1


# TEST 23: Agent assignment must use the lowest ID when workloads tie.
def test_agent_tie_breaking(client):
    first = create_sample(
        3, "I need a refund for my payment"
    )

    second = create_sample(
        4, "Please refund my subscription payment"
    )

    third = create_sample(
        5, "I need a refund for my payment"
    )

    # First ticket: Both agents have equal workloads.
    # Agent 1 has the lower ID.
    assert first["category"] == "billing"
    assert first["agent_id"] == 1

    # Second ticket: Agent 1 has one ticket.
    # Agent 3 has zero, so Agent 3 gets the ticket.
    assert second["category"] == "billing"
    assert second["agent_id"] == 3

    # Third ticket: Both agents have one ticket.
    # Agent 1 wins because its ID is lower.
    assert third["category"] == "billing"
    assert third["agent_id"] == 1


# TEST 24: Closing a ticket must promote a queued ticket.
def test_queue_promotion(client):
    connection = get_connection()
    cursor = connection.cursor()

    # Agent 2 and Agent 3 both handle bug tickets.
    # Fill both agents to their maximum capacity of four.
    assigned_ticket_ids = []

    for agent_id in [2, 3]:
        for index in range(4):
            cursor.execute(
                """
                INSERT INTO tickets (
                    customer_id, ticket_text, category,
                    similarity, priority, status, agent_id,
                    created_at, sla_deadline
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    1,
                    f"Existing bug ticket for agent {agent_id} number {index}",
                    "bug",
                    0.9,
                    "P2",
                    "open",
                    agent_id,
                    f"2026-01-01T00:0{index}:00+00:00",
                    "2026-01-02T00:00:00+00:00"
                )
            )

            assigned_ticket_ids.append(cursor.lastrowid)

    connection.commit()
    connection.close()

    # Both bug-skilled agents are full.
    # This new bug ticket must therefore be queued.
    queued_ticket = create_sample(
        6,
        "The application crashes when I open it"
    )

    assert queued_ticket["category"] == "bug"
    assert queued_ticket["status"] == "queued"
    assert queued_ticket["agent_id"] is None

    # Close one ticket assigned to Agent 2.
    ticket_to_close_id = assigned_ticket_ids[0]

    result = close_ticket(ticket_to_close_id)

    assert result["closed_ticket_id"] == ticket_to_close_id

    # The queued bug ticket should now be promoted.
    promoted_ticket = get_ticket(queued_ticket["id"])

    assert promoted_ticket["status"] == "open"
    assert promoted_ticket["agent_id"] == 2


# TEST 25: SLA-breached tickets must be sorted by most overdue first.
def test_sla_breached_sorting(client):
    first = create_sample(
        1,
        "I need a refund for my payment",
        now="2026-01-01T00:00:00+00:00"
    )

    second = create_sample(
        2,
        "I cannot login to my account",
        now="2026-01-01T00:00:00+00:00"
    )

    third = create_sample(
        3,
        "The application crashes when I open it",
        now="2026-01-01T00:00:00+00:00"
    )

    breached = get_breached_tickets(
        "2026-01-05T00:00:00+00:00"
    )

    breached_ids = [
        ticket["id"] for ticket in breached
    ]

    # Actual priorities:
    # First ticket: P1 = 4 hours
    # Second ticket: P3 = 72 hours
    # Third ticket: P2 = 24 hours
    #
    # All tickets were created at the same time.
    # Most overdue tickets must appear first.

    expected_order = [
        first["id"],
        third["id"],
        second["id"]
    ]

    assert all(
        ticket_id in breached_ids
        for ticket_id in expected_order
    )

    assert breached_ids == expected_order
