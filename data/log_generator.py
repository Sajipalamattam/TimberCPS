"""Generator for synthetic timber logs and simulated defect profiles."""

from __future__ import annotations

import random
from typing import List

from models import DefectRegion, ProductDefinition, TimberLog


class LogGenerator:
    """Creates virtual timber inputs for the simulation system."""

    DETECTABLE_WOOD_TYPES = ("Spruce", "Pine", "Oak", "Birch", "Maple", "Ash")
    DEFECT_TYPES = ("knot", "crack", "rotten")

    def __init__(self, seed: int | None = None) -> None:
        """Initialize the generator."""
        self.seed = seed
        self._rng = random.Random(seed)

    def generate_log(self, timber_id: str, product: ProductDefinition | None = None) -> TimberLog:
        """Generate a timber log profile with realistic simulated defects."""
        wood_type = self._rng.choice(self.DETECTABLE_WOOD_TYPES)
        length = self._rng.uniform(4.0, 8.0)
        diameter = self._rng.uniform(0.25, 0.6)
        quality = round(self._rng.uniform(0.5, 0.95), 2)

        log = TimberLog(
            timber_id=timber_id,
            wood_type=wood_type,
            length=length,
            diameter=diameter,
            quality=quality,
            defects=[],
        )

        defect_count = self._rng.randint(0, 3)
        defects: list[DefectRegion] = []
        for index in range(defect_count):
            defect_type = self._rng.choice(self.DEFECT_TYPES)
            position = self._rng.uniform(0.2 * length, 0.8 * length)
            size = self._rng.uniform(0.05, 0.25)
            severity = round(self._rng.uniform(0.2, 1.0), 2)
            defects.append(
                DefectRegion(
                    defect_id=f"{defect_type.upper()}-{timber_id}-{index + 1}",
                    defect_type=defect_type,
                    position=position,
                    size=size,
                    severity=severity,
                )
            )

        self.add_defects(log, defects)
        return log

    def generate_deterministic_logs(self) -> List[TimberLog]:
        """Generate a small set of predefined test logs for deterministic validation."""
        samples = [
            {
                "timber_id": "LOG-DET-001",
                "wood_type": "Spruce",
                "length": 6.0,
                "diameter": 0.42,
                "quality": 0.85,
                "defects": [
                    DefectRegion("KNOT-001", "knot", 1.8, 0.15, 0.8),
                ],
            },
            {
                "timber_id": "LOG-DET-002",
                "wood_type": "Pine",
                "length": 5.5,
                "diameter": 0.38,
                "quality": 0.72,
                "defects": [
                    DefectRegion("CRACK-001", "crack", 2.9, 0.2, 0.6),
                    DefectRegion("ROTTEN-001", "rotten", 4.5, 0.25, 0.9),
                ],
            },
            {
                "timber_id": "LOG-DET-003",
                "wood_type": "Oak",
                "length": 7.0,
                "diameter": 0.5,
                "quality": 0.9,
                "defects": [
                    DefectRegion("KNOT-002", "knot", 3.4, 0.12, 0.5),
                ],
            },
        ]

        logs: list[TimberLog] = []
        for sample in samples:
            log = TimberLog(
                timber_id=sample["timber_id"],
                wood_type=sample["wood_type"],
                length=sample["length"],
                diameter=sample["diameter"],
                quality=sample["quality"],
                defects=[],
            )
            self.add_defects(log, sample["defects"])
            logs.append(log)
        return logs

    def generate_batch(self, count: int) -> List[TimberLog]:
        """Generate a batch of timber logs using the configured random seed."""
        if count < 0:
            raise ValueError("count cannot be negative")
        return [self.generate_log(f"LOG-{index:03d}") for index in range(count)]

    def add_defects(self, timber_log: TimberLog, defects: List[DefectRegion]) -> None:
        """Attach defect regions to a generated log."""
        for defect in defects:
            if not isinstance(defect, DefectRegion):
                raise TypeError("Each defect must be a DefectRegion instance")
            if defect.position < 0 or defect.position > timber_log.length:
                raise ValueError("Defect position must be within the log length")
            if defect.size <= 0:
                raise ValueError("Defect size must be positive")
            if defect.severity < 0 or defect.severity > 1:
                raise ValueError("Defect severity must be between 0 and 1")
        timber_log.defects.extend(defects)
