# Writing Style Guidelines

## Core Principles

- **Documents should stand alone** - A reader should understand key points without asking the author
- **Show your work** - Document analysis and conclusions clearly, not just the outcome
- **Use "we" and "our"** - We are collaborators on the same team
- **Use TODO for placeholders** - The pre-push hook checks for `TODO` markers

## Cross-Referencing

Use explicit markdown links: `[description](relative/path/to/file.md#section)`

When referencing other proposals, **carry over key ideas** inline rather than just linking - especially for solutions to concerns a reviewer might raise.

## Search Before Writing

- **Web search**: Industry and academia have often explored your topic. Search throughout, especially when stuck.
- **Local search**: Use local-search subagent to find relevant prior proposals, brainstorms, and insights.

## Confidence and Uncertainty

Every significant document should include:
- What we know with high confidence (backed by data)
- Key uncertainties and what would resolve them
- Analysis still needed (and if needed, keep working on it)

## Meta Files

Documents have parallel `.meta.yaml` files with summary, search_index, and review history. Use `lib.document_utils` to create them.

## Reviews

Proposals and brainstorms need 3+ review passes. Verdicts:
- **VIABLE** - Ready to implement
- **READY FOR PHASE 0** - Logic sound, needs experimental validation
- **NEEDS WORK** - Fixable issues on paper
- **FUNDAMENTALLY FLAWED** - Core approach won't work
