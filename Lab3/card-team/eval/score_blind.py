"""Сліпа оцінка в терміналі: показує звіти eval/blind/*.md по одному і записує оцінки 0-2.

uv run python -m eval.score_blind -> eval/blind_scores.json
"""

import json
from pathlib import Path

HERE = Path(__file__).parent


def main() -> None:
    scores_path = HERE / "blind_scores.json"
    scores = json.loads(scores_path.read_text()) if scores_path.exists() else {}
    for path in sorted((HERE / "blind").glob("*.md")):
        print("\n" + "=" * 70 + f"\n{path.name}\n" + "=" * 70)
        print(path.read_text(encoding="utf-8"))
        answer = ""
        while answer not in {"0", "1", "2"}:
            answer = input(f"Оцінка для {path.name} (0/1/2): ").strip()
        scores[path.name] = int(answer)
        scores_path.write_text(json.dumps(scores, indent=1), encoding="utf-8")
    print("\nЗбережено в eval/blind_scores.json:", scores)


if __name__ == "__main__":
    main()
