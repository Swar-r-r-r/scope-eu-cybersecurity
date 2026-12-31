#!/bin/bash
# Choose the search setup, rebuild the vector store and measure everything again, in English and German.
# Run from anywhere:  bash scripts/rebuild_and_eval.sh   (about 288 small model calls; safe to stop and restart)
cd "$(dirname "$0")/.." || exit 1
source .venv314/bin/activate 2>/dev/null || source .venv/bin/activate || exit 1
stop() { echo "Stopped at: $1. Send the lines above."; exit 1; }
version=5  # raise this when laws, chunks or prompts change; 3, 4 and 5 are rounds 1, 2 and 3 in EVALUATION.md
if [ "$(cat results/version.txt 2>/dev/null)" != "$version" ]; then
  echo "Step 1 of 3: search setup."
  [ -f rag/search_settings.json ] && echo "Already chosen." || python -m scripts.compare_search 2> results/compare_search.log || { tail -5 results/compare_search.log; stop "search setups"; }
  export HF_HUB_OFFLINE=1
  echo "Step 2 of 3: storing the laws in both languages."
  mkdir -p results/previous && mv results/answer_cache*.json results/previous/ 2>/dev/null
  rm -rf chroma_db
  python -m rag.ingest 2> results/ingest.log || { tail -5 results/ingest.log; stop "storing the laws"; }
  python -m scripts.check_chunking > results/chunking_table.txt || stop "chunk check"
  echo "$version" > results/version.txt
fi
export HF_HUB_OFFLINE=1
echo "Step 3 of 3: asking all questions in English, then in German."
for lang in en de; do
  for _ in 1 2 3; do
    python -m scripts.run_eval --lang $lang --repeats 2 --max-calls 160 2>/dev/null > "results/table_$lang.txt"
    grep -q "New model calls this run: 0" "results/table_$lang.txt" && break
  done
  cat "results/table_$lang.txt"
  grep -q "New model calls this run: 0" "results/table_$lang.txt" || stop "questions ($lang). Run the same command again to continue"
done
echo "Done. Everything is measured."
