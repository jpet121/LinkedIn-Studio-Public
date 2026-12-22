# LinkedIn Studio

Enter your public GitHub username when prompted, or run `python3 studio.py octocat --open` with your own username. No token or profile README is required.

Review public GitHub projects for About, Projects, Featured and Skills. Keep LinkedIn unchanged during review.

## Start

1. Use Python 3.10 or later and a current desktop browser. Skip package installation.
2. Run `python3 -B studio.py` from this folder. On Windows, replace `python3` with `python`.
3. Open the printed address in a private window. Alternatively, use `--open` to launch your default browser.
4. Keep the terminal open. Select **Scan GitHub**.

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
Keep passwords and private records out. Check browser, clipboard, screenshot and assistant history separately.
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
