# VS-HelpDesk-AI
## Smart Support-Ticket Triage Engine

### 1. Project Overview

VS-HelpDesk-AI is a Python-based support-ticket triage system that automates the processing of customer support requests.

It classifies tickets into categories, detects duplicate requests, calculates ticket priorities, assigns tickets to suitable support agents, manages queues, and monitors Service Level Agreements (SLAs).

The project uses a TF-IDF and cosine similarity approach implemented from scratch using Python's standard library. FastAPI provides REST API endpoints, while SQLite stores the application data.

### 2. Features

- **Automatic Ticket Classification:** Classifies tickets into billing, login, bug, feature_request, and other.
- **Duplicate Detection:** Identifies similar open tickets submitted by the same customer.
- **Priority Assignment:** Automatically assigns P1, P2, or P3 priorities.
- **Automatic Agent Assignment:** Assigns tickets based on agent skills and workload.
- **Agent Capacity Management:** Limits each agent to four open tickets.
- **Queue Management:** Queues tickets when no suitable agent is available.
- **Automatic Queue Promotion:** Assigns the oldest matching queued ticket when an agent becomes available.
- **SLA Monitoring:** Calculates deadlines and identifies breached tickets.
- **Ticket Statistics:** Displays ticket counts and priority/category distributions.
- **REST API:** Provides endpoints for ticket and agent management.

### 3. Technologies Used

| Technology | Purpose |
|---|---|
| Python | Core programming language |
| FastAPI | REST API development |
| SQLite | Database management |
| Pydantic | Request validation |
| TF-IDF | Text feature extraction |
| Cosine Similarity | Text similarity measurement |
| Pytest | Automated testing |
| Uvicorn | Running the API server |

**Note:** The NLP and TF-IDF implementation is built using Python's standard library. Scikit-learn is not used.

### 4. Project Structure

```text
VS-HelpDesk-AI/
|
|-- app.py              # FastAPI application and endpoints
|-- db.py               # SQLite database configuration
|-- nlp.py              # Tokenization, TF-IDF and classification
|-- seed.py              # Sample customers, agents and training data
|-- engine.py            # Ticket processing and business logic
|-- main.py              # End-to-end demonstration
|-- test_engine.py       # Automated test cases
|-- README.md            # Project documentation
|-- tickets.db           # SQLite database (generated)
|-- venv/                # Python virtual environment
```

### 5. Installation and Setup

#### Step 1: Open the project

Open the VS-HelpDesk-AI folder in Visual Studio Code.

#### Step 2: Create a virtual environment

```powershell
python -m venv venv
```

#### Step 3: Activate the virtual environment

```powershell
.\venv\Scripts\Activate.ps1
```

#### Step 4: Install dependencies

```powershell
pip install fastapi uvicorn pydantic httpx pytest
```

### 6. Running the Project

#### Run the end-to-end demonstration

```powershell
python main.py
```

The demonstration:

1. Initializes the SQLite database.
2. Inserts sample customers, agents and training data.
3. Creates 15 sample support tickets.
4. Demonstrates ticket priority assignment.
5. Demonstrates duplicate ticket detection.
6. Demonstrates queue management and automatic promotion.
7. Displays agent workload.
8. Displays SLA-breached tickets.
9. Displays final ticket statistics and ticket details.

**Important:** Running `main.py` resets the demonstration database and recreates its sample data.

#### Start the FastAPI server

```powershell
uvicorn app:app --reload
```

The API runs at:

```text
http://127.0.0.1:8000
```

#### Open interactive API documentation

```text
http://127.0.0.1:8000/docs
```

### 7. API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| POST | `/tickets` | Create a support ticket |
| GET | `/tickets/{id}` | Retrieve ticket details |
| POST | `/tickets/{id}/close` | Close a ticket |
| GET | `/agents/load` | View agent workload |
| GET | `/tickets/breached` | Retrieve SLA-breached tickets |
| GET | `/stats` | Retrieve ticket statistics |

### 8. Sample API Request

**POST `/tickets`**

Request body:

```json
{
    "customer_id": 1,
    "text": "I need a refund for my recent payment"
}
```

The system processes the request and returns ticket information, including:

- Ticket ID
- Customer ID
- Ticket category
- Similarity score
- Priority
- Ticket status
- Assigned agent
- Creation time
- SLA deadline

**HTTP responses:**

- `200/201`: Successful request, depending on the endpoint.
- `400`: Invalid application-level request.
- `404`: Ticket or customer not found, depending on the endpoint.
- `409`: Duplicate open ticket detected.
- `422`: Request validation failed.

### 9. NLP and Classification Approach

The project implements a basic text-processing and classification pipeline without using external machine-learning libraries.

#### Step 1: Text Preprocessing

Incoming ticket text is:

1. Converted into lowercase.
2. Tokenized into individual words.
3. Stripped of punctuation.
4. Filtered to remove predefined stop words.

Example:

Original text:

```text
I cannot login to my account!
```

Processed tokens:

```text
cannot, login, account
```

#### Step 2: TF-IDF

TF-IDF stands for Term Frequency–Inverse Document Frequency.

It assigns numerical weights to words based on their frequency in a document and how common or rare they are across the training documents.

It consists of:

- **Term Frequency (TF):** Measures how frequently a word occurs in a document.
- **Inverse Document Frequency (IDF):** Gives more importance to words that are less common across documents.

#### Step 3: Cosine Similarity

Cosine similarity measures how similar two text vectors are.

The value generally ranges from 0 to 1 for the non-negative TF-IDF vectors used in this project.

- A value closer to 1 indicates greater similarity.
- A value closer to 0 indicates lower similarity.

#### Step 4: Ticket Classification

The classifier compares the incoming ticket against the labelled training examples.

The training dataset contains:

- 5 billing examples
- 5 login examples
- 5 bug examples
- 5 feature_request examples
- 5 other examples

The category with the highest average similarity is selected.

If the highest similarity is below 0.15, the ticket is classified as `other`.

### 10. Duplicate Ticket Detection

The system checks whether a new ticket is similar to an existing open ticket submitted by the same customer.

**Duplicate detection rules:**

1. Retrieve open tickets belonging to the same customer.
2. Compare the new ticket with those existing tickets.
3. Calculate cosine similarity.
4. If similarity is greater than or equal to 0.80, reject the new ticket.
5. Return HTTP 409 with the existing ticket ID.

This prevents repeated requests from unnecessarily entering the support system.

### 11. Ticket Priority Assignment

The system assigns one of three priority levels: P1, P2, or P3.

The rules are evaluated in the following order:

| Rule | Priority |
|---|---|
| Ticket contains `refund` or `charged twice` | P1 |
| Category is login and customer tier is gold | P1 |
| Category is bug | P2 |
| Customer has at least 3 open tickets | Escalate one priority level |
| All other tickets | P3 |

Priority escalation:

- P3 becomes P2.
- P2 becomes P1.
- P1 remains P1.

### 12. Automatic Agent Assignment

Each support agent has specific category skills and a maximum capacity of four open tickets.

The assignment process:

1. Identify agents who have the required category skill.
2. Check their current open-ticket workload.
3. Exclude agents who have reached their maximum capacity.
4. Select the eligible agent with the fewest open tickets.
5. If multiple agents have the same workload, select the agent with the lowest ID.
6. If no suitable agent is available, place the ticket in the queue.

### 13. Queue Management

When all suitable agents are unavailable or have reached their capacity, the ticket receives the `queued` status.

When an agent closes a ticket:

1. The closed ticket is updated.
2. The system checks for queued tickets matching the agent's skill.
3. It selects the oldest matching queued ticket.
4. The queued ticket is assigned to the available agent.
5. Its status changes from `queued` to `open`.

This ensures that waiting tickets are automatically assigned when capacity becomes available.

### 14. Service Level Agreement (SLA)

An SLA defines the maximum expected time for responding to or resolving a support request.

This project assigns deadlines based on ticket priority.

| Priority | SLA Duration |
|---|---|
| P1 | 4 hours |
| P2 | 24 hours |
| P3 | 72 hours |

The SLA deadline is calculated using the ticket creation time and its priority.

The breached-ticket endpoint identifies open tickets whose SLA deadline is strictly earlier than the supplied current time.

Breached tickets are sorted from the most overdue to the least overdue.

### 15. Database Management

The project uses SQLite to store application data.

The database contains the following main tables:

- **Customers:** Stores customer information and subscription tiers.
- **Agents:** Stores agent information and category skills.
- **Tickets:** Stores ticket details, classification, priority, status, assignment and SLA information.

Database operations use parameterized SQL queries.

### 16. Automated Testing

The project uses Pytest to verify the application logic and API functionality.

Run the test suite:

```powershell
pytest -v
```

The project currently contains 25 automated tests covering:

- Training data validation
- Ticket classification
- Cosine similarity
- Empty ticket validation
- Ticket creation
- Priority assignment rules
- Duplicate detection
- Ticket retrieval
- Invalid customer handling
- SLA deadline calculation
- SLA breach detection
- Agent workload
- Agent capacity
- Agent tie-breaking
- Queue promotion
- Ticket statistics

**Latest test result: 25 passed.**

### 17. End-to-End Demonstration Results

The latest successful demonstration verified:

- 15 initial sample tickets created.
- Priority assignment demonstrated.
- Duplicate ticket rejected with HTTP 409.
- Queued ticket automatically promoted after an agent closed a ticket.
- All four agents respected the maximum capacity of four open tickets.
- SLA-breached ticket endpoint executed successfully.
- Final ticket statistics displayed.

The demonstration completed successfully.

### 18. Conclusion

VS-HelpDesk-AI demonstrates how text processing, similarity-based classification, rule-based priority assignment, workload-based agent routing, queue management and SLA monitoring can be combined into a support-ticket triage system.

The project uses Python, FastAPI and SQLite to provide a simple, modular and testable application without relying on external machine-learning libraries for its NLP implementation.
