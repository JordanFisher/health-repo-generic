"""Pre-commit hook (WARN-ONLY): if a file with `sync_with` partners changed but a
partner didn't, warn so coupled docs don't drift. Never blocks (always exits 0).

Coupling is declared in each file's `.meta.yaml` `sync_with:` list and treated as
bidirectional: if A lists B, changing A without B (or B without A) warns.
"""

import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(REPO_ROOT))

from lib.document_utils import load_meta_yaml  # noqa: E402


def _doc_for_meta(meta_file: Path) -> Path | None:
    base = str(meta_file)[: -len(".meta.yaml")]
    for ext in (".md", ""):
        cand = Path(base + ext)
        if cand.exists():
            return cand
    return None


def build_coupling_graph() -> dict[str, set[str]]:
    """Bidirectional path -> {coupled paths}, from every meta's sync_with."""
    graph: dict[str, set[str]] = {}
    for meta_file in REPO_ROOT.rglob("*.meta.yaml"):
        doc = _doc_for_meta(meta_file)
        if doc is None:
            continue
        try:
            meta = load_meta_yaml(doc)
        except Exception:
            continue
        if meta is None or not getattr(meta, "sync_with", None):
            continue
        a = str(doc.relative_to(REPO_ROOT))
        for partner in meta.sync_with:
            b = partner.strip()
            graph.setdefault(a, set()).add(b)
            graph.setdefault(b, set()).add(a)
    return graph


def staged_files() -> set[str]:
    out = subprocess.run(
        ["git", "diff", "--cached", "--name-only"],
        capture_output=True,
        text=True,
        cwd=REPO_ROOT,
    )
    return {line.strip() for line in out.stdout.splitlines() if line.strip()}


def main() -> int:
    changed = staged_files()
    if not changed:
        return 0
    graph = build_coupling_graph()
    warnings = []
    for f in sorted(changed):
        partners = graph.get(f, set())
        missing = sorted(p for p in partners if p not in changed)
        if missing:
            warnings.append((f, missing))
    if warnings:
        print("\n⚠️  sync-coupling: you changed a file but not its coupled partner(s):")
        for f, missing in warnings:
            print(f"   {f}")
            for p in missing:
                print(f"      → also consider updating: {p}")
        print("   (warn-only — commit not blocked. Update partners or proceed if intentional.)\n")
    return 0  # never block


if __name__ == "__main__":
    sys.exit(main())
