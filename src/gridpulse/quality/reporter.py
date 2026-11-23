import json
import os
import re
import tempfile
from dataclasses import asdict
from pathlib import Path

from gridpulse.quality.models import QualityReport


class QualityReporterError(Exception):
    pass


class QualityReporter:
    def __init__(
        self,
        output_dir: Path | str = Path("reports/quality"),
    ) -> None:
        self.output_dir = Path(output_dir)

    def _build_payload(self, report: QualityReport) -> dict:
        status_counts = {
            status: sum(
                check.status == status
                for check in report.checks
            )
            for status in ("PASS", "WARN", "FAIL", "ERROR")
        }

        return {
            "report_version": "1.0",
            "run_id": report.run_id,
            "executed_at": report.executed_at.isoformat(),
            "status": report.status,
            "summary": {
                "total_datasets": len(report.dataset_results),
                "total_rows": sum(
                    dataset.row_count
                    for dataset in report.dataset_results
                ),
                "total_checks": len(report.checks),
                "status_counts": status_counts,
            },
            "datasets": [
                asdict(dataset)
                for dataset in report.dataset_results
            ],
            "checks": [
                asdict(check)
                for check in report.checks
            ],
        }

    def write(self, report: QualityReport) -> Path:
        if not re.fullmatch(r"[A-Za-z0-9_-]+", report.run_id):
            raise QualityReporterError(
                "Run ID contains unsupported filename characters"
            )

        filename = f"quality_report_{report.run_id}.json"
        output_path = self.output_dir / filename
        temporary_path = None

        try:
            self.output_dir.mkdir(
                parents=True,
                exist_ok=True,
            )

            payload = self._build_payload(report)

            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.output_dir,
                prefix=f".{filename}.",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)

                json.dump(
                    payload,
                    temporary_file,
                    indent=2,
                    ensure_ascii=False,
                    default=str,
                )
                temporary_file.write("\n")
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            temporary_path.chmod(0o644)
            os.replace(temporary_path, output_path)

            return output_path

        except (OSError, TypeError, ValueError) as exc:
            raise QualityReporterError(
                f"Unable to write quality report for run '{report.run_id}'"
            ) from exc

        finally:
            if temporary_path is not None:
                temporary_path.unlink(missing_ok=True)
