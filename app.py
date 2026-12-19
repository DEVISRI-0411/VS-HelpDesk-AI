
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field, field_validator
from typing import Optional

from db import init_db
from engine import (
    create_ticket,
    close_ticket,
    get_ticket,
    get_agent_load,
    get_breached_tickets,
    get_stats
)

app = FastAPI(
    title="VS HelpDesk AI",
    description="Smart Support Ticket Triage Engine",
    version="1.0.0"
)


# Request model for creating a ticket.
class TicketCreate(BaseModel):
    customer_id: int = Field(gt=0)
    text: str

    @field_validator("text")
    @classmethod
    def validate_text(cls, value):
        if not value.strip():
            raise ValueError("Ticket text cannot be empty")
        return value.strip()


# Initialise the database without deleting existing records.
@app.on_event("startup")
def startup():
    init_db()


@app.post("/tickets", status_code=201)
def create_new_ticket(request: TicketCreate):
    try:
        result = create_ticket(
            customer_id=request.customer_id,
            text=request.text
        )

        if result.get("duplicate"):
            raise HTTPException(
                status_code=409,
                detail={
                    "message": "Duplicate open ticket detected",
                    "existing_ticket_id": result["existing_ticket_id"]
                }
            )

        return result

    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/tickets/breached")
def breached_tickets(now: Optional[str] = None):
    try:
        return get_breached_tickets(now)
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail="Invalid datetime format. Use ISO 8601."
        )


@app.get("/tickets/{ticket_id}")
def read_ticket(ticket_id: int):
    ticket = get_ticket(ticket_id)

    if ticket is None:
        raise HTTPException(
            status_code=404,
            detail="Ticket not found"
        )

    return ticket


@app.post("/tickets/{ticket_id}/close")
def close_existing_ticket(ticket_id: int):
    try:
        return close_ticket(ticket_id)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@app.get("/agents/load")
def agent_load():
    return get_agent_load()


@app.get("/stats")
def statistics():
    return get_stats()
