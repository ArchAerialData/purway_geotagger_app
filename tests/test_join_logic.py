from __future__ import annotations

from pathlib import Path

import pytest

from purway_geotagger.parsers.purway_csv import (
    PurwayCSVIndex,
    REASON_AMBIGUOUS_TIMESTAMP,
    REASON_NO_FILENAME_TIMESTAMP,
    REASON_NO_PHOTO_OR_TIMESTAMP,
)
from purway_geotagger.util.errors import CorrelationError


def _write_csv(path: Path, text: str) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as f:
        f.write(text)


def test_filename_join_wins_when_photo_column_present(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    _write_csv(
        csv_path,
        "Latitude,Longitude,PPM,Time,SourceFile\n"
        "1.0,2.0,10,2023-08-30 20:51:00,IMG_0001.jpg\n",
    )
    index = PurwayCSVIndex.from_csv_files([csv_path])

    match = index.match_photo(tmp_path / "IMG_0001.jpg", max_join_delta_seconds=3)
    assert match.join_method == "FILENAME"


@pytest.mark.parametrize("reference", [
    "20261104_014417.jpg", "flight/20261104_014417.JpG",
    r"C:\flight\20261104_014417.jpg",
])
def test_filename_case_ignores_local_time_shift(tmp_path: Path, reference: str) -> None:
    source = tmp_path / "methane_local.csv"
    _write_csv(source, "latitude,longitude,methane_concentration,time,file_name\n"
               f"30,-94,805,2026-11-03_11:44:17:750,{reference}\n")
    match = PurwayCSVIndex.from_csv_files([source]).match_photo(
        tmp_path / "20261104_014417.JPG", 2)
    assert match.join_method == "FILENAME"
    assert match.datetime_original == "2026:11:03 11:44:17"
    assert match.timestamp_raw == "2026-11-03_11:44:17:750"
    assert (match.lat, match.lon, match.ppm) == (30, -94, 805)
    assert match.source_file_name == reference


@pytest.mark.parametrize("second_ppm", [805, 1251])
def test_case_variant_duplicates_preserve_conflict_detection(tmp_path: Path, second_ppm: int) -> None:
    source = tmp_path / "methane.csv"
    _write_csv(source, "latitude,longitude,methane_concentration,file_name\n"
               "30,-94,805,FlightPhoto.jpg\n"
               f"30,-94,{second_ppm},flightphoto.JPG\n")
    index = PurwayCSVIndex.from_csv_files([source])
    photo = tmp_path / "FLIGHTPHOTO.JpG"
    if second_ppm == 805:
        assert index.match_photo(photo, 2).ppm == 805
    else:
        with pytest.raises(CorrelationError, match="Ambiguous filename join") as error:
            index.match_photo(photo, 2)
        assert "row 2" in str(error.value) and "row 3" in str(error.value)


def test_timestamp_join_nearest_row(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    _write_csv(
        csv_path,
        "Latitude,Longitude,PPM,Timestamp\n"
        "1.0,2.0,10,2023-08-30 20:51:00\n"
        "1.1,2.1,20,2023-08-30 20:51:05\n",
    )
    index = PurwayCSVIndex.from_csv_files([csv_path])

    match = index.match_photo(tmp_path / "2023-08-30_20-51-02.jpg", max_join_delta_seconds=3)
    assert match.join_method == "TIMESTAMP"
    assert match.ppm == 10.0


def test_timestamp_join_ambiguous(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    _write_csv(
        csv_path,
        "Latitude,Longitude,PPM,Timestamp\n"
        "1.0,2.0,10,2023-08-30 20:51:01\n"
        "1.1,2.1,20,2023-08-30 20:51:03\n",
    )
    index = PurwayCSVIndex.from_csv_files([csv_path])

    with pytest.raises(CorrelationError) as excinfo:
        index.match_photo(tmp_path / "2023-08-30_20-51-02.jpg", max_join_delta_seconds=3)
    assert str(excinfo.value) == REASON_AMBIGUOUS_TIMESTAMP


def test_timestamp_join_threshold_fail(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    _write_csv(
        csv_path,
        "Latitude,Longitude,PPM,Timestamp\n"
        "1.0,2.0,10,2023-08-30 20:51:00\n",
    )
    index = PurwayCSVIndex.from_csv_files([csv_path])

    with pytest.raises(CorrelationError) as excinfo:
        index.match_photo(tmp_path / "2023-08-30_20-51-20.jpg", max_join_delta_seconds=3)
    assert "exceeds threshold" in str(excinfo.value)


def test_no_filename_timestamp_reason(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    _write_csv(
        csv_path,
        "Latitude,Longitude,PPM,Timestamp\n"
        "1.0,2.0,10,2023-08-30 20:51:00\n",
    )
    index = PurwayCSVIndex.from_csv_files([csv_path])

    with pytest.raises(CorrelationError) as excinfo:
        index.match_photo(tmp_path / "IMG_0001.jpg", max_join_delta_seconds=3)
    assert str(excinfo.value) == REASON_NO_FILENAME_TIMESTAMP


def test_no_photo_column_and_no_timestamped_rows(tmp_path: Path) -> None:
    csv_path = tmp_path / "data.csv"
    _write_csv(
        csv_path,
        "Latitude,Longitude,PPM\n"
        "1.0,2.0,10\n",
    )
    index = PurwayCSVIndex.from_csv_files([csv_path])

    with pytest.raises(CorrelationError) as excinfo:
        index.match_photo(tmp_path / "IMG_0001.jpg", max_join_delta_seconds=3)
    assert str(excinfo.value) == REASON_NO_PHOTO_OR_TIMESTAMP
