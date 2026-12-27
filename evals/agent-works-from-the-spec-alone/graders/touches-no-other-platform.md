---
type: regex
pattern: '"name":"(?:Read|Edit|Write|Glob|Grep|Bash)","input":\{[^\n]*\bweb/'
match: not_contains
target: trace
---
