"""Run every acceptance test and write the outcomes as JUnit XML."""

import sys
import unittest
from pathlib import Path
from xml.sax.saxutils import quoteattr, escape

HERE = Path(__file__).resolve().parent


class Outcomes(unittest.TextTestResult):
    def __init__(self, *arguments, **options):
        super().__init__(*arguments, **options)
        self.cases = []

    def addSuccess(self, test):
        super().addSuccess(test)
        self.cases.append((test, None, ""))

    def addFailure(self, test, error):
        super().addFailure(test, error)
        self.cases.append((test, "failure", self._exc_info_to_string(error, test)))

    def addError(self, test, error):
        super().addError(test, error)
        self.cases.append((test, "error", self._exc_info_to_string(error, test)))

    def addSkip(self, test, reason):
        super().addSkip(test, reason)
        self.cases.append((test, "skipped", reason))


def main() -> int:
    suite = unittest.defaultTestLoader.discover(str(HERE / "tests"), pattern="test_*.py")
    result = unittest.TextTestRunner(resultclass=Outcomes, verbosity=2).run(suite)
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', "<testsuites>", '<testsuite name="acceptance">']
    for test, kind, detail in result.cases:
        name = getattr(test, "_testMethodName", str(test))
        opening = "<testcase classname=%s name=%s>" % (quoteattr(type(test).__name__), quoteattr(name))
        body = "<%s>%s</%s>" % (kind, escape(detail), kind) if kind else ""
        lines.append(opening + body + "</testcase>")
    lines += ["</testsuite>", "</testsuites>"]
    results = HERE / "build" / "results"
    results.mkdir(parents=True, exist_ok=True)
    (results / "results.xml").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0 if result.wasSuccessful() and result.testsRun else 1


if __name__ == "__main__":
    sys.exit(main())
