# Anti-Defensive Writing · 防预防性写作

A bilingual (Chinese / English) agent skill plus a zero-dependency scanner
that remove **defensive writing** from academic manuscripts: sentences that
only pre-empt reviewer objections, apologise for scope, stack hedges, or
bury the claim under caveats — and therefore do not advance the argument.

一个中英双语的学术写作 skill，附带零依赖扫描脚本，专门删论文里的
**预防性 / 防御性写作**：只为防审稿人挑刺、为范围道歉、叠限定词、
把主张埋进 caveat 里的句子。它们不推进论证，所以删、改、移、量化，
而不是润色。

## Why

Strong papers are not the ones with the fewest qualifiers. They are the
ones where every sentence states a claim, supplies evidence, draws a
causal link, marks a real boundary, or names a consequence. Defensive
sentences do none of these; they make the reader meet the author's
anxiety before the author's claim. This project codifies how to find
them (twelve named patterns), how to fix them (delete → convert → move →
quantify), and what must never be deleted in the process (real
uncertainty with numbers, safety boundaries, disclosures, null results).

## What's inside

```text
skills/anti-defensive-writing/
  SKILL.md                      the skill: thesis test, 12 patterns,
                                section rules, rewrite operations,
                                guardrails, worked zh/en examples
  scripts/defensive_scan.py     zero-dependency scanner (zh + en)
examples/                       before/after sample drafts
tests/                          pytest suite for the scanner
```

## Use the skill

Copy `skills/anti-defensive-writing/` into your agent's skills directory
(Claude Code, Codex, or any SKILL.md-compatible runtime), then ask it to
revise a draft. The skill instructs the agent to state the thesis first,
flag sentences by pattern, apply delete/convert/move/quantify in order,
and report the deletion list — not just hand back a cleaned draft.

## Use the scanner directly

```bash
python3 skills/anti-defensive-writing/scripts/defensive_scan.py draft.md
python3 skills/anti-defensive-writing/scripts/defensive_scan.py draft.md --format json
python3 skills/anti-defensive-writing/scripts/defensive_scan.py draft.md --fail-over 10
```

The scanner flags candidate sentences by pattern and severity. It finds
smoke, not fire: each flag still faces the thesis test in `SKILL.md`
before anything is cut. `--fail-over N` exits non-zero when flags exceed
N, for pre-submission or CI checks.

Try it on the samples:

```bash
python3 skills/anti-defensive-writing/scripts/defensive_scan.py examples/sample_zh.md
python3 skills/anti-defensive-writing/scripts/defensive_scan.py examples/sample_en.md
```

## Tests

```bash
python3 -m pytest tests/ -q
```

## Design notes

- **Function over keywords.** Patterns are defined by what a sentence
  does, with zh/en surface forms as recognition aids. A flagged phrase
  prompts the thesis test; it is not an automatic deletion.
- **Guardrails are part of the skill.** Confidence intervals, adverse
  events, scope boundaries that prevent misreading, disclosures, and
  null results are explicitly protected. Removing protection is the
  goal; removing honesty is the failure mode.
- **Original text.** The rules generalise a writing discipline the
  author applied to a biomedical review; all examples here were written
  for this project. No third-party skill text is reproduced.

## License

MIT. See `LICENSE`.
