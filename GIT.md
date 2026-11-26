# Git and GitHub rules

Read this before any git or gh operation.

## Working tree

- Run git from the repository root with `git -C <dir>` when you need
  another directory.  Never `cd` into another worktree or clone to run
  git, and never chain `cd <dir> && git ...`: it can silently act on the
  wrong branch.
- `git add --intent-to-add` new files as soon as you create them, so
  `git status` and `git diff` show them to you and to reviewers.

## Committing

- Commit autonomously only when the prompt asks for a sequence of work
  that includes committing; otherwise ask first.  Agent commits go
  through the same review as anyone else's (see "Code review" in
  `CLAUDE.md`), and `tools/check.sh` must pass first.
- One logical change per commit; do not bundle unrelated refactors,
  formatting and behaviour changes.

## Commit messages

- British English (en_GB), even though the site content is French.
- Subject: imperative present tense, about 50 characters, no trailing
  period.  Blank line, then a body wrapped at 72 columns (except tables,
  code, URLs and stack traces).
- The body explains why: motivation, approach, alternatives, tradeoffs,
  operational impact.  Not a restatement of the diff.
- Bullets use `*`, indented two spaces, with a hanging indent.  No blank
  lines between single-line bullets; if any bullet wraps, put a blank
  line between every bullet of that list.
- If the branch name contains a number, it may be an issue number:
  reference it at the end (`Part of #123`) when plausible for this young
  repository; ask if unsure.  Issue references go at the end.
- No emojis.  AI co-authorship is one plain `Co-Authored-By:` line.
- Write multi-line messages with a heredoc or `git commit -F <file>`,
  never literal `\n` in `-m`.
- Check the subject length and body wrap on the draft before
  committing, not afterwards with `--amend`.

## Dangerous operations

- Never run `git push` in any form unless the prompt explicitly asks for
  it.
- Force-push, `reset --hard`, rebases and other history rewrites, and
  amending commits that may be shared all need Jeff's explicit approval
  each time; approval does not carry over.  An approved force-push is
  always `git push --force-with-lease`, never `--force` or `-f`.

## GitHub

git and GitHub are different tools.  Work locally; anything that talks
to GitHub (`gh`, opening or merging PRs, issues, comments) needs
explicit authorisation from Jeff, in the prompt or in answer to a
question you ask.  Prefer local operations: a requested merge means
`git merge --ff-only`, not `gh pr merge`.

When you have read this file, say so aloud: "I have read GIT.md."
