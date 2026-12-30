#!/bin/bash
# Rebuild the vector store after a change to the documents or prompts, then measure everything again.
# Run from anywhere:  bash scripts/rebuild_and_eval.sh   (about 470 small model calls; safe to stop and restart)
cd "$(dirname "$0")/.." || exit 1
source .venv314/bin/activate
export HF_HUB_OFFLINE=1
version=2  # raise this when documents or prompts change, so old answers are set aside once
if [ "$(cat results/version.txt 2>/dev/null)" != "$version" ]; then
  mkdir -p results/earlier
  mv results/answer_cache*.json results/earlier/ 2>/dev/null
  python -m rag.ingest || exit 1
  python -m scripts.check_chunking > results/chunking_table.txt || exit 1
  echo "$version" > results/version.txt
fi
python -m scripts.check_search | tee results/retrieval_table.txt
for _ in 1 2 3 4 5 6; do
  python -m scripts.run_eval --prompts zero_shot_basic zero_shot few_shot cot tot --repeats 3 --base --max-calls 100 | tee results/final_table.txt
  grep -q "New model calls this run: 0" results/final_table.txt && echo "Done. Everything is measured." && exit 0
done
echo "Not finished yet. Run the same command again to continue."
