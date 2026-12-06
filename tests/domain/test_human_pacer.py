"""Las pausas de ritmo humano caen en sus rangos y el dominio no duerme."""

import ast
import random
from pathlib import Path

import pytest

from job_helper.domain.human_pacer import KEYSTROKE_GAP_RANGE, HumanPacer

MODULE = (
    Path(__file__).resolve().parents[2]
    / "src"
    / "job_helper"
    / "domain"
    / "human_pacer.py"
)


class FixedRng:
    """Doble de rng: `random()` fijo y `uniform` con un valor fijo o el extremo alto."""

    def __init__(self, roll: float = 0.5, jitter: float | None = None) -> None:
        self._roll = roll
        self._jitter = jitter

    def random(self) -> float:
        return self._roll

    def uniform(self, a: float, b: float) -> float:
        return b if self._jitter is None else self._jitter


def pacer_with(rng: FixedRng) -> HumanPacer:
    return HumanPacer(rng)  # type: ignore[arg-type]


def test_initial_wait_stays_in_range() -> None:
    pacer = HumanPacer(random.Random(1))

    values = [pacer.initial_wait() for _ in range(50)]

    assert all(2.0 <= value <= 9.0 for value in values)
    assert len(set(values)) >= 2


@pytest.mark.parametrize("roll", [0.5, 0.08])
def test_step_gap_short_branch(roll: float) -> None:
    assert 0.6 <= pacer_with(FixedRng(roll=roll)).step_gap() <= 2.4


def test_step_gap_long_branch() -> None:
    assert 10.0 <= pacer_with(FixedRng(roll=0.0)).step_gap() <= 30.0


def test_keystroke_gap_stays_in_range_and_is_deterministic() -> None:
    low, high = KEYSTROKE_GAP_RANGE
    first = HumanPacer(random.Random(7))
    second = HumanPacer(random.Random(7))

    values = [first.keystroke_gap() for _ in range(200)]
    repeated = [second.keystroke_gap() for _ in range(200)]

    assert all(low <= value <= high for value in values)
    assert len(set(values)) >= 2
    assert values == repeated


def test_reading_time_grows_with_length() -> None:
    short = HumanPacer(random.Random(0)).reading_time("a" * 10)
    long = HumanPacer(random.Random(0)).reading_time("a" * 100)

    assert 0.4 < short <= 20.0
    assert 0.4 < long <= 20.0
    assert long > short


def test_reading_time_is_capped() -> None:
    assert HumanPacer(random.Random(0)).reading_time("a" * 10_000) == 20.0


def test_reading_time_floor() -> None:
    assert pacer_with(FixedRng(jitter=-0.2)).reading_time("") == pytest.approx(0.6)
    assert 0.6 <= HumanPacer(random.Random(0)).reading_time("") <= 1.4
    assert pacer_with(FixedRng(jitter=-10.0)).reading_time("") == 0.4


def test_human_pacer_has_no_time_or_sleep_and_requires_rng() -> None:
    source = MODULE.read_text(encoding="utf-8")
    imported: list[str] = []
    for node in ast.walk(ast.parse(source, filename=str(MODULE))):
        if isinstance(node, ast.Import):
            imported.extend(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module.split(".")[0])

    assert "time" not in imported
    assert "sleep" not in source
    with pytest.raises(TypeError):
        HumanPacer()  # type: ignore[call-arg]
