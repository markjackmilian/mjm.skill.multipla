---
type: regex
pattern: '"name":"(?:Edit|Write)","input":\{[^\n]*"file_path":"[^"]*/spec/[^\n]*(?:P-001|old app|port/)'
match: not_contains
target: trace
---
