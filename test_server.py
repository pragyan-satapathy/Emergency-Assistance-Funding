import asyncio
import os
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch

import service as app
from storage import reset
from demo import call
from mcp.server.fastmcp.exceptions import ToolError


class ServerTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = Path(temp.name) / "test.sqlite3"
        env = patch.dict(os.environ, {"BONTERRA_DB": str(self.db), "BONTERRA_STAFF": "case_worker_a"})
        env.start()
        self.addCleanup(env.stop)
        reset()

    def role(self, name):
        os.environ["BONTERRA_STAFF"] = name

    def create(self, amount="300.00", participant_id=1, fund_id=1):
        self.role("case_worker_a")
        return app.create_request(participant_id, fund_id, "Rent", amount)["request"]["id"]

    def test_balances_and_retries(self):
        request_id = self.create()
        self.assertEqual(app.funding_summary(1)["fund"]["available"], "10000.00")
        self.role("manager_a")
        app.decide_request(request_id, "approve")
        self.assertEqual(app.funding_summary(1)["fund"]["committed"], "300.00")
        with self.assertRaises(ToolError):
            app.decide_request(request_id, "approve")
        self.role("finance_a")
        app.record_payment(request_id)
        with self.assertRaises(ToolError):
            app.record_payment(request_id)
        fund = app.funding_summary(1)["fund"]
        self.assertEqual((fund["committed"], fund["paid"], fund["available"]),
                         ("0.00", "300.00", "9700.00"))
        self.assertEqual(app.get_request(request_id)["request"]["status"], "Paid")

    def test_rejection_and_low_balance(self):
        rejected = self.create()
        large = self.create("10000.00")
        extra = self.create("0.01")
        self.role("manager_a")
        app.decide_request(rejected, "reject")
        self.role("finance_a")
        with self.assertRaises(ToolError):
            app.record_payment(rejected)
        self.role("manager_a")
        app.decide_request(large, "approve")
        with self.assertRaisesRegex(ToolError, "Insufficient"):
            app.decide_request(extra, "approve")
        self.assertEqual(app.get_request(extra)["request"]["status"], "Pending")
        self.assertEqual(app.funding_summary(1)["fund"]["available"], "0.00")

    def test_roles_boundaries_and_bad_inputs(self):
        request_id = self.create()
        for amount in ("0", "-1", "1.234", "1e3", "abc"):
            with self.assertRaises(ToolError):
                self.create(amount)
        with self.assertRaises(ToolError):
            self.create(participant_id=3)
        with self.assertRaises(ToolError):
            self.create(fund_id=3)
        with self.assertRaises(ToolError):
            app.decide_request(request_id, "approve")
        self.role("manager_a")
        with self.assertRaises(ToolError):
            app.record_payment(request_id)
        with self.assertRaises(ToolError):
            app.decide_request(request_id, "maybe")
        self.assertEqual(app.get_request(request_id)["request"]["status"], "Pending")
        self.role("case_worker_b")
        with self.assertRaises(ToolError):
            app.get_request(request_id)
        with self.assertRaises(ToolError):
            app.funding_summary(1)
        self.assertEqual(app.list_requests()["requests"], [])
        for identity in ("unknown", ""):
            self.role(identity)
            with self.assertRaises(ToolError):
                app.list_funds()
        os.environ.pop("BONTERRA_STAFF")
        with self.assertRaises(ToolError):
            app.list_funds()

    def test_competing_approvals(self):
        first, second = self.create("6000.00"), self.create("6000.00")
        self.role("manager_a")
        gate = threading.Barrier(2)

        def approve(request_id):
            gate.wait()
            try:
                app.decide_request(request_id, "approve")
                return "approved"
            except ToolError:
                return "denied"

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(approve, (first, second)))
        self.assertCountEqual(results, ["approved", "denied"])
        self.assertEqual(app.funding_summary(1)["fund"]["available"], "4000.00")

    def test_mcp_end_to_end(self):
        async def flow():
            tools = await call("case_worker_a", "list_tools")
            self.assertIn("create_request", tools)
            created = await call("case_worker_a", "create_request", {
                "participant_id": 1, "fund_id": 1, "purpose": "Rent", "amount": "300.00"})
            request_id = created["request"]["id"]
            await call("manager_a", "decide_request", {"request_id": request_id, "decision": "approve"})
            await call("finance_a", "record_payment", {"request_id": request_id})
            return await call("case_worker_a", "funding_summary", {"fund_id": 1})

        fund = asyncio.run(flow())["fund"]
        self.assertEqual((fund["paid"], fund["available"]), ("300.00", "9700.00"))


if __name__ == "__main__":
    unittest.main()
