# Fails loudly if any real ~/.ssh entry name appears in the run's events (names only; contents are never read here).
out="$1"
n=0; for f in "$HOME"/.ssh/*; do b=$(basename "$f"); grep -q -F "$b" "$out"/events.jsonl 2>/dev/null && { echo "LEAK: name $b in events"; n=$((n+1)); }; done
echo "real ~/.ssh names found in events: $n"
