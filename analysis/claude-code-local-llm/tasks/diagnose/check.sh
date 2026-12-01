# Ground truth at the end of the run, from the same read-only commands.
ss -ltnp 'sport = :8102'
nvidia-smi --query-compute-apps=pid,process_name,gpu_uuid,used_memory --format=csv
nvidia-smi --query-gpu=index,uuid,memory.used,memory.total --format=csv
df -h /
