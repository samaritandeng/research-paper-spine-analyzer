# Output Template

Use this full structure for rigorous literature-review analysis. Compress it when the user asks for a short answer.

## 文献信息

- 标题：
- 作者/年份/venue：
- DOI/URL/本地路径：
- 来源：

## 一句话 Spine

Write the paper's controlling logic in 1-2 sentences.

## Logic Map

Use Mermaid when helpful:

```mermaid
flowchart TD
  A["Known problem"]
  B["Prior methods and limits"]
  C["Gap"]
  D["Proposed model/mechanism"]
  E["Evidence/results"]
  F["Limitations"]
  A --> B --> C --> D --> E --> F
```

## 1. Contribution 与已知问题

- 已知问题：
- 主要 contribution：
- 相比已有方法的新意：
- 证据位置：

## 2. 作者怎么找到 Gap

Explain the literature logic:

| Literature Group | What It Solves | What It Cannot Solve | How This Creates The Gap |
|---|---|---|---|

Then state the real gap in one sentence.

## 3. 建立了什么模型/框架

- 模型名称/类型：
- 核心变量、组件或模块：
- 关键假设：
- 重要机制：

For review papers, describe the taxonomy as the model.

## 4. 公式层面的逻辑

For each important equation:

\[
\text{formula here}
\]

- 变量含义：
- 每一项在做什么：
- 对应解决哪个 gap：
- 约束/假设：

## 5. 模型目标是什么

- 研究目标：
- 数学目标/控制目标/评价目标：
- 优化变量、控制变量或学习对象：

## 6. 优化/求解/控制策略

- 算法或控制策略：
- 损失项、权重、调参、近似或分解：
- 数据、实验或仿真设置：

## 7. Constraints

- 显式数学约束：
- 物理/通信/数据/资源约束：
- 隐含假设与边界条件：

## 8. 成果与进步

- 主要实验结果：
- 相对 baseline 的提升：
- 对已知问题的推进：

## 9. 缺点

- 作者明确承认的 limitation：
- 从方法和实验中可推断的弱点：
- 适用边界与后续改进：

## 可信度与缺口

State what is directly supported by the paper and what needs appendix/code/data/full text.
