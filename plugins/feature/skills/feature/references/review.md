# Review

- **Inputs:** `page.md` and the diff (the commit range).
- **Do:** judge the diff against the criteria and the project's rules. Check correctness, security (input, permissions, secrets, injection, personal data), missing tests, weakened tests and needless new code.
- **Do not:** edit anything, or ask the builder why.
- **Output:** findings, each with file and line, what breaks, and `blocking` or `minor`. Or "no blocking findings".
- **Stop when:** the whole diff is read.
- **Blocked:** if the diff is empty or unreadable, say so.
