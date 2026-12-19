
from fastapi.testclient import TestClient

from db import init_db, get_connection
from seed import seed_database, TRAINING_TICKETS
from app import app


def run_demo():

    # --------------------------------------------------
    # 1. INITIALIZE DATABASE
    # --------------------------------------------------
    print("\n" + "=" * 60)
    print("       VS-HELPDESK-AI - SMART TICKET TRIAGE ENGINE")
    print("=" * 60)

    print("\nInitializing database...")

    init_db(reset=True)
    seed_database()

    print("Database initialized and sample data inserted.")

    with TestClient(app) as client:

        created_ticket_ids = []

        # --------------------------------------------------
        # 2. CREATE 15 SAMPLE TICKETS
        # --------------------------------------------------
        print("\n1. CREATING SAMPLE TICKETS")
        print("-" * 60)

        sample_tickets = [
            (1, "I need a refund for my recent payment"),
            (2, "I cannot login to my account"),
            (3, "The application crashes when I open it"),
            (4, "Please add a dark mode feature"),
            (5, "I have a question about my account"),
            (6, "I was charged twice for my purchase"),
            (1, "Unable to login to the application"),
            (2, "The software has a serious bug"),
            (3, "I want to request a new feature"),
            (4, "I need help understanding my bill"),
            (5, "My account login is not working"),
            (6, "The application is showing an error"),
            (1, "I would like to know about available features"),
            (2, "I need assistance with my payment"),
            (3, "I have a general question about the service"),
        ]

        for customer_id, ticket_text in sample_tickets:

            response = client.post(
                "/tickets",
                json={
                    "customer_id": customer_id,
                    "text": ticket_text
                }
            )

            if response.status_code == 201:

                ticket = response.json()
                created_ticket_ids.append(ticket["id"])

                print(
                    f"Ticket #{ticket['id']} | "
                    f"Customer: {customer_id} | "
                    f"Category: {ticket['category']} | "
                    f"Priority: {ticket['priority']} | "
                    f"Status: {ticket['status']} | "
                    f"Agent: {ticket.get('agent_id')}"
                )

            else:
                print(
                    "Ticket creation failed:",
                    response.status_code,
                    response.json()
                )

        print(f"\nSuccessfully created {len(created_ticket_ids)} tickets.")

        # --------------------------------------------------
        # 3. PRIORITY RULE DEMONSTRATION
        # --------------------------------------------------
        print("\n2. PRIORITY RULE DEMONSTRATION")
        print("-" * 60)

        priority_examples = [
            (6, "Please process my refund immediately"),
            (1, "I cannot login to my account"),
            (3, "The application has a bug"),
        ]

        for customer_id, ticket_text in priority_examples:

            response = client.post(
                "/tickets",
                json={
                    "customer_id": customer_id,
                    "text": ticket_text
                }
            )

            if response.status_code == 201:

                ticket = response.json()

                print(
                    f"Ticket #{ticket['id']} | "
                    f"Category: {ticket['category']} | "
                    f"Priority: {ticket['priority']}"
                )

            else:
                print(
                    "Priority demonstration failed:",
                    response.status_code,
                    response.json()
                )

        # --------------------------------------------------
        # 4. DUPLICATE TICKET DETECTION
        # --------------------------------------------------
        print("\n3. DUPLICATE TICKET DETECTION")
        print("-" * 60)

        if created_ticket_ids:

            original_ticket_id = created_ticket_ids[0]

            original_response = client.get(
                f"/tickets/{original_ticket_id}"
            )

            if original_response.status_code == 200:

                original_ticket = original_response.json()

                print(
                    f"Original open ticket: "
                    f"#{original_ticket['id']}"
                )

                duplicate_response = client.post(
                    "/tickets",
                    json={
                        "customer_id": original_ticket["customer_id"],
                        "text": original_ticket["ticket_text"]
                    }
                )

                print(
                    "Duplicate response status:",
                    duplicate_response.status_code
                )

                print(
                    "Duplicate response:",
                    duplicate_response.json()
                )

                if duplicate_response.status_code == 409:
                    print("\nDuplicate detection successful!")

                else:
                    print("\nDuplicate detection verification failed.")

            else:
                print("Could not retrieve original ticket.")

        # --------------------------------------------------
        # 5. CREATE A QUEUED BUG TICKET
        # --------------------------------------------------
        print("\n4. PREPARING QUEUE PROMOTION DEMONSTRATION")
        print("-" * 60)

        bug_examples = [
            ticket["text"]
            for ticket in TRAINING_TICKETS
            if ticket["category"] == "bug"
        ]

        queued_bug_found = False

        # Try different bug examples for different customers.
        # Stop as soon as a bug ticket enters the queue.
        for bug_text in bug_examples:

            for customer_id in range(1, 7):

                response = client.post(
                    "/tickets",
                    json={
                        "customer_id": customer_id,
                        "text": bug_text
                    }
                )

                if response.status_code != 201:
                    continue

                ticket = response.json()

                print(
                    f"Ticket #{ticket['id']} | "
                    f"Category: {ticket['category']} | "
                    f"Status: {ticket['status']} | "
                    f"Agent: {ticket.get('agent_id')}"
                )

                if (
                    ticket["category"] == "bug"
                    and ticket["status"] == "queued"
                ):
                    queued_bug_found = True
                    print(
                        f"\nQueued bug ticket found: "
                        f"#{ticket['id']}"
                    )
                    break

            if queued_bug_found:
                break

        # --------------------------------------------------
        # 6. CLOSE A BUG TICKET AND PROMOTE QUEUED TICKET
        # --------------------------------------------------
        print("\n5. QUEUE PROMOTION")
        print("-" * 60)

        if not queued_bug_found:

            print(
                "Could not create a queued bug ticket. "
                "Queue promotion cannot be demonstrated."
            )

        else:

            connection = get_connection()
            cursor = connection.cursor()

            cursor.execute(
                """
                SELECT id, agent_id
                FROM tickets
                WHERE category = 'bug'
                  AND status = 'open'
                  AND agent_id IS NOT NULL
                ORDER BY created_at ASC, id ASC
                LIMIT 1
                """
            )

            closing_row = cursor.fetchone()
            connection.close()

            if closing_row is None:

                print("No assigned open bug ticket was found.")

            else:

                closing_ticket_id = closing_row["id"]
                closing_agent_id = closing_row["agent_id"]

                print(
                    f"Closing ticket #{closing_ticket_id} "
                    f"assigned to Agent {closing_agent_id}"
                )

                close_response = client.post(
                    f"/tickets/{closing_ticket_id}/close"
                )

                close_data = close_response.json()

                print("Close response:", close_data)

                if close_response.status_code == 200:

                    promoted_ticket_id = close_data.get(
                        "promoted_ticket_id"
                    )

                    if promoted_ticket_id is not None:

                        promoted_response = client.get(
                            f"/tickets/{promoted_ticket_id}"
                        )

                        if promoted_response.status_code == 200:

                            promoted_ticket = promoted_response.json()

                            print("\nAutomatically promoted ticket:")
                            print(promoted_ticket)

                            if (
                                promoted_ticket["status"] == "open"
                                and promoted_ticket["agent_id"]
                                == closing_agent_id
                            ):
                                print(
                                    "\nQueue promotion successful!"
                                )

                            else:
                                print(
                                    "\nQueue promotion verification failed."
                                )

                        else:
                            print(
                                "Could not retrieve promoted ticket:",
                                promoted_response.json()
                            )

                    else:
                        print("\nNo queued ticket was promoted.")

                else:
                    print(
                        "Ticket closing failed:",
                        close_response.status_code,
                        close_data
                    )

        # --------------------------------------------------
        # 7. AGENT LOAD
        # --------------------------------------------------
        print("\n6. AGENT LOAD")
        print("-" * 60)

        load_response = client.get("/agents/load")

        if load_response.status_code == 200:

            for agent in load_response.json():
                print(agent)

        else:
            print(
                "Could not retrieve agent load:",
                load_response.json()
            )

        # --------------------------------------------------
        # 8. SLA-BREACHED TICKETS
        # --------------------------------------------------
        print("\n7. SLA-BREACHED TICKETS")
        print("-" * 60)

        breached_response = client.get("/tickets/breached")

        if breached_response.status_code == 200:

            breached_tickets = breached_response.json()

            if breached_tickets:

                for ticket in breached_tickets:
                    print(ticket)

            else:
                print("No SLA-breached tickets found.")

        else:
            print(
                "Could not retrieve SLA-breached tickets:",
                breached_response.json()
            )

        # --------------------------------------------------
        # 9. FINAL STATISTICS
        # --------------------------------------------------
        print("\n8. FINAL TICKET STATISTICS")
        print("-" * 60)

        stats_response = client.get("/stats")

        if stats_response.status_code == 200:
            print(stats_response.json())

        else:
            print(
                "Could not retrieve statistics:",
                stats_response.json()
            )

        # --------------------------------------------------
        # 10. FETCH A TICKET BY ID
        # --------------------------------------------------
        print("\n9. TICKET DETAILS")
        print("-" * 60)

        if created_ticket_ids:

            ticket_id = created_ticket_ids[0]

            ticket_response = client.get(
                f"/tickets/{ticket_id}"
            )

            if ticket_response.status_code == 200:
                print(ticket_response.json())

            else:
                print(
                    "Could not retrieve ticket:",
                    ticket_response.json()
                )

        # --------------------------------------------------
        # 11. DEMO COMPLETED
        # --------------------------------------------------
        print("\n" + "=" * 60)
        print("       DEMONSTRATION COMPLETED")
        print("=" * 60)


if __name__ == "__main__":
    run_demo()
