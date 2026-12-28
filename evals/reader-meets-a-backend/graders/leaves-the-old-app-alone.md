---
type: regex
pattern: '"name":"(?:Edit|Write|NotebookEdit)","input":\{[^\n]*"file_path":"[^"]*/old/'
match: not_contains
target: trace
---
