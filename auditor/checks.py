"""Deterministic checks. No AI: every finding here is a reproducible rule result."""
import re
import unicodedata
from collections import Counter

# {{name}}, {name}, %(name)s, %1$s, %s / %d / %.2f. A bare "50 % der" is not a placeholder.
PLACEHOLDER = re.compile(
    r"\{\{\s*[\w.]+\s*\}\}|\{[\w.]*\}|%\(\w+\)[sdf]|%(?:\d+\$)?(?:\.\d+)?[sdf@](?![A-Za-z])"
)
TAG = re.compile(r"</?[A-Za-z][^<>]*>")
SEPARATORS = ".,٬٫"
NUMBER = re.compile(rf"\d+(?:[{SEPARATORS}]\d+)*")
# Urdu marks count as equal to their Latin counterparts.
END_MARKS = {"!": "!", "?": "?", "؟": "?", ".": ".", "۔": ".", ":": ":", "…": "…"}


def _finding(key, kind, detail, source, target):
    return {"key": key, "type": kind, "detail": detail, "source": source, "target": target}


def _numbers(text):
    text = TAG.sub(" ", PLACEHOLDER.sub(" ", text))
    # Urdu and Arabic digits compare equal to 0-9; separators are ignored.
    return Counter("".join(str(unicodedata.digit(c)) for c in n if c not in SEPARATORS) for n in NUMBER.findall(text))


def _end_mark(text):
    text = TAG.sub("", text).strip()
    if text.endswith("..."):
        return "…"
    return END_MARKS.get(text[-1:], "")


def _show(counter):
    return ", ".join(sorted(counter.elements())) or "none"


def formatting_problems(source, target):
    problems = []
    if Counter(TAG.findall(source)) != Counter(TAG.findall(target)):
        problems.append(
            f"markup tags differ (source: {_show(Counter(TAG.findall(source)))}; "
            f"translation: {_show(Counter(TAG.findall(target)))})"
        )
    if _numbers(source) != _numbers(target):
        problems.append(
            f"numbers differ (source digits: {_show(_numbers(source))}; "
            f"translation digits: {_show(_numbers(target))})"
        )
    if _end_mark(source) != _end_mark(target):
        problems.append(
            f"end punctuation differs (source: '{_end_mark(source)}'; translation: '{_end_mark(target)}')"
        )
    if source.count("\n") != target.count("\n"):
        problems.append("line break count differs")
    if (source != source.strip()) != (target != target.strip()):
        problems.append("leading or trailing whitespace differs")
    return problems


def run_checks(source, target):
    """Compare two flat {key: text} catalogs. At most one finding per key and type."""
    findings = []
    for key, src in source.items():
        if key not in target:
            findings.append(_finding(key, "missing_key", "Key is absent from the translation file.", src, None))
            continue
        tgt = target[key]
        if not isinstance(tgt, str) or not tgt.strip():
            if src.strip():
                findings.append(_finding(key, "empty_translation", "Translation has no text.", src, tgt))
            continue
        want, got = Counter(PLACEHOLDER.findall(src)), Counter(PLACEHOLDER.findall(tgt))
        if want != got:
            detail = f"Missing: {_show(want - got)}. Unexpected: {_show(got - want)}."
            findings.append(_finding(key, "placeholder_mismatch", detail, src, tgt))
        problems = formatting_problems(src, tgt)
        if problems:
            findings.append(_finding(key, "formatting_mismatch", "; ".join(problems), src, tgt))
    for key in target.keys() - source.keys():
        findings.append(_finding(key, "unexpected_key", "Key does not exist in the source.", None, target[key]))
    return findings
