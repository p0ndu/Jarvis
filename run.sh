#!/bin/bash
source venv/bin/activate

# start SearXNG docker container if not running
if [ "$(docker inspect -f '{{.State.Running}}' searxng 2>/dev/null)" != "true" ]; then
  if docker inspect searxng &>/dev/null; then
    echo "Starting existing SearXNG container..."
    docker start searxng
  else
    echo "Creating SearXNG container..."
    docker run -d --name searxng \
      -p 8080:8080 \
      -v /home/alex/hobby_coding/jarvis/searxng:/etc/searxng \
      searxng/searxng
  fi
else
  echo "SearXNG already running."
fi

# Wait until it's actually answering, not just "started"
echo "Waiting for SearXNG..."
until curl -sf "http://localhost:8080/search?q=ping&format=json" >/dev/null; do
  sleep 1
done
echo "SearXNG ready."
clear

time python main.py
