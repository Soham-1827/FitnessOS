"""Builders for Apple Health exports and Health Auto Export bodies."""

import io
import zipfile
from collections.abc import Iterable
from typing import Any

WATCH = "Apple Watch"
PHONE = "iPhone"

# The start of a real export: comments, element and attribute declarations, but no entities.
DTD = """<!DOCTYPE HealthData [
<!-- HealthKit Export Version: 14 -->
<!ELEMENT HealthData (ExportDate,Me,(Record|Correlation|Workout|ActivitySummary)*)>
<!ATTLIST HealthData
  locale CDATA #REQUIRED
>
<!ELEMENT Record ((MetadataEntry|HeartRateVariabilityMetadataList)*)>
<!ATTLIST Record
  type          CDATA #REQUIRED
  unit          CDATA #IMPLIED
  value         CDATA #IMPLIED
  sourceName    CDATA #REQUIRED
  startDate     CDATA #REQUIRED
  endDate       CDATA #REQUIRED
>
]>
"""


def record(
    kind: str, value: object, unit: str, start: str, end: str | None = None, source: str = WATCH
) -> str:
    """`start` and `end` are Kolkata wall-clock times such as "2026-03-17 08:00"."""
    return (
        f'<Record type="HKQuantityTypeIdentifier{kind}" sourceName="{source}" sourceVersion="10.1" '
        f'unit="{unit}" creationDate="{start}:00 +0530" startDate="{start}:00 +0530" '
        f'endDate="{end or start}:00 +0530" value="{value}"/>'
    )


def steps(value: object, start: str, end: str | None = None, source: str = WATCH) -> str:
    return record("StepCount", value, "count", start, end, source)


def sleep(start: str, end: str, stage: str = "AsleepCore", source: str = WATCH) -> str:
    return (
        f'<Record type="HKCategoryTypeIdentifierSleepAnalysis" sourceName="{source}" '
        f'creationDate="{end}:00 +0530" startDate="{start}:00 +0530" endDate="{end}:00 +0530" '
        f'value="HKCategoryValueSleepAnalysis{stage}"/>'
    )


def export(*items: str, dtd: str = DTD) -> bytes:
    body = "\n ".join(items)
    return (
        f'<?xml version="1.0" encoding="UTF-8"?>\n{dtd}<HealthData locale="en_IN">\n'
        f' <ExportDate value="2026-03-18 08:55:00 +0530"/>\n'
        f' <Me HKCharacteristicTypeIdentifierBiologicalSex="HKBiologicalSexNotSet"/>\n'
        f" {body}\n</HealthData>\n"
    ).encode()


def zipped(files: dict[str, bytes]) -> bytes:
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in files.items():
            archive.writestr(name, content)
    return buffer.getvalue()


def hae_metric(name: str, units: str, points: Iterable[dict[str, Any]]) -> dict[str, Any]:
    return {"name": name, "units": units, "data": list(points)}


def hae(*metrics: dict[str, Any], workouts: Iterable[dict[str, Any]] = ()) -> dict[str, Any]:
    return {"data": {"metrics": list(metrics), "workouts": list(workouts)}}
