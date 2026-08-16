# Proposal Checklist

This checklist guides the full proposal development workflow. Use `scratchpad.md` for working notes.

## Phase 1: Context Gathering

- [ ] **Read parent proposal (first pass)** - If `parent_proposal_id` exists, read parent for context, constraints, and relevant findings
- [ ] **Initial problem-solving session** - Use brainstorm subagent (`Task(subagent_type="brainstorm", ...)`) to explore the problem space
- [ ] **Local search** - Search knowledge base for related proposals, insights, and prior work

## Phase 2: Research & Drafting

- [ ] **Deep research (if needed)** - Use deep-research subagent for external data, papers, specs, costs
- [ ] **Draft proposal** - Write initial proposal.md based on brainstorm and research findings
- [ ] **Second problem-solving session (if stuck)** - Another brainstorm pass if hitting blockers or need fresh perspectives

## Phase 3: Review Cycle

- [ ] **First review** - Get second opinion (Gemini) or self-critique on initial proposal
- [ ] **Address first review** - Update proposal based on feedback, log changes in scratchpad.md
- [ ] **Evaluate: more iteration needed?** - Decide if proposal needs more problem-solving or research
- [ ] **Additional problem-solving/research** - If yes, run brainstorm or deep-research again
- [ ] **Second review** - Get follow-up review after revisions
- [ ] **Address second review** - Update proposal, iterate as needed

## Phase 4: Sub-Proposals (if applicable)

- [ ] **Sub-proposals identified** - Determine if complex areas need their own proposals
- [ ] **Sub-proposals created** - Kick off sub-proposals with their own checklists
- [ ] **Sub-proposal findings integrated** - Copy key findings, images, data from sub-proposals
- [ ] **Post-integration review** - Get second opinion after integrating sub-proposals

## Phase 5: Human Interaction

- [ ] **Create QUESTIONS.md** - List all open questions, unresolved issues, and decisions needing human input
- [ ] **Human provides answers** - Answers go in HUMAN.md (or inline in QUESTIONS.md)
- [ ] **Iterate on answers** - Update proposal based on human input
- [ ] **More questions?** - If new questions arise, add to QUESTIONS.md and repeat
- [ ] **Human accepts** - Continue iterating until human approves current state

## Phase 6: Finalization

- [ ] **Read parent proposal (second pass)** - Re-read parent for final integration check and consistency
- [ ] **Polish proposal** - Run polish subagent (`Task(subagent_type="polish", ...)`) for final cleanup
- [ ] **Check polish proposal** - Make sure the new proposal has all your key points and no issues
- [ ] **Diagrams and images generated** - Create visual aids (do this last)
- [ ] **Update parent proposal** - If this is a sub-proposal, integrate findings into parent
- [ ] **Final review (if significant changes)** - One more second opinion if major edits made

## Status

**Current stage:** _Not started_

**Review history:**
<!-- - YYYY-MM-DD: Review ID - [verdict] - [brief summary] -->

## Directory Structure

This proposal directory should contain:
- `proposal.md` - The main proposal document
- `proposal.meta.yaml` - Metadata (auto-generated)
- `scratchpad.md` - Working notes, brainstorm outputs, research findings
- `CHECKLIST.md` - This file (checklist only, no notes!)
- `QUESTIONS.md` - Open questions for human input (created in Phase 5)
- `HUMAN.md` - Human answers and decisions (created in Phase 5)
- `reviews/` - Review files from second opinions and critiques
