import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from checker import check_answer, evaluate_claim, split_claims

ROOT = Path(__file__).parent
LEAVE = "Employees receive 20 days of paid annual leave."


class CheckerTests(unittest.TestCase):
    def test_leave(self):
        for claim, expected in [
            (LEAVE, "SUPPORTED"),
            (LEAVE.replace("receive", "get"), "SUPPORTED"),
            (LEAVE[:-1] + " plus a travel allowance.", "PARTIALLY_SUPPORTED"),
            ("Employees receive free meals.", "UNSUPPORTED"),
            (LEAVE.replace("20", "30"), "CONTRADICTED"),
            ("Employees do not receive paid annual leave.", "CONTRADICTED"),
        ]:
            with self.subTest(claim=claim):
                row = check_answer(LEAVE, claim)[0]
                self.assertEqual(row["verdict"], expected)
                self.assertEqual(row["evidence"], None if expected == "UNSUPPORTED" else LEAVE)

    def test_split(self):
        self.assertEqual(split_claims("1. Cost is $1.50. Next?\n- Yes; • Done!"),
                         ["Cost is $1.50.", "Next?", "Yes", "Done!"])
        self.assertEqual(check_answer(LEAVE, ""), [])

    def test_context(self):
        for policy, claim, verdict in [
            ("Refunds within 30 days.", "Shipping within 60 days.", "UNSUPPORTED"),
            ("Refunds within 30 days.", "Refunds over 30 days.", "CONTRADICTED"),
            ("Refunds within 30 days.", "Refunds within 30 weeks.", "PARTIALLY_SUPPORTED"),
            ("Employees may work remotely with approval.", "Employees may work remotely.", "PARTIALLY_SUPPORTED"),
            ("Staff must not share passwords.", "Employees may share passwords.", "CONTRADICTED"),
            ("Staff may travel.", "Staff must travel.", "PARTIALLY_SUPPORTED"),
        ]:
            with self.subTest(claim=claim):
                self.assertEqual(check_answer(policy, claim)[0]["verdict"], verdict)

    def test_priority_and_ties(self):
        self.assertEqual(evaluate_claim(LEAVE, [LEAVE, LEAVE.upper()])["evidence"], LEAVE)
        other = LEAVE.replace("20", "10")
        self.assertEqual(evaluate_claim(LEAVE, [LEAVE, other])["evidence"], other)


class CliTests(unittest.TestCase):
    def invoke(self, answer):
        return subprocess.run(
            [sys.executable, ROOT / "main.py", "--policy",
             ROOT / "examples/travel_and_expense_reimbursement_policy.txt",
             "--answer", answer], capture_output=True, text=True
        )

    def test_examples(self):
        path = ROOT/"examples/answer.txt"
        run = self.invoke(path)
        self.assertEqual(run.returncode, 0, run.stderr)
        self.assertEqual(run.stdout, self.invoke(path).stdout)
        self.assertEqual([r["verdict"] for r in json.loads(run.stdout)],
                         ["SUPPORTED", "PARTIALLY_SUPPORTED", "UNSUPPORTED",
                          "CONTRADICTED", "CONTRADICTED"])

    def test_invalid_files(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "answer.txt"
            for data in (None, b" \n", b"\xff"):
                if data is not None:
                    path.write_bytes(data)
                run = self.invoke(path)
                self.assertEqual(run.returncode, 2)
                self.assertFalse(run.stdout)
                self.assertIn("answer.txt", run.stderr)
