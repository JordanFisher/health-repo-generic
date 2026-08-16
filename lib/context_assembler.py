"""Shared context assembler: build named "bundles" of documents from their .meta.yaml.

A bundle is a named view (e.g. "claude" for CLAUDE.md, "review" for the tri-review
patient context). Each file declares its tier per bundle:
  - the "claude" bundle reads the `claude_md` field (full | long | short | none)
  - any other bundle reads `bundles[<name>]`

Tiers: full = inline the body · long = inline `summary` · short = inline `summary_short`
       · none/absent = excluded.

Consumers: scripts/synthesize_agent.py (CLAUDE.md) and lib/review_prompts.py (review bundle).
"""

from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent

# Ordering hint for `full`-tier docs within a bundle (filenames). Unlisted -> alphabetical after.
FULL_SPINE_ORDER = [
    "IMPORTANT.md",
    "current-protocol.md",
    "profile-digest.md",
]


def _doc_title(doc_path: Path) -> str:
    """First markdown H1 in the doc, else a title-cased filename."""
    try:
        for line in doc_path.read_text().splitlines():
            if line.startswith("# "):
                return line[2:].strip()
    except OSError:
        pass
    return doc_path.stem.replace("-", " ").replace("_", " ").title()


def collect_docs() -> list[tuple]:
    """All (doc_path, meta) pairs that have a loadable .meta.yaml."""
    from lib.document_utils import load_meta_yaml

    out = []
    for meta_file in REPO_ROOT.rglob("*.meta.yaml"):
        base = str(meta_file)[: -len(".meta.yaml")]
        doc_path = None
        for ext in (".md", ""):
            cand = Path(base + ext)
            if cand.exists():
                doc_path = cand
                break
        if doc_path is None:
            continue
        try:
            meta = load_meta_yaml(doc_path)
        except Exception:
            continue
        if meta is None:
            continue
        out.append((doc_path, meta))
    return out


def tier_for(meta, bundle: str) -> str:
    """Tier of a file within a bundle. 'claude' is sourced from claude_md; others from bundles."""
    if bundle == "claude":
        return getattr(meta, "claude_md", "none") or "none"
    return (getattr(meta, "bundles", None) or {}).get(bundle, "none")


def _spine_key(item: tuple) -> tuple:
    name = item[0].name
    idx = FULL_SPINE_ORDER.index(name) if name in FULL_SPINE_ORDER else len(FULL_SPINE_ORDER)
    return (idx, str(item[0]))


def assemble_full(bundle: str, docs: list[tuple] | None = None) -> str:
    """Concatenate the bodies of every `full`-tier doc in the bundle, in spine order."""
    docs = docs if docs is not None else collect_docs()
    full = [(p, m) for p, m in docs if tier_for(m, bundle) == "full"]
    parts = []
    for doc_path, _meta in sorted(full, key=_spine_key):
        parts.append(doc_path.read_text().strip())
    return "\n\n".join(parts)


def render_index(
    bundle: str, docs: list[tuple] | None = None, heading: str = "Reference Index"
) -> str:
    """Build a tag-grouped index of every long/short-tier doc in the bundle."""
    docs = docs if docs is not None else collect_docs()
    by_tag: dict[str, list[tuple]] = {}
    for doc_path, meta in docs:
        if tier_for(meta, bundle) not in ("short", "long"):
            continue
        tag = (meta.tags or ["uncategorized"])[0]
        by_tag.setdefault(tag, []).append((doc_path, meta))

    if not by_tag:
        return ""

    lines = [f"## {heading}", ""]
    lines.append(
        "Files not inlined above. **short** = one-line pointer (open the file for detail); "
        "**long** = key takeaways (usually no need to open). Anything not listed here is "
        "search-only via `scripts/local_search.py`."
    )
    lines.append("")
    for tag in sorted(by_tag):
        lines.append(f"### {tag}")
        lines.append("")
        entries = by_tag[tag]
        shorts = sorted(
            (e for e in entries if tier_for(e[1], bundle) == "short"), key=lambda x: str(x[0])
        )
        longs = sorted(
            (e for e in entries if tier_for(e[1], bundle) == "long"), key=lambda x: str(x[0])
        )
        for p, m in shorts:
            rel = p.relative_to(REPO_ROOT)
            lines.append(f"- [{_doc_title(p)}]({rel}) — {m.summary_short or m.summary}")
        if shorts and longs:
            lines.append("")
        for p, m in longs:
            rel = p.relative_to(REPO_ROOT)
            lines.append(f"**[{_doc_title(p)}]({rel})**")
            lines.append("")
            lines.append(m.summary)
            lines.append("")
        lines.append("")
    return "\n".join(lines).strip()
