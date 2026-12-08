"""Focused validation for the Phase 3A product catalog additions."""

from __future__ import annotations

from models import ProductDefinition


EXPECTED_NEW_PRODUCTS = {
    "Furniture Plank": (1.2, 0.8, 2.4, 0.18, 0.04),
    "Tabletop Plank": (2.0, 1.2, 3.0, 0.30, 0.05),
    "Cabinet Board": (0.8, 0.5, 1.5, 0.25, 0.02),
}


def test_furniture_products_are_retrievable_and_valid() -> None:
    """All Phase 3A products use valid, distinct existing model fields."""
    for name, expected in EXPECTED_NEW_PRODUCTS.items():
        product = ProductDefinition.get_product(name)
        target_length, minimum, maximum, width, thickness = expected

        assert product.product_type == name
        assert product.target_cut_width == target_length
        assert product.min_product_length == minimum
        assert product.max_product_length == maximum
        assert product.preferred_product_length == target_length
        assert product.product_width == width
        assert product.product_thickness == thickness
        assert minimum <= target_length <= maximum
        assert product.product_width > 0
        assert product.product_thickness > 0
        assert product.kerf_width > 0


def test_existing_catalog_and_construction_timber_are_preserved() -> None:
    """Existing catalog names remain available and Construction Timber is unchanged."""
    catalog = ProductDefinition.get_all_default_products()
    existing_names = {
        "Furniture",
        "Beam",
        "Pole",
        "Firewood",
        "Construction Timber",
        "Packaging Wood",
    }
    assert existing_names <= set(catalog)
    assert {"Furniture Plank", "Tabletop Plank", "Cabinet Board"} <= set(catalog)

    construction = ProductDefinition.get_product("Construction Timber")
    assert construction.target_cut_width == 0.14
    assert construction.min_cut_width == 0.1
    assert construction.max_cut_width == 0.2
    assert construction.product_width == 0.14
    assert construction.product_thickness == 0.07
    assert construction.preferred_product_length == 0.14
    assert construction.quality_priority == 0.7
    assert construction.defect_tolerance == 0.3
    assert construction.utilization_priority == 1.3
    assert construction.waste_priority == 1.0


if __name__ == "__main__":
    test_furniture_products_are_retrievable_and_valid()
    test_existing_catalog_and_construction_timber_are_preserved()
    print("PRODUCT DEFINITIONS TEST PASSED")
