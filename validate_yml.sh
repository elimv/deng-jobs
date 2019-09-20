#!/bin/bash
for filename in jobs/*.yml; do
    echo "Working on file: $filename"
    python -c 'import yaml, sys; yaml.safe_load(sys.stdin)' < $filename
    echo "Validated file: $filename"
done
