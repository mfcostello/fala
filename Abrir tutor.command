#!/bin/zsh
# Double-click to open the tutor in your browser. Playbook rules: UI-01
cd "$(dirname "$0")"
source ~/.zshrc 2>/dev/null   # picks up ELEVENLABS_API_KEY
exec .venv/bin/python main.py web
