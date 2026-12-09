import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture
def cmapss_file(tmp_path):
    from prepare_rul import COLUMNS

    def write(lives: dict[int, int]) -> Path:
        lines = []
        for unit, life in lives.items():
            for cycle in range(1, life + 1):
                values = [unit, cycle] + [round(0.1 * cycle + i, 4) for i in range(len(COLUMNS) - 2)]
                lines.append(" ".join(str(value) for value in values) + "  ")
        path = tmp_path / "train.txt"
        path.write_text("\n".join(lines) + "\n")
        return path

    return write
