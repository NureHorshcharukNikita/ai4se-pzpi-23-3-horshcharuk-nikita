"""Підготовка сліпої оцінки: перемішує звіти обох систем і прибирає розділ «Рішення».

uv run python -m eval.blind -> eval/blind/01.md ... 10.md, ключ у eval/blind_key.json
"""

import json
import random
from pathlib import Path

HERE = Path(__file__).parent


def strip_decision(report: str) -> str:
    """Прибирає все, що видає систему: розділ «Рішення» і далі."""
    return report.split("\n## Рішення")[0].rstrip() + "\n"


def main(seed: int = 7) -> None:
    reports = sorted((HERE / "reports").glob("*.md"))
    random.Random(seed).shuffle(reports)
    out = HERE / "blind"
    out.mkdir(exist_ok=True)
    key = {}
    for i, path in enumerate(reports, 1):
        name = f"{i:02d}.md"
        (out / name).write_text(
            strip_decision(path.read_text(encoding="utf-8")), encoding="utf-8"
        )
        key[name] = path.stem
    (HERE / "blind_key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    print(
        f"{len(reports)} reports -> {out}; key -> blind_key.json (не відкривати до оцінки)"
    )


if __name__ == "__main__":
    main()
