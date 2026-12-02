"""
IST Timezone Boundary Resolution & Formatting Utilities for Central Executive Reporting.
"""
from datetime import date, datetime, timedelta
from typing import List, Optional, Tuple
from fastapi import HTTPException, status

from app.core.timezone import (
    IST,
    UTC,
    end_of_day_ist,
    start_of_day_ist,
    to_ist,
)
from app.schemas.executive_report import PeriodPresetOption


PERIOD_PRESET_DEFINITIONS: List[PeriodPresetOption] = [
    PeriodPresetOption(
        key="LAST_7_DAYS",
        label="Last 7 Days",
        description="Trailing 7 IST calendar days through today",
    ),
    PeriodPresetOption(
        key="LAST_30_DAYS",
        label="Last 30 Days",
        description="Trailing 30 IST calendar days through today",
    ),
    PeriodPresetOption(
        key="LAST_90_DAYS",
        label="Last 90 Days",
        description="Trailing 90 IST calendar days through today",
    ),
    PeriodPresetOption(
        key="CURRENT_MONTH",
        label="Current Month",
        description="1st of the current IST month through today",
    ),
    PeriodPresetOption(
        key="CURRENT_QUARTER",
        label="Current Quarter",
        description="Start of current calendar quarter (IST) through today",
    ),
    PeriodPresetOption(
        key="CURRENT_YEAR",
        label="Current Year",
        description="January 1st of current IST year through today",
    ),
    PeriodPresetOption(
        key="ALL_TIME",
        label="All Time",
        description="Complete historical record since module inception",
    ),
    PeriodPresetOption(
        key="CUSTOM",
        label="Custom Date Range",
        description="Explicit IST start and end calendar dates",
    ),
]


def format_duration_hours(hours: Optional[float]) -> str:
    if hours is None:
        return "N/A"
    if hours <= 0:
        return "0h"
    total_minutes = int(round(hours * 60))
    if total_minutes < 60:
        return f"{total_minutes}m"
    days = total_minutes // 1440
    rem_hours = (total_minutes % 1440) // 60
    rem_mins = total_minutes % 60
    if days > 0:
        return f"{days}d {rem_hours}h"
    if rem_mins > 0:
        return f"{rem_hours}h {rem_mins}m"
    return f"{rem_hours}h"


def format_inr(amount: Optional[float]) -> str:
    if amount is None:
        return "N/A"
    return f"INR {amount:,.2f}"


def ensure_utc_instant(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def in_period_utc(
    dt: Optional[datetime],
    start_utc: Optional[datetime],
    end_utc: Optional[datetime],
) -> bool:
    if dt is None:
        return False
    dt_utc = ensure_utc_instant(dt)
    if start_utc and dt_utc < start_utc:
        return False
    if end_utc and dt_utc > end_utc:
        return False
    return True


def format_ist_dt(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    return to_ist(dt).strftime("%d %b %Y, %H:%M IST")


def format_ist_date(dt: Optional[datetime]) -> str:
    if not dt:
        return "-"
    return to_ist(dt).strftime("%d %b %Y")


def resolve_reporting_period(
    period_preset: str,
    start_date: Optional[date],
    end_date: Optional[date],
    as_of_utc: Optional[datetime] = None,
) -> Tuple[Optional[datetime], Optional[datetime], str]:
    """
    Resolves reporting period into UTC instant bounds [period_start_utc, period_end_utc]
    anchored strictly to Asia/Kolkata (IST) calendar dates.
    """
    now_utc_val = as_of_utc or datetime.now(UTC)
    today = now_utc_val.astimezone(IST).date()
    preset = (period_preset or "LAST_30_DAYS").strip().upper()

    if preset == "ALL_TIME":
        return None, now_utc_val, f"All Time (through {today.strftime('%d %b %Y')} IST)"

    if preset == "CUSTOM":
        if not start_date or not end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Both start_date and end_date are required when period_preset is 'CUSTOM'.",
            )
        if start_date > end_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="start_date cannot be later than end_date.",
            )
        if (end_date - start_date).days > 3650:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Reporting period cannot exceed 10 years (3,650 days).",
            )
        s_ist = start_of_day_ist(start_date)
        e_ist = end_of_day_ist(end_date)
        return (
            s_ist.astimezone(UTC),
            e_ist.astimezone(UTC),
            f"{start_date.strftime('%d %b %Y')} – {end_date.strftime('%d %b %Y')} (IST)",
        )

    if preset == "LAST_7_DAYS":
        s_date = today - timedelta(days=6)
    elif preset == "LAST_30_DAYS":
        s_date = today - timedelta(days=29)
    elif preset == "LAST_90_DAYS":
        s_date = today - timedelta(days=89)
    elif preset == "CURRENT_MONTH":
        s_date = today.replace(day=1)
    elif preset == "CURRENT_QUARTER":
        q_start_month = ((today.month - 1) // 3) * 3 + 1
        s_date = today.replace(month=q_start_month, day=1)
    elif preset == "CURRENT_YEAR":
        s_date = today.replace(month=1, day=1)
    else:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported period_preset: '{period_preset}'.",
        )

    s_ist = start_of_day_ist(s_date)
    e_ist = end_of_day_ist(today)
    return (
        s_ist.astimezone(UTC),
        e_ist.astimezone(UTC),
        f"{s_date.strftime('%d %b %Y')} – {today.strftime('%d %b %Y')} (IST)",
    )
