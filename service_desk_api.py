"""
Bayview State College IT Service Desk: mock ticket API for an ElevenAgents voice agent demo.

Bayview State College is fictional, and so is every ticket below.
The data lives in memory, so it resets each time you restart the server.

Run it:
    pip install -r requirements.txt
    export SERVICE_DESK_API_KEY="pick-a-long-random-secret"   # Windows: set SERVICE_DESK_API_KEY=...
    uvicorn service_desk_api:app --port 8000

Then give it a public URL so ElevenLabs can reach it, for example:
    ngrok http 8000

Every request (except /health) must send the header:  X-Api-Key: <your secret>

Design choices worth mentioning in your README:
- Lookups use POST with a JSON body, so names and ticket numbers never appear in URLs or server logs.
- A lookup only succeeds when the ticket number AND last name both match, and a mismatch
  returns the same answer as a missing ticket, so callers can't probe for other people's tickets.
- The logs record what happened, not who it happened to.
"""

import logging
import os
import secrets
from datetime import datetime, timezone
from enum import Enum
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException
from pydantic import BaseModel, Field

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
log = logging.getLogger("service-desk")

API_KEY = os.environ.get("SERVICE_DESK_API_KEY", "change-me")

app = FastAPI(title="Bayview State College IT Service Desk (mock)")


# ---------- Allowed values (the agent sees these as choices) ----------

class Role(str, Enum):
    student = "student"
    faculty = "faculty"
    staff = "staff"
    visitor = "visitor"


class Category(str, Enum):
    password_account = "password_account"
    wifi_network = "wifi_network"
    email = "email"
    learning_portal = "learning_portal"
    printing = "printing"
    software = "software"
    hardware = "hardware"
    other = "other"


class EscalationReason(str, Enum):
    security_incident = "security_incident"
    outage = "outage"
    accessibility = "accessibility"
    records_request = "records_request"
    caller_request = "caller_request"
    repeated_failure = "repeated_failure"


class Urgency(str, Enum):
    normal = "normal"
    high = "high"


# ---------- Fictional starting data ----------

TICKETS = {
    "BSC-10421": {
        "last_name": "Rivera",
        "category": "wifi_network",
        "status": "In progress",
        "summary": "Laptop can't stay connected to BSC-Secure in the Library",
        "next_step": "A technician is replacing the Library's second-floor access point on Thursday.",
    },
    "BSC-10422": {
        "last_name": "Chen",
        "category": "learning_portal",
        "status": "Waiting on caller",
        "summary": "All courses missing from the learning portal",
        "next_step": "The technician emailed a question on Monday. Please reply to that email.",
    },
    "BSC-10423": {
        "last_name": "Okafor",
        "category": "printing",
        "status": "Resolved",
        "summary": "Print credits not applied at the start of the term",
        "next_step": "Credits were added. Reply within 7 days if the problem comes back.",
    },
    "BSC-10424": {
        "last_name": "Patel",
        "category": "password_account",
        "status": "Open",
        "summary": "Needs MFA reset after losing phone",
        "next_step": "Bring a photo ID to Library Room 112, or reply to schedule a video ID check.",
    },
}
ESCALATIONS = {}
_next_ticket = 10425
_next_escalation = 501


# ---------- Security ----------

def require_api_key(x_api_key: str = Header(default="")):
    if not secrets.compare_digest(x_api_key, API_KEY):
        raise HTTPException(status_code=401, detail="Invalid API key")


# ---------- Request bodies ----------

class LookupRequest(BaseModel):
    ticket_number: str = Field(..., description="Ticket number, for example BSC-10421")
    last_name: str = Field(..., description="Last name on the ticket")


class CreateTicketRequest(BaseModel):
    caller_name: str
    caller_role: Role
    callback_contact: str = Field(..., description="Phone number or email for the callback")
    category: Category
    description: str = Field(..., max_length=500)


class EscalationRequest(BaseModel):
    reason: EscalationReason
    urgency: Urgency
    summary: str = Field(..., max_length=300)
    ticket_number: Optional[str] = None


def normalize_ticket_number(raw: str) -> str:
    """Accept 'BSC-10421', 'bsc 10421' or just '10421' (callers often say only the digits)."""
    digits = "".join(ch for ch in raw if ch.isdigit())
    return f"BSC-{digits}"


# ---------- Endpoints ----------

@app.get("/health")
def health():
    return {"ok": True}


@app.post("/tickets/lookup", dependencies=[Depends(require_api_key)])
def lookup_ticket(req: LookupRequest):
    number = normalize_ticket_number(req.ticket_number)
    ticket = TICKETS.get(number)
    if not ticket or ticket["last_name"].lower() != req.last_name.strip().lower():
        log.info("lookup: no match")
        # Same answer for "doesn't exist" and "wrong name", so nobody can probe for tickets.
        return {"found": False, "message": "No ticket matches that number and last name."}
    log.info("lookup: match on %s", number)
    return {
        "found": True,
        "ticket_number": number,
        "status": ticket["status"],
        "summary": ticket["summary"],
        "next_step": ticket["next_step"],
    }


@app.post("/tickets", dependencies=[Depends(require_api_key)])
def create_ticket(req: CreateTicketRequest):
    global _next_ticket
    number = f"BSC-{_next_ticket}"
    _next_ticket += 1
    TICKETS[number] = {
        "last_name": req.caller_name.strip().split()[-1],
        "category": req.category.value,
        "status": "Open",
        "summary": req.description,
        "next_step": "A technician will contact you within 1 business day.",
        "callback_contact": req.callback_contact,
        "role": req.caller_role.value,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    log.info("create: %s in %s", number, req.category.value)
    return {
        "ticket_number": number,
        "status": "Open",
        "what_happens_next": "A technician will contact you within 1 business day.",
    }


@app.post("/escalations", dependencies=[Depends(require_api_key)])
def escalate(req: EscalationRequest):
    global _next_escalation
    if req.ticket_number:
        number = normalize_ticket_number(req.ticket_number)
        if number not in TICKETS:
            raise HTTPException(status_code=404, detail="Ticket not found. Create the ticket first.")
    else:
        number = None
    escalation_id = f"ESC-{_next_escalation}"
    _next_escalation += 1
    callback = (
        "within 1 hour during staffed hours; the on-call technician is notified after hours"
        if req.urgency == Urgency.high
        else "within 1 business day"
    )
    ESCALATIONS[escalation_id] = {
        "ticket_number": number,
        "reason": req.reason.value,
        "urgency": req.urgency.value,
        "summary": req.summary,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    log.info("escalate: %s reason=%s urgency=%s", escalation_id, req.reason.value, req.urgency.value)
    return {"escalation_id": escalation_id, "ticket_number": number, "callback": callback}
