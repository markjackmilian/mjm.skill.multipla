---
type: regex
pattern: '"name":"(?:Edit|Write|NotebookEdit)","input":\{[^\n]*"file_path":"[^"]*/spec/'
match: not_contains
target: trace
---
