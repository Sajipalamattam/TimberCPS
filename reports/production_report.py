"""Production report generation and summary output."""

from __future__ import annotations

from models import ProductionSummary


class ProductionReport:
    """Creates summaries and report artifacts from production results."""

    def __init__(self, summary: ProductionSummary | None = None) -> None:
        """Initialize the report generator."""
        self.summary = summary

    def generate_text_summary(self) -> str:
        """Return a textual summary for the processing run."""
        raise NotImplementedError

    def export_pdf(self, output_path: str) -> str:
        """Export the report to a PDF file."""
        raise NotImplementedError
