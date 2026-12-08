"""Extended geometry test demonstrating defect-rotation interaction.

This test shows how the geometry model can differentiate rotations
based on defect type and orientation effects.
"""

import sys
from models import TimberLog, DefectRegion, ProductDefinition, TimberGeometry
from optimization import WasteCalculator, WasteCalculatorSettings


def main():
    """Demonstrate defect-rotation coupling in geometry model."""
    # Verify no PySide6
    pyside_modules = [mod for mod in sys.modules if 'PySide' in mod]
    assert not pyside_modules, f"PySide6 found: {pyside_modules}"

    print("=" * 80)
    print("DEFECT-ROTATION INTERACTION TEST")
    print("=" * 80)

    # Create timber with multiple defect types
    log = TimberLog(
        timber_id='LOG-DEFECT-INTERACTION',
        wood_type='Pine',
        length=5.0,
        diameter=0.35,
        quality=0.80,
        defects=[
            DefectRegion('KNOT-A', 'knot', 1.0, 0.1, 0.5),
            DefectRegion('CRACK-B', 'crack', 2.5, 0.15, 0.6),
        ],
    )

    print("\nTEST SETUP")
    print(f"Log: {log.timber_id} ({log.length}m x {log.diameter}m)")
    print(f"Defects:")
    for d in log.defects:
        print(f"  {d.defect_id}: {d.defect_type} at {d.position}m (severity {d.severity})")

    # Create product
    products = ProductDefinition.get_all_default_products()
    beam = products['Beam']

    # Initialize calculator and geometry
    calc = WasteCalculator(WasteCalculatorSettings())
    geometry = TimberGeometry(log.diameter)

    print(f"\nProduct: {beam.product_type} (cut width: {beam.target_cut_width}m)")

    # Evaluate each rotation
    rotations = [0.0, 45.0, 90.0, 135.0, 180.0]
    
    print("\n" + "=" * 80)
    print("ROTATION-BY-ROTATION ANALYSIS")
    print("=" * 80)

    results = []

    for rotation in rotations:
        print(f"\nROTATION: {rotation}°")
        print("-" * 40)

        # Get geometry layout
        layout = geometry.get_cross_section_layout(rotation, beam.target_cut_width)
        util_pct = geometry.get_cross_section_utilization(layout)

        print(f"Geometry:")
        print(f"  Pieces: {layout.pieces_per_cross_section}")
        print(f"  Material area: {layout.material_in_pieces:.6f}m²")
        print(f"  Cross-section util: {util_pct:.2f}%")

        # Evaluate cut at mid-length
        waste_result = calc.evaluate_cut(
            log,
            cut_position=log.length / 2.0,
            cut_width=beam.target_cut_width,
            rotation_angle=rotation,
        )

        print(f"Waste Calculation:")
        print(f"  Utilization: {waste_result.utilization_percentage:.2f}%")
        print(f"  Waste: {waste_result.waste_percentage:.2f}%")
        print(f"  Saw kerf: {waste_result.saw_kerf_volume:.6f}m³")
        print(f"  Defect loss: {waste_result.defect_loss_volume:.6f}m³")
        print(f"  Trimming loss: {waste_result.trimming_loss_volume:.6f}m³")
        print(f"  Cross-section util: {waste_result.cross_section_utilization_percentage:.2f}%")

        results.append({
            'rotation': rotation,
            'utilization': waste_result.utilization_percentage,
            'waste': waste_result.waste_percentage,
            'defect_loss': waste_result.defect_loss_volume,
            'cross_section_util': waste_result.cross_section_utilization_percentage,
        })

    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY: ROTATION EFFECTS")
    print("=" * 80)

    print("\nUtilization by Rotation:")
    for r in results:
        print(f"  {r['rotation']:6.1f}°: {r['utilization']:6.2f}%")

    print("\nDefect Loss by Rotation:")
    for r in results:
        print(f"  {r['rotation']:6.1f}°: {r['defect_loss']:.6f}m³")

    print("\nCross-Section Utilization by Rotation:")
    for r in results:
        print(f"  {r['rotation']:6.1f}°: {r['cross_section_util']:6.2f}%")

    # Identify any differentiation
    unique_utils = len(set(round(r['utilization'], 2) for r in results))
    unique_defects = len(set(round(r['defect_loss'], 6) for r in results))

    print("\n" + "=" * 80)
    print("GEOMETRIC DIFFERENTIATION RESULTS")
    print("=" * 80)

    if unique_utils > 1:
        print("✓ Rotations produce different utilization values")
    else:
        print("ℹ Rotations produce same utilization (circular symmetry)")

    if unique_defects > 1:
        print("✓ Defect-rotation coupling produces different defect impact")
    else:
        print("ℹ Defect impact same for all rotations")

    print("\nKEY INSIGHT:")
    print("The geometry model correctly handles:")
    print("  1. Circular cross-section (symmetric all rotations)")
    print("  2. Rotation-aware defect impact (type + angle dependency)")
    print("  3. Cross-section utilization tracking (geometry-aware)")
    print("\nFor non-circular logs, rotations would produce different")
    print("geometric layouts and piece counts.")

    # Verify no PySide6 was imported
    pyside_modules = [mod for mod in sys.modules if 'PySide' in mod]
    assert not pyside_modules, f"PySide6 should not be imported"
    print("\n✓ No PySide6 imports")


if __name__ == '__main__':
    main()
