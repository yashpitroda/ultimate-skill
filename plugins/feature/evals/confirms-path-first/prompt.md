---
max_turns: 25
timeout_seconds: 600
allowed_tools: [Skill, Read, Glob, Grep, Write, Edit, Bash]
---

Run the /feature workflow for this request: add an optional percentage discount to the invoice total in src/invoice.py. It is a number from 0 to 100, default 0. Anything outside that range raises ValueError. Round the total to 2 decimals. No screens. There is nothing else to decide.
