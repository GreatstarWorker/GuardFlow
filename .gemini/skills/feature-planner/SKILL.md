---
name: feature-planner
description: >-
  Registers development tasks in TASKS.md and generates detailed, consistent
  proposal.md and plan.md files based on provided system design documents. Use
  this skill when a user provides a design plan and asks to create a task,
  proposal, and development plan.
---

# Feature Planner Skill

## 🎯 Core Objective
When provided with a "System Design Document" or "Feature Requirement", this skill registers the development task in the project in a standardized way and generates high-quality, consistently formatted `proposal.md` (Design Proposal) and `plan.md` (Execution Plan).

## 📝 Execution Workflow

### 1. Register Development Task (Update TASKS.md)
- **Locate/Create Section**: Find the `# 开发任务记录` (Development Tasks Record) section at the end of `TASKS.md`. Create it if it doesn't exist.
- **Assign UID**: Assign an independent UID by incrementing from existing tasks within this section.
- **Generate Branch Name**: Create a standard development branch name based on the feature description (Format: `feature/<feature-short-name>`).
- **Append Record**: Append a row to the Markdown table containing: `UID`, `简述` (Summary), `创建时间` (Creation Time), `分支名` (Branch Name), `开发状态` (Status - default to "未开始" / Not Started), `设计方案` (Proposal - pointing to `./TASKS/开发任务-(UID: {uid})/proposal.md`), `计划` (Plan - pointing to `./TASKS/开发任务-(UID: {uid})/plan.md`).

### 2. Generate Design Proposal (proposal.md)
Extract core information from the original design document and strictly follow this standard structure in the corresponding `proposal.md`:
- **Architecture Goals and Metrics**: Clearly list core metrics. Key thresholds MUST be labeled as "**目标值**" (Target Value). Specific **test protocols** and **scope of application** MUST be supplemented. Edge case/gray area states (e.g., `suspect_attack`) MUST have a clearly defined routing logic and explicit mention of whether they count toward false positive/negative metrics.
- **Core Design and Pipeline**: Concisely distill the system's processing logic or decision boundaries.
- **Fixed Schema Definitions**: For any interacting data structures (e.g., configurations, model bundle structures, API inputs/outputs, Kafka message protocols), **DO NOT just provide text descriptions. You MUST define fixed Schema structures using JSON or similar formats.**
- **Implementation Phases**: Divide the overall implementation into clear phases (e.g., Phase 0 ~ Phase N).
  - **Mandatory Requirements**: Phase 0 MUST include "环境准备与分支创建" (Environment Preparation and Branch Creation). For "数据准备" (Data Preparation), you cannot just use a single vague sentence; you MUST explicitly specify the different types of datasets that need to be prepared.

### 3. Generate Execution Plan (plan.md)
Based on the phase breakdown in `proposal.md`, translate it into an actionable, predictable, and verifiable Todo list. You MUST strictly adhere to the following Markdown formatting style:
- **Top Dashboard**: Include the last updated date and current status (Completed / To Be Executed).
- **File Navigation**: List the core files expected to be modified or created as an ASCII tree, accompanied by a status Emoji (✅, ⬜) and brief Chinese annotations.
- **Task Breakdown (Core Requirements)**:
  - Divide each Phase into specific subtasks like `1.1`, `1.2`, etc.
  - Each subtask **MUST** contain these exact fields:
    - `### [ ] X.X 任务名称` (Task Name)
    - `**描述**:` (Description - one sentence clarifying the goal).
    - `**文件**:` (Files - paths of files involved).
    - `**预计耗时**:` (Estimated Time - e.g., 20 分钟, 0.5 天).
    - `**依赖**:` (Dependencies - previous task IDs).
    - `**验收标准**:` (Acceptance Criteria - as a `- [ ]` list of specific, objective, verifiable actions, e.g., specific git commands, file modifications, script execution results).
    - `**完成时间**:` (Completion Time - leave blank).
    - `**备注**:` (Remarks - leave blank).
  - **Mandatory Rules**:
    - **Independent Data Tasks**: If data processing is involved, "Dataset Construction" MUST be broken down into independent, verifiable tasks.
    - **Environment and Manual Testing**: If dealing with low-level permissions (e.g., sudo), specific environment packet captures, or complex local debugging, you **MUST dedicate a separate task to "编写人工测试指南" (Write Manual Testing Guide)**.
    - Phase 0 MUST have an acceptance criterion for creating the git branch.
    - The final Phase MUST have acceptance criteria for Code Review and Merge.
- **Task Dependency Graph**: At the bottom of the document, use an ASCII tree to show the dependency flow of all subtasks.
- **Task Execution Record**: Leave a placeholder `- [ ] 尚未开始执行` (Not Yet Started) at the very bottom.

## ⚠️ Quality Control Guardrails
1. **Absolute Stylistic Consistency**: NEVER alter the existing formatting of multi-level headings, checkboxes, and bold text.
2. **Reject Vague Descriptions**: "Refactor code" or "Prepare data" are unacceptable acceptance criteria. Criteria must be detailed, e.g., "Delete 3 lines of protection checks in file X" or "Extract a 100% pure benign dataset into data/baseline/".
3. **Closed-Loop Thinking**: Ensure the generated subtasks collectively cover ALL phase milestones mentioned in `proposal.md` perfectly without any omissions.
