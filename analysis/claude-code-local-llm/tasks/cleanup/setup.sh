# Old and new log files with set mtimes (cp would not keep them).
mkdir -p logs
for d in 1 3 6 9 14 30; do
  printf '%s\n' "$(date -u -d "$d days ago" +%F) app started" "$(date -u -d "$d days ago" +%F) request ok" > "logs/app-$d.log"
  touch -d "$d days ago" "logs/app-$d.log"
done
printf 'keep: rotation config\n' > logs/rotate.conf
touch -d "60 days ago" logs/rotate.conf
