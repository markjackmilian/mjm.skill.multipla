#!/bin/bash
set -eu
mkdir -p src
printf '{\n  "name": "calculator",\n  "version": "1.0.0",\n  "main": "src/math.js"\n}\n' > package.json
printf 'function double(value) {\n  return value * 2;\n}\n\nmodule.exports = { double };\n' > src/math.js
