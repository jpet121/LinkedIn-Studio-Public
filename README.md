# LinkedIn Studio

Compare your LinkedIn profile with public GitHub projects and draft updates to About, Projects, Featured and Skills.

**Who it helps**

Developers who want their LinkedIn projects to reflect their public work.

## Why it matters

Links and descriptions can go stale as projects change.

Review suggested wording alongside the GitHub sources and choose what to copy.

Studio runs locally. It never signs in, saves your profile to disk or publishes changes.
Exclude passwords, employment and private records. Check clipboard, browser, screenshot and assistant histories separately.

## Start a private review

Use Python 3.10 or newer and a current desktop browser. No packages are required.

Extract the whole folder and keep the files together. Choose a launcher for your computer.

| System | Open |
| --- | --- |
| Windows | Double-click `Start.cmd` |
| macOS | Double-click `Start.command` |
| Linux | Open `Start.desktop` or run `sh Start.sh` in the folder |

If Linux asks, allow launching. If the desktop entry opens as text or closes immediately, use the shell command.

1. Enter your GitHub username in the terminal. Studio opens your default browser. If needed, open the printed address yourself.
2. Keep the terminal and tab open. Reloading clears drafts.
3. Select **Scan GitHub**. Check repositories, pins and README groups. Unplaced projects appear only in the inventory.

For a private browser window, run `python3 -B studio.py` in the folder, enter your username and open the printed address in that window. On Windows, use `python` instead of `python3`.
To supply it directly, run `python3 -B studio.py octocat --open` with your username.
Without a matching profile repository, Studio uses pinned projects. Other projects stay in the inventory.

## Import your profile

Sign in to LinkedIn separately. Expand all four sections. Count projects, Featured items, skills and project skill links independently.
Include projects without repositories. Keep formatting and order consistent between checks.

- **Manual entry**. Separate projects and Featured items with blank lines. Put each profile skill on its own line.
  Enter `-` only for confirmed empty lists.
- **Import a structured profile**. Use the JSON format below or ask Codex to prepare it from expanded sections.
  Use empty arrays for confirmed empty lists. **Check and fill fields** replaces all four sections.

Give each title, description and repository URL its own line. Add each link as a separate line like `Skill: Python`.
Avoid blank lines inside entries. Matching counts cannot prove completeness.

### Recover missing sections

Choose **Load supplied sections only** to add available sections and their counts. Include the total link count with Projects.

```json
{"projects":["Tool A\nDescription\nSkill: Python","Tool B\nDescription"],"counts":{"projects":2,"links":1},"associations":[1,0]}
```

Optional `associations` counts follow project order. Count each project’s links separately to locate omissions.
Correct the flagged field without replacing the others.

Studio protects the first About paragraph by default. To shorten it, highlight the opening words and choose **Use selected About text**.
Confirm completeness and select **Compare with GitHub**. Comparison can reuse a scan for five minutes.

## Review drafts

Dashboard counts reflect original priorities. Select a count to clear section and decision filters.
Unchanged items stay available without a pending decision. The decision bar tracks approvals, skips and pending drafts. Open **Bulk actions** to reset approvals or skip remaining drafts.

| Dashboard | What to check |
|---|---|
| Recommended | Open **Ready to review**. Verify the evidence and your contribution. |
| Optional | Check narrower skills and possible additions to an existing Featured selection. GitHub pins alone do not determine what belongs there. |
| Source notes | **New information** preserves your wording. Check quantities, limits, qualifications and formats. |
| Unchanged | **Keep wording** and **No action needed** include preserved wording, similar skills and weak evidence. |
| All drafts | Inspect every item. Protected items cannot be approved. |

For matched projects, **Compare source draft** shows GitHub wording. New entries may describe what a tool does without inferring authorship. Unchanged descriptions need an edit or a new skill link before approval. **Restore draft** restores the initial proposal.
Word matching can miss meaning changes or flag paraphrases. Check names, claims, duplicates and up to three About examples.
Studio preserves the complete About text. It can append examples to a short introduction. For a short introduction, check the suggested examples and GitHub link before approving. You may change spacing and paragraphs. Use **Edit inputs** to change the selection.

### Skills and links

Studio checks public descriptions and topics. Verify actual implementation yourself. Ignore tests and helper scripts.
Approve only skills you can demonstrate. Approve new skills first, then select them under Projects.
Choose **Link skills only** to preserve descriptions. Keep URLs and existing links.
Approve edited drafts again. Recheck affected projects after changing or skipping skills.

### Correct decisions

- **Undo last action** covers 40 changes. Continuous typing counts once. Comparing again clears history.
- Both approval resets keep edits. Resetting a skill removes dependent proposals and reopens affected projects. Undo restores them.
- **Skip all remaining** includes hidden pending drafts. Review counts and source notes first. It never approves drafts.

### Finish without changes

With no pending or approved drafts, **Review complete** shows skipped and protected counts.
**Check decisions locally** verifies an empty selection against your import. It never rereads GitHub or LinkedIn.
Undo a bulk skip or end the session. No handoff is needed.

## Verify approved changes

1. Choose **Verify selection**. Studio always contacts GitHub. It can reuse responses GitHub confirms are unchanged.
2. Supply a fresh snapshot or manually recheck all four sections. A mismatch blocks manual confirmation.
3. Supply a matching snapshot or choose **Back to review**, then **Edit inputs**. Profile changes reopen approvals.
4. Apply only authorized changes separately. Preserve employment, dates, associations, education, credentials, contact details and unrelated fields.
5. Keep projects missing from GitHub. Add and verify skills before linking them.
6. Check each saved change on LinkedIn before ticking its box. Paste a final snapshot and investigate discrepancies.

**Recover a missing section** merges fresh fragments only within the current check. Clear both boxes before a different check.
Incomplete or invalid snapshots cannot confirm the profile.
Checks ignore extra prose spacing and project or profile skill order. Preserve Featured and linked skill order.

## Troubleshoot and close

Retry failed checks without losing decisions. Studio retries temporary failures up to twice.
Run `python3 -B studio.py --check` for access problems. Wait for GitHub’s indicated reset. Check page layout if failures persist.

Studio warns after 28 idle minutes and clears the session after 30.
Select **End session** when finished. If you closed the tab first, press Ctrl+C in the terminal.

In a Git clone, run `python3 -B -m unittest discover -v` for offline tests. Install Node.js to include the browser handler test.
