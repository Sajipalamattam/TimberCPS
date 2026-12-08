"""Lightweight strategy comparison and controlled-comparison validation."""

from __future__ import annotations

from statistics import mean, pstdev

from .experiment_result import ExperimentResult


class ExperimentComparisonGroup:
    """Small comparison container for repeated compatible experiments."""

    def __init__(self, results: list[ExperimentResult] | None = None) -> None:
        self._results: list[ExperimentResult] = list(results or [])

    def add_result(self, result: ExperimentResult) -> "ExperimentComparisonGroup":
        if not isinstance(result, ExperimentResult):
            raise TypeError("result must be an ExperimentResult")
        self._results.append(result)
        return self

    def get_results(self) -> list[ExperimentResult]:
        return list(self._results)

    def group_by_strategy(self) -> dict[str, list[ExperimentResult]]:
        grouped: dict[str, list[ExperimentResult]] = {}
        for result in self._results:
            grouped.setdefault(result.strategy, []).append(result)
        return grouped

    def compare_metrics(self, metric_name: str) -> dict[str, dict[str, float | int]]:
        grouped = self.group_by_strategy()
        comparison: dict[str, dict[str, float | int]] = {}
        for strategy, results in grouped.items():
            values = [float(getattr(item, metric_name)) for item in results]
            if not values:
                comparison[strategy] = {"count": 0, "mean": 0.0, "min": 0.0, "max": 0.0, "stddev": 0.0}
                continue
            comparison[strategy] = {
                "count": len(values),
                "mean": mean(values),
                "min": min(values),
                "max": max(values),
                "stddev": pstdev(values) if len(values) > 1 else 0.0,
            }
        return comparison

    @staticmethod
    def validate_controlled_conditions(results: list[ExperimentResult]) -> bool:
        if not results:
            return True
        reference = results[0]
        for result in results[1:]:
            if not reference.crudely_compatible_with(result):
                raise ValueError(
                    "Incompatible experiment conditions for controlled comparison: "
                    f"{reference.product}/{reference.log_id}/{reference.simulation_signature} "
                    f"!= {result.product}/{result.log_id}/{result.simulation_signature}"
                )
        return True


__all__ = ["ExperimentComparisonGroup"]
