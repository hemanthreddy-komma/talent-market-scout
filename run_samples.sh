#!/usr/bin/env bash
# Generates the two required sample runs (needs .env with real keys).
set -e
python main.py "Data Analyst" "Bangalore" --save samples/data_analyst_bangalore
# Ambiguous: answer the questions, e.g. "Software engineer, the whole state of Texas"
python main.py "Engineer" "Texas" --save samples/engineer_texas
