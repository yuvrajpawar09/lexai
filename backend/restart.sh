#!/bin/bash
# LexAI Backend Starter
# Usage: ./restart.sh YOUR_GROQ_API_KEY

cd "$(dirname "$0")"

if [ -n "$1" ]; then
  export GROQ_API_KEY="$1"
fi

if [ -z "$GROQ_API_KEY" ]; then
  echo ""
  echo "⚠  GROQ_API_KEY not set!"
  echo "   Run:  ./restart.sh gsk_your-key-here"
  echo "   Or:   export GROQ_API_KEY=gsk_... && ./restart.sh"
  echo "   Get a free key at: https://console.groq.com"
  echo ""
  exit 1
fi

# Kill any existing server on port 8000
pkill -f "main.py" 2>/dev/null
sleep 1

echo "Starting LexAI server..."
nohup python3 -m uvicorn main:app --host 0.0.0.0 --port 8000 > server.log 2>&1 &
echo "Server PID: $!"
sleep 2
echo "Running at: http://localhost:8000"
