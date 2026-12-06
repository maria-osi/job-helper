"""Duraciones de las pausas de ritmo humano, en segundos. Solo las calcula."""

import random

INITIAL_WAIT_RANGE = (2.0, 9.0)
LONG_GAP_PROBABILITY = 0.08
LONG_GAP_RANGE = (10.0, 30.0)
SHORT_GAP_RANGE = (0.6, 2.4)
KEYSTROKE_GAP_RANGE = (0.05, 0.25)
READING_BASE = 0.8
READING_PER_CHARACTER = 0.03
READING_JITTER_RANGE = (-0.2, 0.6)
READING_FLOOR = 0.4
READING_CAP = 20.0


class HumanPacer:
    """Calcula las esperas de una sesión con el azar que recibe."""

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng

    def initial_wait(self) -> float:
        return self._rng.uniform(*INITIAL_WAIT_RANGE)

    def step_gap(self) -> float:
        if self._rng.random() < LONG_GAP_PROBABILITY:
            return self._rng.uniform(*LONG_GAP_RANGE)
        return self._rng.uniform(*SHORT_GAP_RANGE)

    def keystroke_gap(self) -> float:
        return self._rng.uniform(*KEYSTROKE_GAP_RANGE)

    def reading_time(self, text: str) -> float:
        jitter = self._rng.uniform(*READING_JITTER_RANGE)
        seconds = READING_BASE + READING_PER_CHARACTER * len(text) + jitter
        return min(READING_CAP, max(READING_FLOOR, seconds))
