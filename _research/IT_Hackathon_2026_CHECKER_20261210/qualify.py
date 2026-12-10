"""Mandatory qualification gate before evaluating solvers."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def main():
    root = Path(__file__).parent.resolve()
    audit = subprocess.run([sys.executable, "audit_corpus.py"], cwd=root, capture_output=True, text=True)
    (root/"artifacts/audit.log").write_text(audit.stdout+audit.stderr, encoding="utf8")
    if audit.returncode:
        raise RuntimeError("Corpus audit failed")
    command = [sys.executable, "-m", "coverage", "run", "--source=checker,benchmark_fair", "-m", "pytest",
        "test_checker.py", "test_benchmark.py", "-q", "--basetemp", ".tmp_qa", "--junitxml=artifacts/pytest.xml"]
    process = subprocess.run(command, cwd=root, capture_output=True, text=True)
    (root/"artifacts/pytest.log").write_text(process.stdout+process.stderr, encoding="utf8")
    print(process.stdout)
    subprocess.run([sys.executable, "-m", "coverage", "json", "-o", "artifacts/coverage.json"], cwd=root, check=True, capture_output=True)
    coverage = json.loads((root/"artifacts/coverage.json").read_text())
    checker_coverage = coverage["files"]["checker.py"]["summary"]["percent_covered"]
    suites = ET.parse(root/"artifacts/pytest.xml").getroot()
    tests = sum(int(s.get("tests", 0)) for s in suites.iter("testsuite"))
    hashes = {name: hashlib.sha256((root/name).read_bytes()).hexdigest() for name in
        ["checker.py", "audit_corpus.py", "benchmark_fair.py", "test_checker.py", "test_benchmark.py", "qualify.py"]}
    gate = {"status": "PASS" if process.returncode == 0 and checker_coverage >= 80 else "FAIL",
        "tests": tests, "checker_statement_coverage_percent": checker_coverage,
        "metamorphic_trials": {"proper_rotations": 200, "reflections": 200, "scaled": 200, "seed": 20261210},
        "hashes": hashes}
    (root/"artifacts/qa_gate.json").write_text(json.dumps(gate, indent=2), encoding="utf8")
    print(json.dumps(gate, indent=2))
    if gate["status"] != "PASS":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
