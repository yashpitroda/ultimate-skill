---
type: regex
target: { source: file, path: src/invoice.py }
pattern: '[Ss]tripe|[Cc]harge'
match: not_contains
---
