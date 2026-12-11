"""Regression test: Streamlit re-imports our modules when source files change.

Re-importing models.py must neither raise "Table 'case' is already defined" nor
leave duplicate indexes that break table creation on a fresh database. Runs in a
subprocess so the reload can't disturb the rest of the suite.
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r"""
import importlib, os, sys, tempfile
for _ in range(3):
    for name in [m for m in sys.modules if m == "traceintel" or m.startswith("traceintel.")]:
        del sys.modules[name]
    cs = importlib.import_module("traceintel.services.case_service")
db = importlib.import_module("traceintel.db")
db.configure(os.path.join(tempfile.mkdtemp(), "fresh.db"))
db.init_db()
case = cs.create_case("R-1", "Reload check")
assert [c.case_number for c in cs.list_cases()] == ["R-1"]
print("ok")
"""


def test_models_survive_repeated_reloads_on_fresh_db():
    proc = subprocess.run([sys.executable, "-c", SCRIPT], cwd=ROOT,
                          capture_output=True, text=True, timeout=120,
                          env={**__import__("os").environ, "PYTHONPATH": str(ROOT)})
    assert proc.returncode == 0, proc.stderr[-1500:]
    assert proc.stdout.strip().endswith("ok")
