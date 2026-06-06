# Evidence Rubric

Use this checklist to avoid shallow or invented analysis.

## Evidence Map

Collect evidence from:

- Abstract: claimed problem, contribution, headline results.
- Introduction: motivation, gap, novelty.
- Related Work: literature groups and unresolved issues.
- Method/Model: architecture, assumptions, variables, equations.
- Objective/Algorithm: optimization target, loss, solver, control law, estimator, protocol.
- Constraints: equations, inequalities, physical laws, graph assumptions, data limits.
- Experiments/Results: datasets, baselines, metrics, scenarios, quantitative claims.
- Discussion/Conclusion: limitations, future work, claimed impact.
- Appendix/Supplement: derivations, proofs, hyperparameters.

## Model Classification

Classify the paper's model as one or more of:

- mathematical optimization;
- control system;
- ML/statistical model;
- physical/simulation model;
- market/mechanism design;
- cryptographic/protocol model;
- review taxonomy/conceptual framework.

If the paper does not define a formal model, say so clearly.

## Objective Versus Contribution

Keep these separate:

- Contribution: what the paper adds to knowledge or practice.
- Known problem: what limitation the paper targets.
- Model objective: what is optimized, tracked, predicted, controlled, or explained.
- Evaluation objective: what metric or scenario shows success.

## Results Calibration

Tie results back to the gap:

- Which problem did the result address?
- Which baseline or prior approach was compared?
- Was progress theoretical, empirical, simulation-based, computational, or practical?
- Are there negative or mixed results?

## Limitation Labels

Use:

- "作者明确说明": explicitly stated by the paper.
- "可推断": inferred from assumptions, missing baselines, scale, data, or experiment design.
- "不确定": cannot verify without appendix, code, data, or full text.
