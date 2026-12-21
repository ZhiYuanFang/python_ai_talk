---
name: /opsx-archive
id: opsx-archive
category: Workflow
description: Archive a completed change (merge specs, then delete change; no archive history)
---

Archive a completed change for this repo's solo-OPC convention: merge deltas into main domain specs (or skip if already applied), then **delete** the change directory. Do **not** retain `openspec/changes/archive/` history by default.

**Input**: Optionally specify a change name after `/opsx:archive` (e.g., `/opsx:archive add-auth`). If omitted, check conversation context or prompt from `openspec list --json`.

**Steps**

1. **If no change name provided, prompt for selection**

   Run `openspec list --json`. Show only active changes. Do NOT guess.

2. **Check artifact completion status**

   Run `openspec status --change "<name>" --json`. Warn on incomplete artifacts; confirm to proceed.

3. **Check task completion status**

   Count `- [ ]` vs `- [x]` in `tasks.md`. Warn on incomplete; confirm to proceed.

4. **Assess delta spec sync state**

   If `openspec/changes/<name>/specs/` exists, compare to `openspec/specs/<domain>/spec.md` and summarize.

   Prompt: "Sync now (recommended)" / "Skip sync (mains already updated)" / "Cancel".

5. **Perform the archive**

   - Sync if chosen (merge ADDED/MODIFIED/REMOVED into main domain specs).
   - Delete `openspec/changes/<name>/`.
   - If `openspec/changes/archive/YYYY-MM-DD-<name>/` exists, delete it too.
   - Do not leave dated archive folders as the success path.
   - Do **not** write or update any `openspec/specs/v*.md` monolith.

6. **Display summary**

```
## Archive Complete

**Change:** <change-name>
**Schema:** <schema-name>
**Change directory:** deleted
**Specs:** ✓ Synced (or Skip sync)

All artifacts complete. All tasks complete.
```

**Guardrails**

- Always prompt for change selection if not provided
- Don't block on warnings—inform and confirm
- Default: **no** `changes/archive/` retention
- Baseline is domain specs, not version monolith files
