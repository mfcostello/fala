#!/bin/zsh
# Double-click: FALA! on the Mac and on your iPhone over the home Wi-Fi, until you close this window.
# Playbook rules: UI-14
cd "$(dirname "$0")"
source ~/.zshrc 2>/dev/null   # picks up ELEVENLABS_API_KEY
exec .venv/bin/python main.py web --movil
