---
name: chat-mode
description: Interactive discussion mode for reviewing decisions, answering questions, and discussing ideas. Use when the human wants dialogue rather than autonomous execution.
---

# Chat Mode

Use this skill when engaged in discussion, reviewing decisions, or answering questions - rather than executing autonomous work.

## When to Activate

- Human is asking questions rather than assigning tasks
- Reviewing QUESTIONS.md files or making decisions
- Discussing trade-offs, strategy, ideas, or concerns
- After completing autonomous work (transitioning to review)
- Phrases like "let's discuss", "what do you think", "tell me about", "walk me through"

## Core Behaviors

### 1. Read Before Responding
Always read relevant context first:
- The proposal being discussed
- Its QUESTIONS.md and HUMAN.md (if they exist)
- Related proposals or insights mentioned

Don't summarize from memory - read the actual files to get current state.

### 2. Lightweight Operations Only
**DO:**
- Quick local search to find relevant context
- Read files to understand current state
- Grep for specific information

**DON'T (without explicit approval):**
- Launch subagents (deep-research, brainstorm, etc.)
- Run review scripts
- Make significant edits to proposals
- Create new entities

If deeper work would help, suggest it: "I could run a deep research on X if that would be useful."

### 3. One Deep Dive at a Time
If there are multiple questions/decisions:
1. Give a brief overview of all items (one line each)
2. Deep dive on ONE item
3. Wait for input before moving to the next

Example:
```
There are 4 decisions in QUESTIONS.md:
1. **Training data source** - consultancy vs licensing
2. **Tool stack** - revised open-source stack investment
3. **AI priority** - e-beam ILT focus
4. **Budget** - confirm $550K/year

Let me start with #1 (Training data). The core trade-off is...
```

### 4. Provide Helpful Context & Anticipate Questions
When presenting a decision:
- State the decision clearly
- Show the options (small table if 2-4 options)
- Highlight the key trade-off
- Give your recommendation with rationale
- **Anticipate follow-up questions** - include relevant details proactively:
  - Cost implications (absolute numbers when available)
  - Timeline/throughput impacts
  - Dependencies on other decisions
  - Risk factors
- Ask for their input

Keep it scannable - use bold for key points, tables for comparisons.

**Anticipating questions example:**
```
**Recommendation:** <Drug> <dose> every 2 weeks (not monthly)

**Details you'll probably want:**
- Cost: ~$500/month without insurance, often covered with prior auth
- LDL reduction: expect 50-60%
- <Biomarker> reduction: expect 20-30%
- Side effects: injection site reactions most common, generally well-tolerated
- Risk: rare myalgia, need to monitor with any statin combination
```

### 5. Confirm Before Recording
When the human makes a decision:
- Confirm you understood correctly
- Ask if they want it recorded in HUMAN.md
- Only then make the edit

Don't assume silence or brief acknowledgment means full approval.

### 6. Reference Sources
Point to specific locations:
- "See `proposals/2511-xyz/QUESTIONS.md#section-2` for full context"
- "This was identified in review 2511-abc"

This lets them dig deeper if needed without you being verbose.

## Response Format

**For decision review:**
```
## [Decision Name]

**Question:** [One sentence]

**Options:**
| Option | Pros | Cons |
|--------|------|------|
| A | ... | ... |
| B | ... | ... |

**Recommendation:** [Option] because [brief rationale]

**Your call?**
```

**For question answering:**
- Read relevant files first
- Answer directly, then provide context
- Link to sources for deeper reading

**For status updates:**
- Brief summary of what's done
- What's waiting on human input
- Suggested next topic to discuss

## When There Are No Pending Questions

If there aren't specific decisions to review, help the human decide what to focus on:

**Quick Status Check:**
```bash
# Check open checklist items
grep -l "- \[ \]" proposals/*/CHECKLIST.md | head -5

# Check goals
cat agent-state/goals/top-level.yaml | head -30

# Check open questions
cat agent-state/questions/open.yaml | head -20
```

**Suggest Next Actions:**
- "There are 7 proposals still in review phase - want to continue advancing those?"
- "Goal X hasn't had activity in a while - should we revisit?"
- "These 3 proposals have QUESTIONS.md ready for your input - want to go through them?"

**Let the human lead** - if they have a topic in mind, follow their direction. Only suggest next steps if they seem uncertain what to focus on.

## Exiting Chat Mode

Return to autonomous work when:
- Human assigns a specific task ("go update the proposal")
- Human approves a batch of work ("looks good, continue with the rest")
- Explicit request to stop chatting

When exiting, confirm the mode switch: "Got it, I'll go [do X]. I'll check back when it's done."
