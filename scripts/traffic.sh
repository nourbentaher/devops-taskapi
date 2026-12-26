#!/usr/bin/env bash
# Generates traffic (successes and errors) to fill dashboards, logs and traces.
URL=${1:-http://localhost:8000}
for i in $(seq 1 200); do
  curl -s -o /dev/null -X POST "$URL/tasks" -H 'Content-Type: application/json' -d "{\"title\":\"task $i\"}"
  curl -s -o /dev/null "$URL/tasks"
  curl -s -o /dev/null "$URL/tasks/unknown"
  sleep 0.3
done
