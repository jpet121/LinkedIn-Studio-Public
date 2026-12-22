# LinkedIn Studio

Compare your LinkedIn profile with public GitHub projects and draft updates to About, Projects, Featured and Skills.

**Who it helps**

Developers who want their LinkedIn projects to reflect their public work.

## Why it matters

Links and descriptions can go stale as projects change.

Review suggested wording alongside the GitHub sources and choose what to copy.

## Quick start

Python 3.10 or later, internet access and a desktop browser. On Windows, use `python` instead of `python3`.

1. Run `python3 studio.py --open` from this folder.
2. Enter your GitHub username and select **Scan GitHub**.
3. Paste your four profile sections and select the opening lines you want to keep.
4. Compare, review and verify the drafts.

**Expected result**

You get a set of approved edits to copy to LinkedIn yourself.

## Limits

There is no automatic publication. Keep passwords and sensitive information out of the form.

## Local session

No extra packages, token or profile README are required. Keep the terminal open. Use `python3 studio.py` without `--open` to open the printed address in a private window.

## Review

1. Check all your public repositories. Follow the current pins and README groups. If there are no placed projects, Studio considers unplaced repositories in alphabetical order.
2. Open your signed-in LinkedIn profile. Expand About, Projects, Featured and Skills.
3. Paste all four sections with repository links. Separate projects with a blank line. Enter `-` only for confirmed empty lists. Stop if you cannot read a complete section.
4. Highlight your professional opening in About. Select **Use selected About text**. Confirm completeness and select **Compare with GitHub**.
5. Check up to three About examples against their sources. Keep your opening words. Adjust spaces and paragraph breaks freely. Check claims, terms, renamed projects and possible duplicates. Include only skills you can demonstrate.
6. Edit, approve or skip each draft. Approve edited drafts again.
7. Select **Verify selection**. Check the approved text while the app checks GitHub. Confirm that LinkedIn has not changed. If needed, use **Back to review** and **Edit inputs** to update changed sections.
8. Review approved text together. Keep employment, dates, associations, education, credentials and contact details unchanged. Never infer deletion from missing projects.
9. Select **End session**. If you closed the tab first, press Ctrl+C in the terminal.

## Privacy and recovery

Check LinkedIn sign-in and completeness yourself. Use this tool only for local review. Expect no automatic publication.
Keep passwords and private records out. Check your clipboard, screenshots and browser history separately.
Expect no saved profile or approval history. Reload to discard drafts. Retry failed checks without losing decisions. Expect a reset after 30 minutes of inactivity.
Check public access with `python3 -B studio.py --check`. Retry later after request limits. Check GitHub layout if scans keep failing.

## Tests

Run `python3 -B -m unittest discover -v` for synthetic tests on a local server without external connections.

## Link skills to projects

Enter one existing skill per line in Skills. Include each existing project link as a separate `Skill: Python` line under its project.
Check suggested links from public topics, language and descriptions. Approve new skills first. Select them in the project picker. Add and verify each skill on LinkedIn before linking it.
If you skip or edit a new skill, review any affected project again.
For a matched project, select **Link skills only** to preserve its text. Approve the card after changes.
Check the project on LinkedIn before adding links. Keep existing links and all profile skills.

Check the main language against the implementation. Skip test and helper scripts. Choose other verified languages from the skill picker.
