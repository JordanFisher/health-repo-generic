---
name: external-docs
description: Manage external documents (papers, conversations, blog posts) with ID tracking and provenance. Use when saving reference material.
---

# External Docs Skill

Manage external documents (papers, conversations, proposals, blog posts) with ID tracking and provenance.

## When to Use
- Saving content from web searches or fetches
- Adding a new document to the knowledge base
- Extracting insights/questions from papers or articles
- Referencing external sources in entities
- Finding documents by ID

## Saving Downloaded Content (Recommended)

After using WebFetch/WebSearch to find important content, **save it with metadata**:

```python
from lib.external_docs import save_external_document

# After WebFetch returns content
doc_id, path = save_external_document(
    content=fetched_content,
    filename="2026-lipid-guideline-update.md",
    source_url="https://example.com/lipid-guideline-2026",
    summary="2026 lipid guideline update. Key change: lower ApoB target for high-risk patients.",
    provenance_why="Research on current lipid targets",
    tags=["cardiovascular", "guidelines", "evidence"],
    search_index=[
        "2026 lipid guideline update",
        "16-high memory stacks",
        "apob target high risk",
    ],
)
# Creates: external-docs/2511-xY7kP_2026-lipid-guideline-update.md
# Creates: external-docs/2511-xY7kP_2026-lipid-guideline-update.meta.yaml
```

This automatically:
- Generates a unique ID prefix
- Creates the .meta.yaml with full provenance
- Records download datetime and source URL

## Setup: Assign IDs to Existing Documents

When you add documents manually to `external-docs/`, run ID assignment:

```python
from lib.external_docs import ensure_doc_ids

# Assigns IDs to any files without them
renamed = ensure_doc_ids()
# Files renamed: "paper.pdf" → "2511-xY7kP_paper.pdf"
```

The ID prefix format is `YYMM-XXXXX_filename.ext`.

## Reading Documents

```python
from lib.external_docs import open_doc, get_doc_path, list_docs

# List all documents
for doc in list_docs():
    print(f"{doc['id']}: {doc['name']} ({doc['size_kb']} KB)")

# Read document content by ID
content = open_doc("2511-xY7kP")

# Get path to document
path = get_doc_path("2511-xY7kP")
```

## Extracting Entities with Proper Provenance

When extracting insights, questions, or goal proposals from external docs, **always use `doc_provenance_why`**:

```python
from lib.external_docs import doc_provenance_why, open_doc
from lib.session import init_session, get_provenance
from lib.create import create_insight, create_question

DOC_ID = "2511-xY7kP"

# Initialize session
init_session()
provenance = get_provenance(f"Analyzing external doc {DOC_ID}")

# Create insight with doc reference in provenance_why
insight = create_insight(
    content="Key finding from the paper about e-beam column costs",
    provenance=provenance,
    provenance_why=doc_provenance_why(DOC_ID, "E-beam column cost analysis"),
    tags=["ebeam", "cost"],
    confidence=6,
)

# Create question
question = create_question(
    question="Can we validate the $500/column target from the paper?",
    provenance=provenance,
    provenance_why=doc_provenance_why(DOC_ID, "Validates key economic assumption"),
    priority=2,
    tags=["ebeam", "cost"],
)
```

The `doc_provenance_why` function generates standardized strings:
```
"Extracted from external doc 2511-xY7kP: E-beam column cost analysis"
```

## Workflow: Analyzing a New Document

1. **Add document to `external-docs/`**

2. **Assign ID:**
   ```python
   from lib.external_docs import ensure_doc_ids
   ensure_doc_ids()
   ```

3. **Read and analyze:**
   ```python
   content = open_doc("2511-xY7kP")
   # Review content, identify key insights, questions, goal proposals
   ```

4. **Extract entities with proper provenance:**
   - Use `doc_provenance_why(doc_id, context)` for all `provenance_why` fields
   - Link to relevant goals
   - Tag appropriately

5. **Commit the document and new entities**

## Document Types

External docs can include:
- **Papers:** Academic papers, technical reports
- **Conversations:** Chat logs, meeting notes
- **Proposals:** Internal proposals, RFCs
- **Blog posts:** Technical articles
- **Specifications:** Datasheets, standards documents

## Important

- **Always assign IDs** before referencing documents
- **Always use `doc_provenance_why`** when extracting entities from external docs
- **Document IDs are permanent** - don't rename files after ID assignment
- **Entities trace back** to source docs via provenance_why
