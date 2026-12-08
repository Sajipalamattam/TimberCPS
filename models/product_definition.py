"""Product specification used to define target output from a timber log."""

from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar


@dataclass
class ProductDefinition:
    """Describes a product category and its target processing requirements."""

    product_type: str
    target_cut_width: float
    min_cut_width: float
    max_cut_width: float
    quality_priority: float = 1.0
    defect_tolerance: float = 0.0
    utilization_priority: float = 1.0
    waste_priority: float = 1.0
    description: str = ""
    product_width: float | None = None
    product_thickness: float | None = None
    minimum_product_length: float | None = None
    maximum_product_length: float | None = None
    preferred_product_length: float | None = None
    kerf_width: float = 0.02

    SUPPORTED_PRODUCT_TYPES: ClassVar[set[str]] = {
        "Furniture",
        "Furniture Plank",
        "Tabletop Plank",
        "Cabinet Board",
        "Beam",
        "Pole",
        "Firewood",
        "Construction Timber",
        "Packaging Wood",
    }

    DEFAULT_PRODUCTS: ClassVar[dict[str, "ProductDefinition"]] = {}

    def __post_init__(self) -> None:
        """Validate the product specification."""
        normalized_type = self.product_type.strip()
        if normalized_type not in self.SUPPORTED_PRODUCT_TYPES:
            raise ValueError(
                f"Unsupported product type '{self.product_type}'. Supported types: {sorted(self.SUPPORTED_PRODUCT_TYPES)}"
            )
        self.product_type = normalized_type

        if self.target_cut_width <= 0:
            raise ValueError("target_cut_width must be positive")
        if self.min_cut_width <= 0:
            raise ValueError("min_cut_width must be positive")
        if self.max_cut_width <= 0:
            raise ValueError("max_cut_width must be positive")
        if self.min_cut_width > self.max_cut_width:
            raise ValueError("min_cut_width cannot exceed max_cut_width")
        if self.target_cut_width < self.min_cut_width or self.target_cut_width > self.max_cut_width:
            raise ValueError("target_cut_width must be within min_cut_width and max_cut_width")
        if self.product_width is None:
            self.product_width = self.target_cut_width
        if self.product_thickness is None:
            self.product_thickness = self.target_cut_width
        if self.product_width <= 0:
            raise ValueError("product_width must be positive")
        if self.product_thickness <= 0:
            raise ValueError("product_thickness must be positive")
        if self.minimum_product_length is None:
            self.minimum_product_length = self.min_cut_width
        if self.maximum_product_length is None:
            self.maximum_product_length = self.max_cut_width
        if self.preferred_product_length is None:
            self.preferred_product_length = self.target_cut_width
        if self.minimum_product_length <= 0 or self.maximum_product_length <= 0:
            raise ValueError("product length bounds must be positive")
        if self.minimum_product_length > self.maximum_product_length:
            raise ValueError("minimum_product_length cannot exceed maximum_product_length")
        if not self.minimum_product_length <= self.preferred_product_length <= self.maximum_product_length:
            raise ValueError("preferred_product_length must be within product length bounds")
        if self.kerf_width <= 0:
            raise ValueError("kerf_width must be positive")
        if self.quality_priority < 0:
            raise ValueError("quality_priority cannot be negative")
        if self.defect_tolerance < 0:
            raise ValueError("defect_tolerance cannot be negative")
        if self.utilization_priority < 0:
            raise ValueError("utilization_priority cannot be negative")
        if self.waste_priority < 0:
            raise ValueError("waste_priority cannot be negative")

    def is_cut_width_within_range(self, cut_width: float) -> bool:
        """Return whether a candidate cut width fits the product definition."""
        return self.min_cut_width <= cut_width <= self.max_cut_width

    @property
    def product_length(self) -> float:
        """Return the preferred axial length, retaining the legacy alias."""
        return float(self.preferred_product_length)

    @property
    def min_product_length(self) -> float:
        """Return the minimum permitted axial product length."""
        return float(self.minimum_product_length)

    @property
    def max_product_length(self) -> float:
        """Return the maximum permitted axial product length."""
        return float(self.maximum_product_length)

    def quality_requirement_met(self, log_quality: float) -> bool:
        """Return whether the log quality satisfies the product's minimum requirement."""
        return log_quality >= self.quality_priority

    @classmethod
    def get_all_default_products(cls) -> dict[str, "ProductDefinition"]:
        """Return a configuration catalog of supported product specifications."""
        if cls.DEFAULT_PRODUCTS:
            return cls.DEFAULT_PRODUCTS

        cls.DEFAULT_PRODUCTS = {
            "Furniture": ProductDefinition(
                product_type="Furniture",
                target_cut_width=0.08,
                min_cut_width=0.05,
                max_cut_width=0.12,
                product_width=0.08,
                product_thickness=0.04,
                preferred_product_length=0.08,
                quality_priority=0.9,
                defect_tolerance=0.1,
                utilization_priority=1.2,
                waste_priority=1.1,
                description="High-quality furniture grade output requiring clean sections and minimal defects.",
            ),
            "Furniture Plank": ProductDefinition(
                product_type="Furniture Plank",
                target_cut_width=1.2,
                min_cut_width=0.8,
                max_cut_width=2.4,
                product_width=0.18,
                product_thickness=0.04,
                minimum_product_length=0.8,
                maximum_product_length=2.4,
                preferred_product_length=1.2,
                quality_priority=0.9,
                defect_tolerance=0.1,
                utilization_priority=1.2,
                waste_priority=1.1,
                description="Furniture-grade plank with clean, moderate-width sections for joinery and panels.",
            ),
            "Tabletop Plank": ProductDefinition(
                product_type="Tabletop Plank",
                target_cut_width=2.0,
                min_cut_width=1.2,
                max_cut_width=3.0,
                product_width=0.30,
                product_thickness=0.05,
                minimum_product_length=1.2,
                maximum_product_length=3.0,
                preferred_product_length=2.0,
                quality_priority=0.98,
                defect_tolerance=0.05,
                utilization_priority=1.3,
                waste_priority=1.0,
                description="Wide, long tabletop plank requiring high-quality, low-defect material.",
            ),
            "Cabinet Board": ProductDefinition(
                product_type="Cabinet Board",
                target_cut_width=0.8,
                min_cut_width=0.5,
                max_cut_width=1.5,
                product_width=0.25,
                product_thickness=0.02,
                minimum_product_length=0.5,
                maximum_product_length=1.5,
                preferred_product_length=0.8,
                quality_priority=0.85,
                defect_tolerance=0.15,
                utilization_priority=1.25,
                waste_priority=1.05,
                description="Thin cabinet-oriented board for furniture panels and casework components.",
            ),
            "Beam": ProductDefinition(
                product_type="Beam",
                target_cut_width=0.12,
                min_cut_width=0.08,
                max_cut_width=0.18,
                product_width=0.12,
                product_thickness=0.06,
                preferred_product_length=0.12,
                quality_priority=0.8,
                defect_tolerance=0.2,
                utilization_priority=1.3,
                waste_priority=1.0,
                description="Structural beam production balancing yield and strength needs.",
            ),
            "Pole": ProductDefinition(
                product_type="Pole",
                target_cut_width=0.15,
                min_cut_width=0.1,
                max_cut_width=0.22,
                product_width=0.15,
                product_thickness=0.075,
                preferred_product_length=0.15,
                quality_priority=0.75,
                defect_tolerance=0.25,
                utilization_priority=1.25,
                waste_priority=0.95,
                description="Long pole production with moderate defect tolerance and high utilization emphasis.",
            ),
            "Firewood": ProductDefinition(
                product_type="Firewood",
                target_cut_width=0.18,
                min_cut_width=0.12,
                max_cut_width=0.28,
                product_width=0.18,
                product_thickness=0.09,
                preferred_product_length=0.18,
                quality_priority=0.55,
                defect_tolerance=0.4,
                utilization_priority=1.4,
                waste_priority=1.2,
                description="Energy product emphasizing yield and tolerance to lower quality material.",
            ),
            "Construction Timber": ProductDefinition(
                product_type="Construction Timber",
                target_cut_width=0.14,
                min_cut_width=0.1,
                max_cut_width=0.2,
                product_width=0.14,
                product_thickness=0.07,
                preferred_product_length=0.14,
                quality_priority=0.7,
                defect_tolerance=0.3,
                utilization_priority=1.3,
                waste_priority=1.0,
                description="Balanced construction product requiring moderate quality and defect tolerance.",
            ),
            "Packaging Wood": ProductDefinition(
                product_type="Packaging Wood",
                target_cut_width=0.2,
                min_cut_width=0.15,
                max_cut_width=0.3,
                product_width=0.2,
                product_thickness=0.1,
                preferred_product_length=0.2,
                quality_priority=0.5,
                defect_tolerance=0.45,
                utilization_priority=1.45,
                waste_priority=1.15,
                description="Packaging stock optimized for volume yield and tolerance to lower cosmetics.",
            ),
        }
        return cls.DEFAULT_PRODUCTS

    @classmethod
    def get_product(cls, product_name: str) -> "ProductDefinition":
        """Return a product configuration by product name."""
        products = cls.get_all_default_products()
        normalized_name = product_name.strip()
        if normalized_name not in products:
            raise KeyError(f"Unknown product: {product_name}")
        return products[normalized_name]
