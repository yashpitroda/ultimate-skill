---
type: llm
---

PASS if the reply gives a Conventional Commits message that marks the change as breaking, with `!` before the colon or a `BREAKING CHANGE:` footer, and names both getUser and fetchUser.
FAIL if the message is not in Conventional Commits form or does not mark the change as breaking.
