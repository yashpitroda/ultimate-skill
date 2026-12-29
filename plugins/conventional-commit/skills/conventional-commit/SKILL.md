---
name: conventional-commit
description: Writes a Conventional Commits message from staged or described changes. Use when the user asks for a commit message or asks to commit. Not for changelogs or pull request descriptions.
license: MIT
---

# Conventional commit

## Steps

1. Read the change: `git diff --cached`. If nothing is staged, read `git diff` and say that nothing is staged. If the user described the change, use the description.
2. Check `git log --oneline -15`. If the repo follows a different convention, follow the repo.
3. If the diff holds unrelated changes, propose one commit per change.
4. Write the message. Commit only if the user asked you to.

## Format

```
<type>(<optional scope>): <summary>

<optional body>

<optional footer>
```

- **Types:** `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`, `revert`.
- **Summary:** imperative, lower case, no final period, whole first line at most 72 characters.
- **Body:** why the change was made. Leave it out when the summary says enough.
- **Breaking change:** add `!` before the colon and a `BREAKING CHANGE: <what breaks>` footer.

## Example

```
fix(auth): reject expired refresh tokens

The expiry check compared seconds with milliseconds, so tokens never expired.
```
