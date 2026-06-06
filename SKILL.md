---
name: research-paper-spine-analyzer
description: Analyze academic research papers from PDFs, Zotero attachments, local files, URLs, DOIs, arXiv links, or titles by combining evidence-grounded paper analysis with a PaperSpine-style logic map. Use when Codex needs to explain a paper's contribution, known problem, gap formation, model, objective, optimization strategy, constraints, mathematical formulas, results, limitations, and plain-language research logic.
---

# Research Paper Spine Analyzer

## Overview

Use this skill to turn a paper into a clear research logic spine, not a loose summary. It combines rigorous paper extraction with PaperSpine-style reasoning: known problem -> literature gap -> proposed model/mechanism -> formula logic -> evidence/results -> limitations.

Default to Chinese output when the user asks in Chinese. Keep paper titles, technical terms, variables, and formulas in English/LaTeX unless the user asks otherwise.

## Workflow

1. Identify the source.
   - Local PDF, DOC, DOCX, TXT, MD, HTML, Zotero storage path, DOI, arXiv URL/ID, paper URL, title, or citation.
   - Prefer user-supplied local/Zotero files over web copies.
   - For DOI/title/URL, use official publisher, arXiv, repository, or open-access PDF in that order.

2. Extract metadata and text.
   - For a DOI, arXiv link, title, or ambiguous citation, run:

```bash
python3 /path/to/skill/scripts/paper_lookup.py "<paper query>" -o /tmp/paper_metadata.json
```

   - For PDF/DOC/DOCX/HTML/text extraction, run:

```bash
python3 /path/to/skill/scripts/paper_to_text.py <paper-source> -o /tmp/paper_text.txt
```

   - If extraction is poor, say so and use the accessible sections carefully. Never pretend to have read missing full text.

3. Build an evidence map before answering.
   - Read abstract, introduction, related work, method/model, formulas, objective/loss, constraints, algorithm/optimization, experiments/results, conclusion, limitations, and appendices when available.
   - Capture where each key claim is supported: section name, page, equation number, table, or figure when possible.
   - Separate direct evidence from interpretation.

4. Recover the paper spine.
   - Find the controlling motivation in one sentence.
   - Explain how the authors find the gap: prior literature groups, what each group solves, what remains unsolved, and why the remaining problem matters.
   - For review papers, treat the taxonomy/classification framework as the model.
   - For method papers, identify the actual proposed mathematical or algorithmic mechanism.

5. Analyze formulas as logic, not decoration.
   - Preserve key equations in rendered LaTeX style using `\[` blocks.
   - Explain every important variable in plain language.
   - State what each term does: tracking, consensus, regularization, power sharing, penalty, feasibility, privacy, stability, etc.
   - Tie formulas back to the paper spine: which formula solves which part of the gap.
   - For formula-heavy papers, read `references/formula-spine-rubric.md`.

6. Produce the final answer.
   - Use the user's requested depth. For quick analysis, give a concise spine. For rigorous analysis, use the full structure from `references/output-template.md`.
   - Include a Mermaid logic map when the user asks for logic chain, gap flow, mechanism flow, or PaperSpine.
   - Avoid academic-language fog. Prefer plain explanations after technical statements.

## Required Analysis Fields

Always cover these fields unless the user asks for a narrower answer:

- Paper information: title, authors/year/venue, DOI/URL/local source.
- One-sentence spine.
- Known problem and contribution.
- How the authors found the gap.
- Model/framework/mechanism.
- Objective: mathematical objective, control objective, learning objective, or review objective.
- Optimization/solution/control strategy.
- Constraints and assumptions.
- Formula-level explanation.
- Results and progress over the known problem.
- Limitations and inferred weaknesses.
- Confidence and missing evidence.

## PaperSpine Logic Requirements

Do not stop at "the paper proposes X." Reconstruct this chain:

```text
Background pressure
-> Existing methods A/B/C and what each can do
-> Missing capability or contradiction
-> Why the missing capability matters
-> Proposed model/mechanism
-> Why this model/mechanism addresses the gap
-> Evidence used to claim progress
-> What remains weak or unsolved
```

For reviews, reconstruct:

```text
Field has many scattered methods
-> Authors choose organizing dimensions
-> Each dimension explains a different problem
-> Tables/figures compare methods
-> Review identifies underexplored combinations or weak assumptions
```

## Formula Handling

Use publish-style LaTeX rendering. Do not wrap formulas in plain code fences unless the user explicitly requests raw LaTeX.

Good:

\[
J(x)=\sum_i c_i x_i
\]

Bad:

```text
J(x)=sum_i c_i x_i
```

When translating formula logic, write in this order:

1. The formula.
2. What the variables mean.
3. What each term is trying to do.
4. What constraint/assumption makes the formula valid.
5. Which part of the paper gap it addresses.

## Bundled Resources

- `scripts/paper_lookup.py`: metadata lookup for DOI, arXiv, title, citation text, and open-access candidates.
- `scripts/paper_to_text.py`: local/URL PDF, DOC, DOCX, TXT, MD, and HTML text extraction.
- `references/formula-spine-rubric.md`: formula-level analysis guide.
- `references/output-template.md`: full answer template.
- `references/evidence-rubric.md`: evidence, constraints, results, and limitation checklist.

## Quality Rules

- Do not fabricate equations, metrics, datasets, constraints, or limitations.
- Mark inferred limitations explicitly as interpretation.
- If a paper has no optimization model, say that and map "optimization strategy" to the closest process: control law, algorithm, estimator, simulation protocol, taxonomy construction, or experimental comparison.
- For local/Zotero PDFs, cite the local file path in the final answer when useful.
- If using web sources, include source links in the final answer.
