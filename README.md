
# Setup and run

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python server.py reset
.venv/bin/python -m unittest -v
.venv/bin/python demo.py
```

`reset` loads fresh sample data. Run it separately from normal startup. The demo creates a request, approves it, records payment, and shows the fund balance. It writes to the database, so run `reset` again for a fresh demo.

To use another MCP client, start `.venv/bin/python server.py` over stdio with one staff identity in the environment. Examples: `BONTERRA_STAFF=case_worker_a`, `manager_a`, or `finance_a`. Use `_b` for the second nonprofit. `BONTERRA_DB` can select a different SQLite file.

# Demo 
<img width="905" height="330" alt="Screenshot 2026-12-12 at 12 46 28 AM" src="https://github.com/user-attachments/assets/843754a6-299d-499a-8601-7c589ee799a1" />

# Technical specification/approach
Refer to SPEC.md

# How I used AI
- To understand requirements and Context
- Planning
- Writting Documentation
