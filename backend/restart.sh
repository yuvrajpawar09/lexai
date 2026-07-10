#!/bin/bash
# LexAI Backend Starter
# Usage: ./restart.sh YOUR_API_KEY

cd "$(dirname "$0")"

if [ -n "$1" ]; then
  export ANTHROPIC_API_KEY="$1"
fi

if [ -z "$ANTHROPIC_API_KEY" ]; then
  echo ""
  echo "⚠  ANTHROPIC_API_KEY not set!"
  echo "   Run:  ./restart.sh sk-ant-your-key-here"
  echo "   Or:   export ANTHROPIC_API_KEY=sk-ant-... && ./restart.sh"
  echo ""
fi

# Kill existing server
pkill -f "python3 main.py" 2>/dev/null
sleep 1

echo "Starting LexAI server..."
nohup python3 main.py > server.log 2>&1 &
echo "Server PID: $!"
sleep 2
echo "Running at: http://localhost:8000"
