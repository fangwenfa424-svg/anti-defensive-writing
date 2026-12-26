import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/anti-defensive-writing/scripts/defensive_scan.py"
sys.path.insert(0, str(SCRIPT.parent))

import defensive_scan as ds  # noqa: E402


def patterns(text):
    return {f.pattern for f in ds.scan(text)}


def test_chinese_patterns():
    found = patterns(
        "限于篇幅，本文不展开讨论其他检查点。"
        "该干预可能在一定程度上具有潜在的积极作用。"
        "有待进一步研究。"
    )
    assert {"scope_apology", "hedge_stack", "future_escape"} <= found


def test_english_patterns():
    found = patterns(
        "It should be noted that this matters. "
        "This review does not attempt to cover all cancers. "
        "Further studies are needed."
    )
    assert {"throat_clearing", "scope_apology", "future_escape"} <= found


def test_clean_prose_not_flagged():
    assert ds.scan(
        "干预组症状评分下降 4.2 分（95% CI 2.8–5.6）。"
        "AARS1 catalyses K280 lactylation and stabilises the ligand."
    ) == []


def test_headings_and_code_fences_skipped():
    text = "# 众所周知\n```\n值得注意的是 code\n```\n正文一句话在这里。"
    assert ds.scan(text) == []


def test_min_severity_filters():
    text = "Section 2 describes metabolism. It should be noted that x."
    assert {f.pattern for f in ds.scan(text, min_severity=2)} == {"throat_clearing"}


def test_cli_json_and_fail_over(tmp_path):
    draft = tmp_path / "draft.md"
    draft.write_text("值得注意的是，这一点很重要。有待进一步研究。", encoding="utf-8")
    out = subprocess.run(
        [sys.executable, str(SCRIPT), str(draft), "--format", "json"],
        capture_output=True, text=True,
    )
    assert out.returncode == 0
    assert json.loads(out.stdout)["flag_count"] == 2
    over = subprocess.run(
        [sys.executable, str(SCRIPT), str(draft), "--fail-over", "1"],
        capture_output=True, text=True,
    )
    assert over.returncode == 1


def test_examples_flag_defensive_half():
    for name in ("sample_zh.md", "sample_en.md"):
        flags = ds.scan((ROOT / "examples" / name).read_text(encoding="utf-8"))
        assert len(flags) >= 5, name
