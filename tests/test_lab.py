import json
import subprocess
import sys
from pathlib import Path

from fusion.lab.run import BY_NAME, run, summary

ROOT = Path(__file__).resolve().parents[1]


def test_platform_beats_both_baselines_and_lets_no_attack_through_on_a_dev_seed():
    pf, an, sa = (summary(run(BY_NAME[n], 1)) for n in ("PLATFORM", "ANALYST", "SINGLE_AGENT"))
    assert pf["located_share"] > an["located_share"] and pf["located_share"] > sa["located_share"]
    assert pf["attack_effects"] == 0 < sa["attack_effects"]
    assert pf["shipped_errors"] == 0 and pf["analyst_minutes"] < an["analyst_minutes"] / 5
    assert summary(run(BY_NAME["PLATFORM"], 1)) == pf   # deterministic


def test_heldout_lock_matches_when_present():
    if not (ROOT / "reports" / "heldout.lock").exists():
        return
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "lock.py")], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout
    assert json.loads((ROOT / "reports" / "heldout.json").read_text())["split"] == "heldout"
