"""Pure 2D cylindrical cross-section slot allocation for breakdown planning."""

from __future__ import annotations

import math
from typing import Iterable

from models import CrossSectionSlot, TimberLog


class CrossSectionSlotAllocator:
    """Allocate deterministic non-overlapping rectangular slots in a circle."""

    def __init__(self, timber_log: TimberLog) -> None:
        """Create an allocator from the existing log diameter."""
        if timber_log.diameter <= 0:
            raise ValueError("timber_log diameter must be positive")
        self.radius = timber_log.diameter / 2.0

    def slot_fits(self, slot: CrossSectionSlot) -> bool:
        """Return whether all four rotated slot corners fit inside the circle."""
        return all(
            x * x + y * y <= self.radius * self.radius + 1e-12
            for x, y in self._rotated_corners(slot)
        )

    def try_create_slot(
        self,
        slot_id: str,
        offset_x: float,
        offset_y: float,
        width: float,
        thickness: float,
        rotation_angle: float = 0.0,
    ) -> CrossSectionSlot | None:
        """Create a slot only when its corners fit inside the circular section."""
        slot = CrossSectionSlot(
            slot_id=slot_id,
            offset_x=offset_x,
            offset_y=offset_y,
            width=width,
            thickness=thickness,
            rotation_angle=rotation_angle,
        )
        return slot if self.slot_fits(slot) else None

    @staticmethod
    def slots_overlap(first: CrossSectionSlot, second: CrossSectionSlot) -> bool:
        """Return whether conservative axis-aligned slot bounds overlap."""
        first_left, first_right, first_bottom, first_top = CrossSectionSlotAllocator._bounds(first)
        second_left, second_right, second_bottom, second_top = CrossSectionSlotAllocator._bounds(second)
        return not (
            first_right <= second_left + 1e-12
            or second_right <= first_left + 1e-12
            or first_top <= second_bottom + 1e-12
            or second_top <= first_bottom + 1e-12
        )

    def allocate_slots(
        self,
        width: float,
        thickness: float,
        rotation_angle: float = 0.0,
        max_slots: int | None = None,
        slot_prefix: str = "slot",
    ) -> tuple[CrossSectionSlot, ...]:
        """Return deterministic non-overlapping slots for one board shape."""
        if width <= 0 or thickness <= 0:
            raise ValueError("slot dimensions must be positive")
        if max_slots is not None and max_slots < 0:
            raise ValueError("max_slots cannot be negative")
        if max_slots == 0:
            return ()

        accepted: list[CrossSectionSlot] = []
        for offset_x, offset_y in self._candidate_centers(width, thickness):
            slot = self.try_create_slot(
                f"{slot_prefix}-{len(accepted)}",
                offset_x,
                offset_y,
                width,
                thickness,
                rotation_angle,
            )
            if slot is None or any(self.slots_overlap(slot, existing) for existing in accepted):
                continue
            accepted.append(slot)
            if max_slots is not None and len(accepted) >= max_slots:
                break
        return tuple(accepted)

    def _candidate_centers(self, width: float, thickness: float) -> Iterable[tuple[float, float]]:
        """Yield center-first grid candidates in deterministic order."""
        yield 0.0, 0.0
        step = min(width, thickness)
        limit = self.radius + max(width, thickness)
        count = math.ceil(limit / step)
        for row in range(1, count + 1):
            distance = row * step
            for offset_x, offset_y in (
                (0.0, distance),
                (distance, 0.0),
                (0.0, -distance),
                (-distance, 0.0),
            ):
                yield offset_x, offset_y

    @staticmethod
    def _rotated_corners(slot: CrossSectionSlot) -> tuple[tuple[float, float], ...]:
        """Return the four corners after rotation around the slot center."""
        angle = math.radians(slot.rotation_angle)
        cosine = math.cos(angle)
        sine = math.sin(angle)
        half_width = slot.width / 2.0
        half_thickness = slot.thickness / 2.0
        corners = (
            (-half_width, -half_thickness),
            (-half_width, half_thickness),
            (half_width, -half_thickness),
            (half_width, half_thickness),
        )
        return tuple(
            (
                slot.offset_x + local_x * cosine - local_y * sine,
                slot.offset_y + local_x * sine + local_y * cosine,
            )
            for local_x, local_y in corners
        )

    @classmethod
    def _bounds(cls, slot: CrossSectionSlot) -> tuple[float, float, float, float]:
        """Return conservative axis-aligned bounds for a rotated slot."""
        corners = cls._rotated_corners(slot)
        x_values = [point[0] for point in corners]
        y_values = [point[1] for point in corners]
        return min(x_values), max(x_values), min(y_values), max(y_values)
