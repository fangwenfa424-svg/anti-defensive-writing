#!/usr/bin/env python3
"""Scan a manuscript draft for defensive / preventive writing patterns.

Zero-dependency. Reads .md or .txt (Chinese, English, or mixed), splits it
into sentences, and flags candidate sentences by pattern. The scanner finds
smoke, not fire: every flag still has to pass the thesis test in SKILL.md
before it is deleted, converted, moved, or quantified.

Usage:
    python3 defensive_scan.py draft.md
    python3 defensive_scan.py draft.md --format json
    python3 defensive_scan.py draft.md --min-severity 2 --fail-over 10

Exit codes: 0 = scan completed (and, with --fail-over, flags <= threshold);
1 = flags exceed --fail-over; 2 = usage or file error.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from dataclasses import dataclass, asdict
from pathlib import Path

# Each pattern: (id, label, severity 1-3, [regex, ...])
# Severity is a triage hint, not a verdict: 3 = almost always defensive,
# 1 = common in legitimate prose, check function before touching.
PATTERNS: list[tuple[str, str, int, list[str]]] = [
    ("scope_apology", "Scope apology 范围道歉", 3, [
        r"does not attempt to", r"beyond the scope of",
        r"not discussed in detail", r"outside the scope of this",
        r"不拟全面", r"限于篇幅", r"不在本文讨论范围", r"不展开讨论",
        r"本文不讨论", r"未予讨论",
    ]),
    ("throat_clearing", "Throat-clearing 垫话", 2, [
        r"it should be noted", r"it is worth (mentioning|noting|emphasi[sz]ing)",
        r"needless to say", r"as is well known",
        r"值得注意的是", r"需要指出的是", r"众所周知", r"不难发现",
        r"显而易见", r"毋庸置疑",
    ]),
    ("hedge_stack", "Hedge stacking 限定词叠加", 3, [
        r"may potentially", r"might possibly", r"could perhaps",
        r"may possibly", r"potentially could",
        r"可能在一定程度上", r"或许有助于", r"在某种意义上",
        r"可能具有潜在", r"潜在的积极作用", r"一定程度上的",
    ]),
    ("complexity_fog", "Complexity fog 复杂性雾", 2, [
        r"complex and context[- ]dependent", r"remains elusive",
        r"multiple factors are involved", r"the exact mechanism remains",
        r"机制十分复杂", r"受多种因素影响", r"具体机制尚不明确",
        r"作用机制复杂", r"尚不十分清楚",
    ]),
    ("limitation_leak", "Limitation leakage 局限前置", 2, [
        r"clinical validation remains limited",
        r"most evidence (comes from|is) preclinical",
        r"translation to patients is (still )?uncertain",
        r"临床验证仍有限", r"多为基础研究", r"临床证据有限",
        r"样本量较小", r"样本量有限",
    ]),
    ("future_escape", "Future-work escape 展望逃逸", 2, [
        r"further (studies|research) (are|is) (needed|warranted|required)",
        r"more research is (needed|warranted)",
        r"有待进一步研究", r"仍需深入探讨", r"有待深入研究",
        r"值得进一步探索", r"未来可进一步",
    ]),
    ("attribution_retreat", "Attribution retreat 归因退缩", 2, [
        r"it has been suggested that", r"researchers believe",
        r"some scholars (argue|believe)", r"it is (widely )?believed that",
        r"有学者认为", r"有研究认为", r"普遍认为",
    ]),
    ("balance_reflex", "Balance reflex 平衡反射", 1, [
        r"however, other studies report", r"results (have been|are) inconsistent",
        r"但也有研究得出相反", r"也有研究表明相反", r"结果尚不一致",
        r"结论尚不一致",
    ]),
    ("method_apology", "Method apology 方法道歉", 2, [
        r"although .* (gold standard|randomi[sz]ed).* (we|this study)",
        r"尽管.*金标准.*但本研究", r"虽然.*随机对照.*但本研究",
    ]),
    ("roadmap", "Roadmap without argument 目录式预告", 1, [
        r"^(section|chapter) \d+ (describes|discusses|covers|addresses)",
        r"第[一二三四五六七八九十\d]+部分(介绍|讨论|阐述|论述)",
        r"本文(首先|其次|再次|最后).{0,12}(介绍|讨论|阐述)",
    ]),
    ("conclusion_shrink", "Conclusion shrink 结论收缩", 2, [
        r"may have some potential benefit", r"might offer some benefit",
        r"可能为.*带来一定获益", r"可能具有一定.*作用",
        r"具有一定的.*价值", r"有一定的参考价值",
    ]),
    ("preemptive_caveat", "Pre-emptive caveat 预先让步", 1, [
        r"^although .* was once considered", r"^while .* is not simply",
        r"并非简单的", r"不仅仅是.*更是", r"曾被认为只是",
    ]),
]

COMPILED = [
    (pid, label, sev, [re.compile(p, re.IGNORECASE) for p in pats])
    for pid, label, sev, pats in PATTERNS
]

SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?\.])\s+|(?<=[。！？])")


@dataclass
class Flag:
    line: int
    pattern: str
    label: str
    severity: int
    sentence: str


def split_sentences(text: str) -> list[tuple[int, str]]:
    """Return (line_number, sentence) pairs, skipping code fences/headings."""
    out: list[tuple[int, str]] = []
    in_fence = False
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if line.startswith("```"):
            in_fence = not in_fence
            continue
        if in_fence or not line or line.startswith("#"):
            continue
        # Strip common markdown decoration that would break ^ anchors.
        line = re.sub(r"^[>\-\*\d\.]+\s+", "", line)
        for part in SENTENCE_SPLIT.split(line):
            sentence = part.strip()
            if len(sentence) >= 6:
                out.append((lineno, sentence))
    return out


def scan(text: str, min_severity: int = 1) -> list[Flag]:
    flags: list[Flag] = []
    for lineno, sentence in split_sentences(text):
        for pid, label, sev, regexes in COMPILED:
            if sev < min_severity:
                continue
            if any(r.search(sentence) for r in regexes):
                flags.append(Flag(lineno, pid, label, sev, sentence))
    return flags


def render_text(flags: list[Flag], total_sentences: int, source: str) -> str:
    counts = Counter(f.pattern for f in flags)
    density = (len(flags) / total_sentences * 100) if total_sentences else 0.0
    lines = [
        f"Defensive-writing scan: {source}",
        f"Sentences scanned: {total_sentences} · Flags: {len(flags)} "
        f"({density:.1f} per 100 sentences)",
        "",
    ]
    if not flags:
        lines.append("No candidate patterns found. Still apply the thesis test by hand.")
        return "\n".join(lines)
    lines.append("By pattern:")
    labels = {pid: label for pid, label, _, _ in PATTERNS}
    for pid, n in counts.most_common():
        lines.append(f"  {labels[pid]}: {n}")
    lines.append("")
    lines.append("Flagged sentences (apply the thesis test before editing):")
    for f in flags:
        lines.append(f"  L{f.line} [{f.label} · sev {f.severity}] {f.sentence}")
    lines.append("")
    lines.append(
        "Next step per flag: delete, convert, move, or quantify — in that "
        "order. See SKILL.md."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("file", help="Manuscript draft (.md or .txt)")
    parser.add_argument("--format", choices=["text", "json"], default="text")
    parser.add_argument("--min-severity", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument(
        "--fail-over", type=int, default=None, metavar="N",
        help="Exit 1 if flags exceed N (for CI / pre-submission checks)",
    )
    args = parser.parse_args(argv)

    path = Path(args.file)
    if not path.is_file():
        print(f"error: no such file: {path}", file=sys.stderr)
        return 2
    text = path.read_text(encoding="utf-8", errors="replace")
    total = len(split_sentences(text))
    flags = scan(text, min_severity=args.min_severity)

    if args.format == "json":
        print(json.dumps({
            "source": str(path),
            "sentences": total,
            "flag_count": len(flags),
            "flags": [asdict(f) for f in flags],
        }, ensure_ascii=False, indent=2))
    else:
        print(render_text(flags, total, str(path)))

    if args.fail_over is not None and len(flags) > args.fail_over:
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
