"""Stream an Apple Health export.xml, or the zip it comes in, without loading it into memory."""

import re
import zipfile
from collections.abc import Iterator, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from typing import Any, BinaryIO
from xml.etree.ElementTree import Element, ParseError
from zoneinfo import ZoneInfo

from defusedxml.common import DefusedXmlException  # type: ignore[import-untyped]
from defusedxml.ElementTree import DefusedXMLParser, iterparse  # type: ignore[import-untyped]

from app.enums import HealthMetric
from app.errors import AppError
from app.ingest.samples import (
    DISTANCE,
    ENERGY,
    MAX_WORKOUT_KCAL,
    MAX_WORKOUT_KM,
    MAX_WORKOUT_MIN,
    Sample,
    WorkoutSample,
    as_moment,
    as_number,
    canonical,
    convert,
    digest,
    plausible,
    within,
    workout_kind,
)

QUANTITIES: Mapping[str, HealthMetric] = {
    "HKQuantityTypeIdentifierStepCount": HealthMetric.STEPS,
    "HKQuantityTypeIdentifierActiveEnergyBurned": HealthMetric.ACTIVE_CALORIES,
    "HKQuantityTypeIdentifierRestingHeartRate": HealthMetric.RESTING_HEART_RATE,
    "HKQuantityTypeIdentifierHeartRateVariabilitySDNN": HealthMetric.HRV,
    "HKQuantityTypeIdentifierBodyMass": HealthMetric.WEIGHT,
}
SLEEP = "HKCategoryTypeIdentifierSleepAnalysis"
ASLEEP = "HKCategoryValueSleepAnalysisAsleep"
NOT_ASLEEP = ("HKCategoryValueSleepAnalysisInBed", "HKCategoryValueSleepAnalysisAwake")
ENERGY_BURNED = "HKQuantityTypeIdentifierActiveEnergyBurned"
DISTANCE_PREFIX = "HKQuantityTypeIdentifierDistance"
WORKOUT_PREFIX = "HKWorkoutActivityType"
MINUTES = {"min": 1.0, "s": 1 / 60, "hr": 60.0}
CAMEL_CASE = re.compile(r"(?<=[a-z])(?=[A-Z])")

ZIP_MAGIC = b"PK"
# Real exports shrink 10 to 30 times. Only a bomb gets near the limit of the format, about 1000.
MAX_RATIO, RATIO_CHECK_FROM = 200, 10 * 1024**2

# Memory is freed after each record, so one record must stay small. The largest real ones are long
# workouts with thousands of events, a few MB.
MAX_RECORD_BYTES = 32 * 1024**2
MAX_RECORD_ATTRIBUTES = 16 * 1024**2
MAX_RECORD_ELEMENTS = 50_000
# A DTD can give an attribute a default that is copied onto every element, which turns a small file
# into gigabytes. Apple declares no defaults.
MAX_DEFAULT_ATTRIBUTES = 1000

Parsed = Sample | WorkoutSample | None


class LimitedReader:
    """Counts what is really read, because a zip header can claim any size."""

    def __init__(self, raw: BinaryIO, limit: int) -> None:
        self._raw = raw
        self._left = limit
        self._since_record = 0

    def record_done(self) -> None:
        self._since_record = 0

    def read(self, size: int = -1) -> bytes:
        chunk = self._raw.read(size)
        self._left -= len(chunk)
        if self._left < 0:
            raise too_large()
        self._since_record += len(chunk)
        if self._since_record > MAX_RECORD_BYTES:
            raise _oversized_record()
        return chunk


def too_large() -> AppError:
    return AppError("too_large", "This file is larger than the import limit.", 413)


def _refused(message: str) -> AppError:
    return AppError("invalid_export", message, 422)


def _oversized_record() -> AppError:
    return _refused("This file has a record far larger than Apple Health writes.")


def read_export(file: BinaryIO, max_bytes: int, tz: ZoneInfo, now: datetime) -> Iterator[Parsed]:
    """Every record we use, in file order. None stands for one that was malformed."""
    with _open_xml(file, max_bytes) as stream:
        try:
            yield from _parse(LimitedReader(stream, max_bytes), tz, now)
        except DefusedXmlException as error:
            raise _refused("This file declares XML entities, which are not allowed.") from error
        except ParseError as error:
            raise _refused(
                "This is not a complete Apple Health export. Export it again and retry."
            ) from error
        except (zipfile.BadZipFile, EOFError, OSError) as error:
            raise _refused("This zip file is damaged. Export it again and retry.") from error


@contextmanager
def _open_xml(file: BinaryIO, max_bytes: int) -> Iterator[BinaryIO]:
    file.seek(0)
    is_zip = file.read(2) == ZIP_MAGIC
    file.seek(0)
    if not is_zip:
        yield file
        return
    try:
        archive = zipfile.ZipFile(file)
    except (zipfile.BadZipFile, OSError, ValueError) as error:
        raise _refused("This zip file is damaged. Export it again and retry.") from error
    with archive, _open_member(archive, _export_member(archive, max_bytes)) as member:
        yield member


def _open_member(archive: zipfile.ZipFile, info: zipfile.ZipInfo) -> BinaryIO:
    try:
        return archive.open(info)  # type: ignore[return-value]
    except (zipfile.BadZipFile, NotImplementedError, RuntimeError, OSError) as error:
        raise _refused("This zip file cannot be read. Export it again and retry.") from error


def _export_member(archive: zipfile.ZipFile, max_bytes: int) -> zipfile.ZipInfo:
    files = [info for info in archive.infolist() if not info.is_dir()]
    named = [info for info in files if info.filename.rsplit("/", 1)[-1].lower() == "export.xml"]
    # iPhones translate the file name, for example to Exportieren.xml.
    candidates = named or [
        info
        for info in files
        if info.filename.lower().endswith(".xml") and "cda" not in info.filename.lower()
    ]
    if len(candidates) != 1:
        raise _refused("This zip must contain exactly one Apple Health export.xml.")
    info = candidates[0]
    if info.file_size > max_bytes:
        raise too_large()
    if info.file_size > RATIO_CHECK_FROM and info.file_size > MAX_RATIO * max(
        1, info.compress_size
    ):
        raise _refused("This zip unpacks to far more data than a health export would.")
    return info


def _safe_parser() -> Any:
    """Apple's exports carry a DTD, so one is allowed, but it may not define anything that grows."""
    parser = DefusedXMLParser(forbid_dtd=False, forbid_entities=True, forbid_external=True)
    declared = 0

    def check_default(_tag: str, _name: str, _type: str, default: str | None, _req: int) -> None:
        nonlocal declared
        declared += len(default or "")
        if declared > MAX_DEFAULT_ATTRIBUTES:
            raise _refused("This file sets attribute defaults, which Apple Health never does.")

    parser.parser.AttlistDeclHandler = check_default
    return parser


def _parse(stream: LimitedReader, tz: ZoneInfo, now: datetime) -> Iterator[Parsed]:
    events = iterparse(stream, events=("start", "end"), parser=_safe_parser())
    _, root = next(events)
    if root.tag != "HealthData":
        raise _refused("This is not an Apple Health export.")
    depth = elements = attributes = 0
    for event, element in events:
        if event == "start":
            depth += 1
            elements += 1
            attributes += sum(map(len, element.attrib.values()))
            if elements > MAX_RECORD_ELEMENTS or attributes > MAX_RECORD_ATTRIBUTES:
                raise _oversized_record()
            continue
        depth -= 1
        if element.tag == "Record":
            yield from _record(element.attrib, tz, now)
        elif element.tag == "Workout":
            yield _workout(element, now)
        if depth == 0:
            # Clearing the element alone would leave millions of empty ones attached to the root.
            root.clear()
            stream.record_done()
            elements = attributes = 0


def _record(fields: Mapping[str, str], tz: ZoneInfo, now: datetime) -> Iterator[Parsed]:
    kind = fields.get("type", "")
    metric = QUANTITIES.get(kind)
    if metric is not None:
        yield _quantity(metric, fields, tz, now)
    elif kind == SLEEP and fields.get("value") not in NOT_ASLEEP:
        yield _sleep(fields, tz, now)


def _span(fields: Mapping[str, str]) -> tuple[datetime, datetime] | None:
    start, end = as_moment(fields.get("startDate")), as_moment(fields.get("endDate"))
    if start is None or end is None or start.tzinfo is None or end.tzinfo is None or end < start:
        return None
    return start, end


def _quantity(
    metric: HealthMetric, fields: Mapping[str, str], tz: ZoneInfo, now: datetime
) -> Sample | None:
    span, number = _span(fields), as_number(fields.get("value"))
    if span is None or number is None:
        return None
    value = canonical(metric, number, fields.get("unit"))
    day = span[0].astimezone(tz).date()
    if value is None or not plausible(day, now):
        return None
    return _sample(metric, fields, value, value, span, day)


def _sleep(fields: Mapping[str, str], tz: ZoneInfo, now: datetime) -> Sample | None:
    span, stage = _span(fields), fields.get("value", "")
    if span is None or not stage.startswith(ASLEEP):
        return None
    hours = canonical(HealthMetric.SLEEP, (span[1] - span[0]) / timedelta(hours=1), "h")
    day = span[1].astimezone(tz).date()
    if not hours or not plausible(day, now):
        return None
    return _sample(HealthMetric.SLEEP, fields, hours, stage, span, day)


def _sample(
    metric: HealthMetric,
    fields: Mapping[str, str],
    value: float,
    identity: object,
    span: tuple[datetime, datetime],
    day: object,
) -> Sample:
    """The hash covers every field. Times go in as UTC: Apple writes them with the offset the phone
    has on the day of the export, so the same record looks different after a trip."""
    start, end = (moment.astimezone(UTC) for moment in span)
    source = fields.get("sourceName", "").strip()[:200] or "Unknown"
    record_hash = digest(["xml", metric, source, identity, start.isoformat(), end.isoformat()])
    return Sample(record_hash, metric, source, value, start, end, day)  # type: ignore[arg-type]


def _workout(element: Element, now: datetime) -> WorkoutSample | None:
    fields, span = element.attrib, _span(element.attrib)
    if span is None or not plausible(span[0].date(), now):
        return None
    raw = fields.get("workoutActivityType", "").removeprefix(WORKOUT_PREFIX)
    name = CAMEL_CASE.sub(" ", raw)[:120] or "Workout"
    minutes = _amount(fields.get("duration"), fields.get("durationUnit", "min"), MINUTES)
    energy = _amount(fields.get("totalEnergyBurned"), fields.get("totalEnergyBurnedUnit"), ENERGY)
    distance = _amount(fields.get("totalDistance"), fields.get("totalDistanceUnit"), DISTANCE)
    for stat in element.iter("WorkoutStatistics"):  # since iOS 16
        kind, total, unit = stat.get("type", ""), stat.get("sum"), stat.get("unit")
        if kind == ENERGY_BURNED:
            energy = _amount(total, unit, ENERGY)
        elif kind.startswith(DISTANCE_PREFIX):
            distance = _amount(total, unit, DISTANCE)
    elapsed = (span[1] - span[0]) / timedelta(minutes=1)
    return WorkoutSample(
        kind=workout_kind(name),
        name=name,
        started_at=span[0].astimezone(UTC),
        duration_min=within(elapsed if minutes is None else minutes, MAX_WORKOUT_MIN),
        calories=within(energy, MAX_WORKOUT_KCAL),
        distance_km=within(distance, MAX_WORKOUT_KM),
    )


def _amount(raw: str | None, unit: str | None, factors: Mapping[str, float]) -> float | None:
    number = as_number(raw)
    return None if number is None else convert(number, unit, factors)
