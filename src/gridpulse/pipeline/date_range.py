import calendar
from dataclasses import dataclass
from datetime import date, timedelta

from gridpulse.config.models import (
    AnalysisConfig,
    IncrementalConfig,
)


@dataclass(frozen=True)
class DateRange:
    start_date: date
    end_date: date


def subtract_calendar_months(value: date, months: int) -> date:
    month_index = value.year * 12 + value.month - 1 - months
    year, month_index = divmod(month_index, 12)
    month = month_index + 1
    day = min(value.day, calendar.monthrange(year, month)[1])

    return date(year, month, day)


class DateRangeCalculator:
    def __init__(
        self,
        analysis: AnalysisConfig,
        incremental: IncrementalConfig,
    ) -> None:
        self.analysis = analysis
        self.incremental = incremental

    def open_meteo(
        self,
        watermark: date | None = None,
    ) -> DateRange:
        start_date = self.analysis.start_date

        if self.incremental.enabled and watermark is not None:
            start_date = max(
                start_date,
                watermark
                - timedelta(
                    days=self.incremental.open_meteo_lookback_days
                ),
            )

        return DateRange(
            start_date=start_date,
            end_date=self.analysis.end_date,
        )

    def ember(
        self,
        watermark: date | None = None,
    ) -> DateRange:
        start_date = self.analysis.start_date

        if self.incremental.enabled and watermark is not None:
            start_date = max(
                start_date,
                subtract_calendar_months(
                    watermark,
                    self.incremental.ember_lookback_months,
                ),
            )

        return DateRange(
            start_date=start_date,
            end_date=self.analysis.end_date,
        )
