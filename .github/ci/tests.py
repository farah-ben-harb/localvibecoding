"""Run a portable subset or the complete Windows suite with a JUnit report."""
import argparse
import sys
import unittest
from pathlib import Path

import xmlrunner

PORTABLE = ("test_agent_checks", "test_agent_benchmark", "test_benchmark_runner", "test_gateway",
            "test_linux_agent_benchmark", "test_load_runner", "test_monitoring", "test_portal_metrics")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("suite", choices=["portable", "windows"])
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.suite == "windows" and sys.platform != "win32":
        parser.error("Windows required")
    root = Path(__file__).resolve().parents[2]
    sys.path.insert(0, str(root))
    loader = unittest.TestLoader()
    tests = root / "tests"
    if args.suite == "portable":
        suite = unittest.TestSuite(loader.discover(str(tests), pattern=name + ".py") for name in PORTABLE)
    else:
        suite = loader.discover(str(tests))
    if not suite.countTestCases():
        raise RuntimeError("Empty suite")
    args.output.mkdir(parents=True, exist_ok=True)
    result = xmlrunner.XMLTestRunner(output=str(args.output), verbosity=1).run(suite)
    print("Tests", result.testsRun, "failures", len(result.failures), "errors", len(result.errors))
    return result.wasSuccessful()


if __name__ == "__main__":
    sys.exit(0 if main() else 1)
