"""Assistance requests, balances, and staff checks."""

import os
import re
from typing import Literal, TypedDict

from mcp.server.fastmcp.exceptions import ToolError

from storage import database


class Participant(TypedDict):
    id: int
    name: str


class Request(TypedDict):
    id: int
    participant_id: int
    fund_id: int
    purpose: str
    amount: str
    status: Literal["Pending", "Approved", "Rejected", "Paid"]


class Fund(TypedDict):
    id: int
    name: str
    allocation: str
    committed: str
    paid: str
    available: str


class ParticipantsResult(TypedDict):
    participants: list[Participant]


class RequestsResult(TypedDict):
    requests: list[Request]


class RequestResult(TypedDict):
    request: Request


class FundsResult(TypedDict):
    funds: list[Fund]


class FundResult(TypedDict):
    fund: Fund


def caller(db, role=None):
    staff = db.execute("SELECT nonprofit_id, role FROM staff WHERE id = ?",
                       (os.environ.get("BONTERRA_STAFF"),)).fetchone()
    if not staff:
        raise ToolError("Missing or unknown staff identity")
    if role and staff["role"] != role:
        raise ToolError("This role cannot use the tool")
    return staff["nonprofit_id"]


def valid_id(value):
    if type(value) is not int or value < 1:
        raise ToolError("ID must be a positive integer")


def cents(amount):
    if not isinstance(amount, str) or not re.fullmatch(r"\d+(?:\.\d{1,2})?", amount):
        raise ToolError("Amount must be a positive USD decimal string")
    whole, _, fraction = amount.partition(".")
    value = int(whole) * 100 + int(fraction.ljust(2, "0") or 0)
    if not 0 < value <= 9_000_000_000_000_000:
        raise ToolError("Amount must be positive and within range")
    return value


def money(value):
    return f"{value // 100}.{value % 100:02d}"


def get_row(db, table, record_id, nonprofit):
    valid_id(record_id)
    row = db.execute(f"SELECT * FROM {table} WHERE id = ? AND nonprofit_id = ?",
                     (record_id, nonprofit)).fetchone()
    if not row:
        raise ToolError(f"{table[:-1].capitalize()} not found")
    return row


def request_data(row) -> Request:
    return {"id": row["id"], "participant_id": row["participant_id"],
            "fund_id": row["fund_id"], "purpose": row["purpose"],
            "amount": money(row["amount_cents"]), "status": row["status"]}


def fund_balance(db, nonprofit, fund_id):
    valid_id(fund_id)
    row = db.execute("""
        SELECT f.id, f.name, f.allocation_cents,
            COALESCE(SUM(CASE WHEN r.status = 'Approved' THEN r.amount_cents ELSE 0 END), 0) committed,
            COALESCE(SUM(CASE WHEN r.status = 'Paid' THEN r.amount_cents ELSE 0 END), 0) paid
        FROM funds f LEFT JOIN requests r ON r.fund_id = f.id
        WHERE f.id = ? AND f.nonprofit_id = ? GROUP BY f.id
    """, (fund_id, nonprofit)).fetchone()
    if not row:
        raise ToolError("Fund not found")
    return row


def fund_data(row) -> Fund:
    return {"id": row["id"], "name": row["name"],
            "allocation": money(row["allocation_cents"]),
            "committed": money(row["committed"]), "paid": money(row["paid"]),
            "available": money(row["allocation_cents"] - row["committed"] - row["paid"])}


def list_participants() -> ParticipantsResult:
    """List participants in your nonprofit."""
    with database() as db:
        nonprofit = caller(db)
        rows = db.execute("SELECT id, name FROM participants WHERE nonprofit_id = ? ORDER BY id", (nonprofit,))
        return {"participants": [dict(row) for row in rows]}


def list_funds() -> FundsResult:
    """List your nonprofit's funds and their current balances."""
    with database() as db:
        nonprofit = caller(db)
        ids = db.execute("SELECT id FROM funds WHERE nonprofit_id = ? ORDER BY id", (nonprofit,))
        return {"funds": [fund_data(fund_balance(db, nonprofit, row["id"])) for row in ids]}


def create_request(participant_id: int, fund_id: int, purpose: str, amount: str) -> RequestResult:
    """Create a Pending request. Case workers only."""
    with database(write=True) as db:
        nonprofit = caller(db, "case_worker")
        get_row(db, "participants", participant_id, nonprofit)
        get_row(db, "funds", fund_id, nonprofit)
        if not isinstance(purpose, str) or not 0 < len(purpose.strip()) <= 500:
            raise ToolError("Purpose must have 1 to 500 nonblank characters")
        amount_cents = cents(amount)
        cursor = db.execute("""INSERT INTO requests
            (nonprofit_id, participant_id, fund_id, purpose, amount_cents, status)
            VALUES (?, ?, ?, ?, ?, 'Pending')""",
            (nonprofit, participant_id, fund_id, purpose.strip(), amount_cents))
        return {"request": request_data(get_row(db, "requests", cursor.lastrowid, nonprofit))}


def decide_request(request_id: int, decision: Literal["approve", "reject"]) -> RequestResult:
    """Approve or reject a Pending request. Program managers only."""
    with database(write=True) as db:
        nonprofit = caller(db, "manager")
        if decision not in ("approve", "reject"):
            raise ToolError("Decision must be approve or reject")
        request = get_row(db, "requests", request_id, nonprofit)
        if request["status"] != "Pending":
            raise ToolError("Only Pending requests can be decided")
        if decision == "approve":
            fund = fund_balance(db, nonprofit, request["fund_id"])
            available = fund["allocation_cents"] - fund["committed"] - fund["paid"]
            if available < request["amount_cents"]:
                raise ToolError("Insufficient funding")
        status = "Approved" if decision == "approve" else "Rejected"
        db.execute("UPDATE requests SET status = ? WHERE id = ?", (status, request_id))
        return {"request": request_data(get_row(db, "requests", request_id, nonprofit))}


def record_payment(request_id: int) -> RequestResult:
    """Record one full simulated payment. Finance staff only."""
    with database(write=True) as db:
        nonprofit = caller(db, "finance")
        request = get_row(db, "requests", request_id, nonprofit)
        if request["status"] != "Approved":
            raise ToolError("Only Approved requests can be paid")
        db.execute("INSERT INTO payments VALUES (?, datetime('now'))", (request_id,))
        db.execute("UPDATE requests SET status = 'Paid' WHERE id = ?", (request_id,))
        return {"request": request_data(get_row(db, "requests", request_id, nonprofit))}


def get_request(request_id: int) -> RequestResult:
    """Get a request in your nonprofit."""
    with database() as db:
        nonprofit = caller(db)
        return {"request": request_data(get_row(db, "requests", request_id, nonprofit))}


def list_requests() -> RequestsResult:
    """List requests in your nonprofit."""
    with database() as db:
        nonprofit = caller(db)
        rows = db.execute("SELECT * FROM requests WHERE nonprofit_id = ? ORDER BY id", (nonprofit,))
        return {"requests": [request_data(row) for row in rows]}


def funding_summary(fund_id: int) -> FundResult:
    """Get one fund's allocation, committed, paid, and available USD."""
    with database() as db:
        nonprofit = caller(db)
        return {"fund": fund_data(fund_balance(db, nonprofit, fund_id))}
