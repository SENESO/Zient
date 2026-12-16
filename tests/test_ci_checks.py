"""The checks job has to say what it ran, or fail.

Run 49772498526 (head 707c6d9) went red in the dependency step with apt's exit
code 100 and skipped the checks entirely. That one is loud. The dangerous
version is the install that half succeeds: the checks step runs, every test that
needed a missing package skips itself, and the job comes back green with nothing
checked in it. These tests hold the two doors shut - the counts line that the
workflow greps for, and the import assertion that names the package it lacks.
"""

import unittest
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github/workflows/tests.yml"
RUN = ROOT / "tests/run.sh"


class TheCountsLine(unittest.TestCase):
    def setUp(self):
        self.run = RUN.read_text(encoding="utf-8")
        self.workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
        self.steps = self.workflow["jobs"]["repository-checks"]["steps"]

    def step(self, name):
        for step in self.steps:
            if step.get("name") == name:
                return step["run"]
        self.fail("no step called %r" % name)

    def test_run_sh_prints_the_counts_with_a_fixed_prefix(self):
        self.assertIn("ZIENT-TESTS-RAN ran=", self.run)
        self.assertIn("skipped=", self.run)

    def test_run_sh_fails_when_there_is_no_summary_to_read(self):
        # No "Ran N tests" line means the suite collected nothing, which is the
        # green-with-nothing-in-it case. It exits non-zero and says why.
        self.assertIn("ZIENT-TESTS-NO-SUMMARY", self.run)
        tail = self.run.split("ZIENT-TESTS-NO-SUMMARY", 1)[1]
        self.assertIn("exit 1", tail)

    def test_the_workflow_greps_for_the_line_and_fails_without_it(self):
        body = self.step("Run the repository checks")
        self.assertIn("grep -q '^ZIENT-TESTS-RAN ran=[0-9][0-9]* skipped=[0-9][0-9]*$'", body)
        self.assertIn("::error::", body)
        self.assertIn("exit 1", body)
        # run.sh's own exit code has to survive the tee.
        self.assertIn("set -o pipefail", body)

    def test_the_imports_are_asserted_by_name(self):
        body = self.step("The python packages the checks import")
        for name in ("yaml", "PIL", "pypdf", "jsonschema", "cairo", "gi"):
            self.assertIn("'%s'" % name, body, name)
        self.assertIn("missing after the install:", body)
        self.assertIn("sys.exit", body)

    def test_the_workflow_says_the_runner_logs_cannot_be_read(self):
        # The logs endpoint answers 403 "Must have admin rights to Repository"
        # to the token we push with, so a red job is diagnosed from the step
        # list. That has to be written down where the next person looks.
        self.assertIn("403", self.step("Run the repository checks") +
                      WORKFLOW.read_text(encoding="utf-8"))
