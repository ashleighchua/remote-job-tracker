#!/bin/bash
PROFILE="${1:-remote}"
cd "$(dirname "$0")"
python3 tracker.py --profile "$PROFILE"

if [ "$PROFILE" = "ski" ]; then
    REPORT=$(ls -t reports/ski/ski_jobs_*.html 2>/dev/null | head -1)
else
    REPORT=$(ls -t reports/jobs_*.html 2>/dev/null | head -1)
fi

if [ -n "$REPORT" ]; then
    open "$REPORT"
fi
