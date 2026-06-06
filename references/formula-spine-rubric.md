# Formula Spine Rubric

Use this reference when the paper contains control laws, optimization models, losses, proofs, simulations, or physical equations.

## Formula Inventory

Collect the key formulas before writing:

| Formula ID | Location | Formula Role | Variables | Plain Meaning | Gap Link |
|---|---|---|---|---|---|
| Eq. 1 | page/section | objective/control law/constraint | core symbols | what it does | which problem it solves |

Prioritize formulas that define:

- state variables, decision variables, model inputs/outputs;
- objective functions, losses, costs, rewards, or evaluation criteria;
- constraints, feasibility conditions, physical laws, stability conditions;
- control laws, update rules, consensus terms, estimators, observers, filters;
- transformations that create the main contribution.

## Explain Terms By Function

For each important term, label its job:

- Tracking term: pushes a state toward a reference.
- Consensus term: pushes agents/nodes/devices toward agreement.
- Sharing term: enforces proportional allocation or fairness.
- Penalty/regularization term: discourages large actions, complexity, or instability.
- Feasibility term: enforces physical, data, budget, network, privacy, or safety limits.
- Transformation term: changes coordinates so a hard problem becomes simpler.
- Stability term: supports convergence, boundedness, or robustness.

## Formula-To-Gap Logic

Do not only translate symbols. Connect the formula to the paper's logic:

```text
The gap is X.
The formula introduces Y.
Y matters because it changes Z.
Therefore the formula addresses X by ...
```

Example patterns:

- A consensus term addresses decentralization because each agent only needs neighbor information.
- A normalized power-sharing term addresses capacity differences because it compares output relative to rating.
- A coordinate transformation addresses heterogeneous physics because it maps different cases into one common form.
- A privacy-preserving aggregation formula addresses bid privacy because computation occurs without revealing individual values.

## Constraints And Assumptions

Separate these:

- Explicit constraints: equations/inequalities in the paper.
- Validity assumptions: small-angle approximations, convexity, communication graph connectivity, bounded delays, linearization point, data distribution.
- Implementation constraints: solver, sampling time, filter bandwidth, computational cost, communication protocol.
- Experimental constraints: benchmark size, load type, simulation-only evidence, hardware limitations.

## Stability And Control Papers

For control papers, always look for:

- plant/model equation;
- control law;
- equilibrium or reference point;
- linearization or Lyapunov function;
- characteristic equation/eigenvalues/root locus;
- practical validation under disturbances, load changes, parameter changes, or topology changes.

Explain stability formulas in plain language: what must remain bounded, what converges, and under what assumptions.
