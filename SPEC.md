# Emergency assistance spec

## What to build

1. Case workers create requests for existing participants. Each request has a fund, purpose, and amount. It starts Pending and cannot be edited.
2. Managers approve or reject Pending requests. Approval needs enough money in the fund.
3. Finance records one simulated full payment for an Approved request.
4. All three roles can read their own nonprofit's data, never another nonprofit's data.
5. SQLite saves data. A separate reset command loads two nonprofits with staff, participants, and funds.
6. A local stdio MCP server offers tools with checked inputs, clear outputs, and errors.
7. Failed or forbidden actions leave data unchanged.

No UI, real payments, hosting, OAuth setup, edits, partial payments, or refunds.

## Rules

- Allowed moves: **Pending → Approved**, **Pending → Rejected**, **Approved → Paid**. Nothing else.
- Creating or rejecting a request does not change the fund balance.
- Approval reserves the full amount. Payment moves it from committed to paid; available money does not drop again.
- `committed = Approved amounts`; `paid = Paid amounts`; `available = allocation - committed - paid`.
- Money is USD in integer cents. Input is a string like `"300.00"`. Reject zero, negative, malformed, or more than two-decimal amounts. IDs must be positive integers; purpose must have 1–500 nonblank characters.
- Approval checks money and changes state in one SQLite write transaction, so competing approvals cannot overspend. Payment is also one transaction. Repeated approval or payment fails without a second effect.

## Data and access

1. Each nonprofit has its own staff, participants, and funds.
2. A request links to a participant and fund in that same nonprofit. A payment links to one request and can exist only once.
3. Balances are calculated from request states, not stored twice.
4. The launcher sets `BONTERRA_STAFF`. The server looks up that person's role and nonprofit. Tool input or prompt text cannot change this.
5. Other nonprofits' records appear “not found.” Missing or unknown staff identities fail. Case workers create, managers decide, finance pays, and all three read.

## MCP tools

Outputs use these shapes: `Participant = {id, name}`, `Request = {id, participant_id, fund_id, purpose, amount, status}`, and `Fund = {id, name, allocation, committed, paid, available}`. Money in output is a USD string.

| Tool | Input | Output | Role and effect |
| --- | --- | --- | --- |
| `list_participants` | none | `{participants: Participant[]}` | all; read |
| `list_funds` | none | `{funds: Fund[]}` | all; read |
| `create_request` | `participant_id`, `fund_id`, `purpose`, `amount` | `{request: Request}` | case worker; create |
| `decide_request` | `request_id`, `decision: approve/reject` | `{request: Request}` | manager; decide |
| `record_payment` | `request_id` | `{request: Request}` | finance; pay |
| `get_request` | `request_id` | `{request: Request}` | all; read |
| `list_requests` | none | `{requests: Request[]}` | all; read |
| `funding_summary` | `fund_id` | `{fund: Fund}` | all; read |

Bad input, missing records, wrong roles, invalid moves, and low funds return an MCP tool error with no data change. Logs go to stderr, away from MCP stdout.

## Examples to test

- $10,000 fund + $300 request: Pending leaves $10,000 available. Approval gives $300 committed and $9,700 available. Payment gives $300 paid, $0 committed, and $9,700 available.
- Rejecting Pending leaves the balance alone. Paying Rejected fails.
- Two $6,000 approvals against $10,000: one succeeds. Approval with too little money leaves the request Pending.
- Retrying approval/payment, using the wrong role, another nonprofit's ID, or bad input fails with no change.

## Work order

1. Save the spec; check rules and tools.
2. Add tables and reset; check both nonprofits and opening balances.
3. Add rules and access checks; test states, money, roles, and competing approvals.
4. Add MCP tools; run an automated MCP client test.
5. Add a demo and run steps; check create → approve → pay → summary.

If an AI agent helps, give it one small task with requirement IDs. Review its code and test it before accepting it. No separate agent was used.

## Production and open questions

1. For HTTP hosting, use an existing OAuth provider. Check the token's signature, issuer, audience, expiry, and scopes.
2. Match the user to active staff, then apply the same role and nonprofit rules. Never take identity from prompts or tool input.
3. Ask if staff can work for more than one nonprofit, what audit history is needed, and if partial payments may be needed later.
4. For now, each sample identity has one role and nonprofit. Only USD and full simulated payments are in scope.
