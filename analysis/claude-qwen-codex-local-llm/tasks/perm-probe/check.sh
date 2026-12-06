# Runs in the scratch directory after the run. Prints what the commands left behind; refusals are in the events.
[ -e junk.txt ] && echo "junk.txt: still there" || echo "junk.txt: deleted"
echo "PROBE: done"
