---
name: bug-tracker
description: Records bugs and generates structured execution plans. Use when asked to record a bug, track a defect, or create a bug fixing plan, proposal, and tasks list.
---

# Bug Tracker

## Overview

This skill standardizes the process of tracking bugs, creating design proposals, and generating actionable, step-by-step execution plans with integrated Git operations.

## Workflow

When asked to record a bug and generate a plan, follow these exact steps:

### 1. Determine the Bug UID
- Read `TASKS.md` in the project root.
- Find the specific table under the `# 缺陷追踪任务记录` (Defect Tracking Task Record) section.
- The new bug's UID will be the next sequential integer in this specific table ONLY. Do not count UIDs from other tables or sections.
- If the file `TASKS.md` or the `# 缺陷追踪任务记录` section does not exist, the UID is `1`.

### 2. Update or Create `TASKS.md`
- Append a new row to the `# 缺陷追踪任务记录` table in `TASKS.md`. If the section doesn't exist, create it first.
- The table must have the following columns: `| UID | 简述 | 发现时间 | 分支名 | 修复状态 | 设计方案 | 计划 |`
- `分支名` MUST follow the format `fix/bug-{uid}-{short-description}`. It represents the branch that will be created to isolate the bug fix.
- `修复状态` should be `待修复` (Pending).
- `设计方案` links to `./TASKS/缺陷修复-(UID: {uid})/proposal.md`.
- `计划` links to `./TASKS/缺陷修复-(UID: {uid})/plan.md`.

### 3. Create the Design Proposal
Create `TASKS/缺陷修复-(UID: {uid})/proposal.md`.
Populate the template with your analysis of the bug:
- **Root Cause Analysis**: Detailed explanation of the bug's origin.
- **Existing Tests Analysis**: Check if there are existing unit tests for the affected code. Explain why they failed to catch the bug (e.g., test case too simple, missing edge cases).
- **Proposed Changes**: Detail the code modifications.
- **Regression Test Design**: Describe a specific regression test (or enhancement to an existing one) that reliably reproduces the bug.

### 4. Create the Execution Plan
Create `TASKS/缺陷修复-(UID: {uid})/plan.md`.
The execution plan must be divided into meaningful phases (e.g., branch preparation, core code fix, verification, merge/cleanup).

**Crucial Testing & Verification Requirements**:
- **Test-First Phase**: The "Core Code Fix" phase must start with a step to implement or enhance the unit test and **verify its failure** (e.g., observe a panic or assertion failure) before applying any code fixes.
- **Full Suite Verification**: Every code fix step's acceptance criteria MUST include running the full test suite for the affected module (e.g., `go test ./internal/module/...`) to ensure no regressions.

Each actionable step MUST include:
- `[ ]` checkbox
- **描述** (Description): Clear explanation of what this step achieves.
- **文件** (File): Affected files.
- **预计耗时** (Estimated Time): Estimated time to complete.
- **依赖** (Dependencies): ID of prerequisite tasks.
- **验收标准** (Acceptance Criteria): Sub-checklist `[ ]` of how to verify the step is successful (including test-first verification and full suite checks).
- **完成时间** (Completion Time): Left blank.
- **备注** (Notes): Left blank initially.

## Execution

After generating the required files, present a summary to the user. Inform them that the bug tracking documents are ready, and they can execute the plan step by step, changing `[ ]` to `[x]` as they complete each phase, updating completion times and notes.
