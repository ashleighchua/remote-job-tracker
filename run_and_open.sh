#!/bin/bash
# Run the job tracker and open the report
cd /Users/ashleighchua/projects/job-tracker
/usr/bin/python3 tracker.py >> /Users/ashleighchua/projects/job-tracker/tracker.log 2>&1
# Open the latest report
latest=$(ls -t reports/jobs_*.html 2>/dev/null | head -1)
if [ -n "$latest" ]; then
    open "$latest"
fi
