#!/usr/bin/env bash
# Reproduce every offline result of the thesis from the versioned data and compare it with the
# versioned files (docs/how-to/reproduce-the-results.md). No API key, no .env; network only for
# `uv sync` and tiktoken's one-time download of the cl100k_base encoding (keep it with
# TIKTOKEN_CACHE_DIR). Exit code 0: output/, data/evaluation/ and data/explore/ are unchanged and
# the two run logs only gained appended lines. Figures (PDF) and the `notes` line in analysis.json /
# explore.json are byte-identical only with the Arial file config.FIGURE_FONT_FILE under
# PAPERLAB_FONTS; without it they are left out of the comparison and the script says so.
set -euo pipefail
cd "$(dirname "$0")/.."

# paths from src/config.py (the only home of paths, AGENTS.md): EMBEDDING_RUNS_FILE, GENERATION_RUNS_FILE,
# RETRIEVED_RESULTS_FILE, CONTROL_RETRIEVED_FILE, OUTPUT_DIR, ANALYSIS_FILE, EXPLORE_FILE
paths=$(uv run --frozen python scripts/config_paths.py)
eval "$paths"
RUN_LOGS=("$EMBEDDING_RUNS_FILE" "$GENERATION_RUNS_FILE")
ARIAL_NOTE="Arial nicht gefunden (PAPERLAB_FONTS)"

if [ -n "$(git status --porcelain --untracked-files=all)" ]; then
  echo "the working tree is not clean; commit or stash first, the comparison needs a clean tree" >&2
  exit 1
fi

py() { echo "+ python $*"; uv run --frozen python "$@"; }

uv sync --frozen
py src/ingest.py
py src/preprocess.py
py src/chunking.py
py src/embed.py
retrieve_log=$EMBEDDING_RUNS_FILE
log_lines=$(wc -l < "$retrieve_log")
py src/retrieve.py
py src/retrieve.py --control
retrieval=("$RETRIEVED_RESULTS_FILE" "$CONTROL_RETRIEVED_FILE")
if ! git diff --quiet -- "${retrieval[@]}"; then
  # The vector search can round the 6th decimal of a score differently on another CPU. Accept that
  # only if every rank, chunk and relevance flag is identical, then continue from the versioned
  # files: every later step checks its inputs against the run logs by hash.
  for f in "${retrieval[@]}"; do
    git show "HEAD:$f" | uv run --frozen python -c '
import csv, io, sys
old = list(csv.reader(io.StringIO(sys.stdin.read())))
new = list(csv.reader(open(sys.argv[1], newline="")))
same = len(old) == len(new) and all(
    o[:4] + o[5:] == n[:4] + n[5:] and (o == n or abs(float(o[4]) - float(n[4])) <= 1.5e-6)
    for o, n in zip(old, new)
)
diffs = sum(o != n for o, n in zip(old, new))
print(f"{sys.argv[1]}: {diffs} score(s) differ by at most 1e-6, ranks and relevance identical"
      if same else f"{sys.argv[1]}: retrieval differs beyond score rounding", file=sys.stderr)
sys.exit(0 if same else 1)
' "$f" || { git diff -U0 -- "$f" | head -40 >&2; exit 1; }
  done
  git checkout -- "${retrieval[@]}"
  # Drop the two retrieve records written above: they hash the re-rounded files, so the latest
  # retrieve run would no longer match the restored ones and explore.py would stop.
  head -n "$log_lines" "$retrieve_log" > "$retrieve_log.tmp" && mv "$retrieve_log.tmp" "$retrieve_log"
fi
py src/evaluate_retrieval.py
py src/evaluate_retrieval.py --control
py src/evaluate_answers.py --mode scaffold # rebuilds the ignored scoring_items.jsonl, no API
py src/hybrid.py --mode summarise
py src/hybrid.py --mode summarise-control
py src/analyse.py
for mode in reanalyse analyse classes robustness runs-analyse; do
  py src/explore.py --mode "$mode"
done

exclude=(":!${RUN_LOGS[0]}" ":!${RUN_LOGS[1]}")
reset=("${RUN_LOGS[@]}")
if grep -q "$ARIAL_NOTE" "$ANALYSIS_FILE"; then
  echo "note: Arial not found (PAPERLAB_FONTS); figures and the notes line in analysis.json and" \
    "explore.json are not compared (tests/test_reproduce_output.py compares the JSON without" \
    "the note)" >&2
  exclude+=(":!$OUTPUT_DIR/*.pdf" ":!$ANALYSIS_FILE" ":!$EXPLORE_FILE")
  reset=("$OUTPUT_DIR/" "${RUN_LOGS[@]}")
fi

status=0
if ! git diff --exit-code --stat -- . "${exclude[@]}"; then
  echo "differs from the versioned files (see the list above)" >&2
  status=1
fi
if git diff -- "${RUN_LOGS[@]}" | grep -q '^-[^-]'; then
  echo "run log lines changed, not only appended" >&2
  status=1
fi
untracked=$(git status --porcelain --untracked-files=all | grep '^??' || true)
if [ -n "$untracked" ]; then
  echo "new files that are not ignored:" >&2
  echo "$untracked" >&2
  status=1
fi
if [ "$status" -eq 0 ]; then
  echo "reproduced: output/, data/evaluation/ and data/explore/ unchanged;" \
    "only appended lines in ${RUN_LOGS[*]}"
  echo "restore the versioned files with: git checkout -- ${reset[*]}"
fi
exit "$status"
