#!/usr/bin/env bash
# Експеримент ЛР 2 (МВ, крок 13): 5 запитів типів A-E, кожен у трьох режимах:
# oneshot (LLM без бази знань), rag (один пошук + один виклик LLM), agent (цикл з діями).
# Виводи зберігаються в Lab2/experiment/<тип>_<режим>.txt разом з результатом eval.citations.
set -u
cd "$(dirname "$0")/kb-agent"
OUT=../experiment
mkdir -p "$OUT"

declare -A Q
Q[A]="Якою клавішею в Inside the Screen відкривається інвентар?"
Q[B]="Які рішення зі Slay the Spire та Inscryption використано в бойовій системі Inside the Screen?"
Q[C]="Опиши всі етапи переходу від сцени дослідження до бою в Inside the Screen: що зберігається, як передаються дані і чому переможений ворог не запускає бій повторно"
Q[D]="Як у Inside the Screen працює крафт карт?"
Q[E]="За якою формулою ворог в Inside the Screen обирає здібність і що обмежує її повторне використання?"

for t in A B C D E; do
  q="${Q[$t]}"
  echo; echo "########## $t: $q"

  { echo "QUERY ($t, oneshot): $q"; echo; uv run python main.py "$q" --mode oneshot; } 2>&1 | tee "$OUT/${t}_oneshot.txt"

  { echo "QUERY ($t, rag): $q"; echo; uv run python main.py "$q" --mode rag
    echo; echo "CITATIONS:"; uv run python -m eval.citations "$(ls -t traces/rag_*.json | head -1)"; } 2>&1 | tee "$OUT/${t}_rag.txt"

  { echo "QUERY ($t, agent): $q"; echo; uv run python main.py "$q"
    echo; echo "CITATIONS:"; uv run python -m eval.citations "$(ls -t traces/trace_*.json | head -1)"; } 2>&1 | tee "$OUT/${t}_agent.txt"
done

echo; echo "Готово: $(ls "$OUT" | wc -l) файлів у Lab2/experiment"
