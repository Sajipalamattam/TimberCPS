"""Immutable accounting records and partition state for longitudinal cuts."""

from __future__ import annotations

from dataclasses import dataclass, replace

from .cut_direction import CutDirection
from .longitudinal_cut import LongitudinalCut
from .parallel_breakdown_plan import ParallelProductRegion


@dataclass(frozen=True)
class LongitudinalAccountingResult:
    """Accounting result for one calculated, not-yet-committed cut."""

    transaction_id: str
    cut: LongitudinalCut
    kerf_volume: float
    product_volume: float = 0.0
    offcut_volume: float = 0.0
    region_id: str | None = None
    associated_recovery_id: str | None = None
    total_removed_volume: float | None = None
    cut_direction: CutDirection = CutDirection.LONGITUDINAL

    def __post_init__(self) -> None:
        """Validate the transaction and derive total removed volume."""
        if not self.transaction_id:
            raise ValueError("transaction_id cannot be empty")
        if self.cut_direction is not CutDirection.LONGITUDINAL:
            raise ValueError("longitudinal accounting must use LONGITUDINAL direction")
        if self.cut.cut_direction is not CutDirection.LONGITUDINAL:
            raise ValueError("accounting cut must be longitudinal")
        for name, value in (
            ("kerf_volume", self.kerf_volume),
            ("product_volume", self.product_volume),
            ("offcut_volume", self.offcut_volume),
        ):
            if value < 0:
                raise ValueError(f"{name} cannot be negative")
        expected_total = self.kerf_volume + self.product_volume + self.offcut_volume
        if self.total_removed_volume is not None and abs(self.total_removed_volume - expected_total) > 1e-9:
            raise ValueError("total_removed_volume must equal kerf, product, and offcut volumes")
        object.__setattr__(self, "total_removed_volume", expected_total)
        if self.region_id is not None and not self.region_id:
            raise ValueError("region_id cannot be empty")
        if self.associated_recovery_id is not None and not self.associated_recovery_id:
            raise ValueError("associated_recovery_id cannot be empty")

    @property
    def cut_length(self) -> float:
        """Return the physical longitudinal travel length."""
        return self.cut.longitudinal_end_position - self.cut.longitudinal_start_position

    @property
    def cross_section_offset(self) -> float:
        """Return the cross-section location of the saw plane."""
        return self.cut.cross_section_offset

    @property
    def chord_length(self) -> float:
        """Return the circular chord crossed by the saw plane."""
        return float(self.cut.chord_length)

    @property
    def kerf_width(self) -> float:
        """Return the explicit saw kerf width."""
        return self.cut.kerf_width

    @property
    def waste_volume(self) -> float:
        """Return explicitly supported waste, excluding recovered product."""
        return self.kerf_volume + self.offcut_volume

    @property
    def kerf_band(self) -> tuple[float, float]:
        """Return the cross-section interval occupied by this kerf."""
        half_width = self.kerf_width / 2.0
        return self.cross_section_offset - half_width, self.cross_section_offset + half_width


@dataclass(frozen=True)
class LongitudinalMaterialState:
    """Commit-ready cross-sectional material state separate from axial accounting."""

    initial_volume: float
    remaining_volume: float
    planned_regions: tuple[ParallelProductRegion, ...] = ()
    committed_transactions: tuple[LongitudinalAccountingResult, ...] = ()
    committed_kerf_bands: tuple[tuple[float, float], ...] = ()
    committed_region_ids: tuple[str, ...] = ()
    committed_recovery_ids: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        """Validate state totals without mutating any external material model."""
        if self.initial_volume < 0:
            raise ValueError("initial_volume cannot be negative")
        if self.remaining_volume < -1e-9 or self.remaining_volume > self.initial_volume + 1e-9:
            raise ValueError("remaining_volume must be within the initial material volume")
        if len({item.transaction_id for item in self.committed_transactions}) != len(self.committed_transactions):
            raise ValueError("committed transaction identifiers must be unique")
        if len(set(self.committed_recovery_ids)) != len(self.committed_recovery_ids):
            raise ValueError("committed recovery identifiers must be unique")
        if len(set(self.committed_region_ids)) != len(self.committed_region_ids):
            raise ValueError("committed region identifiers must be unique")

    @classmethod
    def from_initial_volume(
        cls,
        initial_volume: float,
        planned_regions: tuple[ParallelProductRegion, ...] = (),
    ) -> "LongitudinalMaterialState":
        """Create an uncommitted state from a known log volume and optional plan regions."""
        return cls(initial_volume, initial_volume, planned_regions=tuple(planned_regions))

    @property
    def committed_product_volume(self) -> float:
        """Return the total committed recovered-product volume."""
        return sum(item.product_volume for item in self.committed_transactions)

    @property
    def committed_waste_volume(self) -> float:
        """Return committed kerf and explicitly supported offcut waste."""
        return sum(item.waste_volume for item in self.committed_transactions)

    @property
    def committed_total_removed_volume(self) -> float:
        """Return the total volume removed by committed transactions."""
        return sum(item.total_removed_volume for item in self.committed_transactions)

    @property
    def remaining_regions(self) -> tuple[ParallelProductRegion, ...]:
        """Return planned regions not yet committed as recovered products."""
        return tuple(
            region for region in self.planned_regions
            if region.region_id not in self.committed_region_ids
        )

    def conservation_balanced(self, tolerance: float = 1e-9) -> bool:
        """Return whether committed product, waste, and remaining material balance."""
        return abs(
            self.initial_volume
            - (self.committed_product_volume + self.committed_waste_volume + self.remaining_volume)
        ) <= tolerance

    def commit(self, result: LongitudinalAccountingResult) -> "LongitudinalMaterialState":
        """Return a new state with exactly one calculated cut transaction committed."""
        if result.transaction_id in {item.transaction_id for item in self.committed_transactions}:
            raise ValueError("longitudinal transaction has already been committed")
        if result.total_removed_volume > self.remaining_volume + 1e-9:
            raise ValueError("longitudinal transaction exceeds remaining material")
        if result.region_id is not None and result.region_id in self.committed_region_ids:
            raise ValueError("longitudinal product region has already been committed")
        if (
            result.associated_recovery_id is not None
            and result.associated_recovery_id in self.committed_recovery_ids
        ):
            raise ValueError("longitudinal recovery has already been committed")

        left, right = result.kerf_band
        if any(
            left < existing_right - 1e-12 and right > existing_left + 1e-12
            for existing_left, existing_right in self.committed_kerf_bands
        ):
            raise ValueError("longitudinal kerf band overlaps a committed kerf")

        return replace(
            self,
            remaining_volume=max(0.0, self.remaining_volume - result.total_removed_volume),
            committed_transactions=self.committed_transactions + (result,),
            committed_kerf_bands=self.committed_kerf_bands + (result.kerf_band,),
            committed_region_ids=(
                self.committed_region_ids
                if result.region_id is None
                else self.committed_region_ids + (result.region_id,)
            ),
            committed_recovery_ids=(
                self.committed_recovery_ids
                if result.associated_recovery_id is None
                else self.committed_recovery_ids + (result.associated_recovery_id,)
            ),
        )