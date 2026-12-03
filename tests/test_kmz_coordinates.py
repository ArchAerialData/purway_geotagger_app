import csv
import zipfile
from xml.etree import ElementTree as ET

import pytest
from openpyxl import Workbook

from purway_geotagger.ops.methane_outputs import generate_methane_outputs

NS = {"k": "http://www.opengis.net/kml/2.2"}


def write_source(path, columns, rows):
    if path.suffix == ".xlsx":
        book = Workbook()
        book.active.append(["Introduction"])
        for row in [columns, *rows]:
            book.active.append(row)
        book.save(path)
        book.close()
    else:
        with path.open("w", newline="") as stream:
            csv.writer(stream).writerows([columns, *rows])


def read_marks(result):
    assert result.kmz_status == "success", result.kmz_error
    with zipfile.ZipFile(result.kmz) as archive:
        root = ET.fromstring(archive.read("doc.kml"))
    return root.findall(".//k:Placemark", NS)


@pytest.mark.parametrize("suffix", [".csv", ".xlsx"])
def test_per_row_target_priority_pair_fallback_and_invalid_skips(tmp_path, suffix):
    path = tmp_path / ("flight" + suffix)
    rows = [
        [1500, 28, -97, 29, -98],  # Target wins.
        [1500, 28, -97, "", -98],  # No mixed pair.
        [1500, 28, -97, 29, "bad"],
        [1500, 28, -97, "NaN", -98],
        [1500, 28, -97, 29, "inf"],
        [1500, 28, -97, 91, -98],
        [1500, 28, -97, 29, -181],
        [1500, "bad", "bad", 29, -98],  # Valid target needs no drone GPS.
        [1500, 91, -97, "", ""],  # Neither valid: table retained, KMZ skipped.
        [1500, 28, -181, "", ""],
        [1500, 28, -97, 0, 0],  # Unavailable destination falls back to drone.
        [1500, 28, -97, -90, 180],  # Inclusive geographic boundaries.
    ]
    write_source(path, ["ppm", "latitude", "longitude", "dest_latitude", "dest_longitude"], rows)
    before = path.read_bytes()
    result, = generate_methane_outputs([path], 1000, True)
    marks = read_marks(result)
    coords = [mark.findtext("k:Point/k:coordinates", namespaces=NS) for mark in marks]
    assert coords == ["-98.0,29.0,0"] + ["-97.0,28.0,0"] * 6 + ["-98.0,29.0,0", "-97.0,28.0,0", "180.0,-90.0,0"]
    assert result.cleaned_rows == 12 and result.kmz_rows == 10
    assert "Destination (target)" in marks[0].findtext("k:description", namespaces=NS)
    assert "Drone (fallback)" in marks[1].findtext("k:description", namespaces=NS)
    assert any("7 KMZ placemarks used drone" in warning for warning in result.warnings)
    assert any("2 retained rows omitted" in warning for warning in result.warnings)
    assert path.read_bytes() == before


@pytest.mark.parametrize("suffix", [".csv", ".xlsx"])
@pytest.mark.parametrize("columns", [
    ["dest_latitude", "dest_longitude"], ["dest_lat", "dest_long"],
    [" DEST LAT ", "Dest-Lon"], ["target_latitude", "target_longitude"],
    ["latitude", "longitude"],
])
def test_only_one_complete_coordinate_source(tmp_path, suffix, columns):
    path = tmp_path / ("flight" + suffix)
    write_source(path, ["ppm", *columns], [[1500, 28, -97]])
    result, = generate_methane_outputs([path], 1000, True)
    marks = read_marks(result)
    assert marks[0].findtext("k:Point/k:coordinates", namespaces=NS) == "-97.0,28.0,0"


def test_incomplete_target_columns_fall_back_without_mixing(tmp_path):
    path = tmp_path / "flight.csv"
    write_source(path, ["ppm", "latitude", "longitude", "dest_lat"], [[1500, 28, -97, 29]])
    result, = generate_methane_outputs([path], 1000, True)
    assert read_marks(result)[0].findtext("k:Point/k:coordinates", namespaces=NS) == "-97.0,28.0,0"


def test_no_complete_pair_fails_kmz_but_preserves_cleaned_output(tmp_path):
    path = tmp_path / "flight.csv"
    write_source(path, ["ppm", "latitude", "dest_longitude"], [[1500, 28, -97]])
    result, = generate_methane_outputs([path], 1000, True)
    assert result.cleaned_status == "success" and result.cleaned_rows == 1
    assert result.kmz_status == "failed" and "complete destination or drone" in result.kmz_error


@pytest.mark.parametrize("suffix", [".csv", ".xlsx"])
def test_destination_zero_pair_only_is_a_sentinel(tmp_path, suffix):
    path = tmp_path / ("zeros" + suffix)
    write_source(path, ["ppm", "latitude", "longitude", "dest_latitude", "dest_longitude"], [
        [1500, 28, -97, "0.0", "-0.0"],
        [1500, "bad", "", 0, 0],  # No usable fallback: omit marker, keep table row.
        [1500, 28, -97, 0, -98],  # Equator remains valid.
        [1500, 28, -97, 29, 0],  # Prime meridian remains valid.
        [1500, 28, -97, .00001, .00001],  # No approximate-zero rejection.
    ])
    before = path.read_bytes()
    result, = generate_methane_outputs([path], 1000, True)
    marks = read_marks(result)
    assert [m.findtext("k:Point/k:coordinates", namespaces=NS) for m in marks] == [
        "-97.0,28.0,0", "-98.0,0.0,0", "0.0,29.0,0", "1e-05,1e-05,0"]
    assert result.cleaned_rows == 5 and result.kmz_rows == 4
    assert "Drone (fallback)" in marks[0].findtext("k:description", namespaces=NS)
    assert any("1 retained rows omitted" in warning for warning in result.warnings)
    assert path.read_bytes() == before


def test_zero_destination_without_drone_columns_omits_marker(tmp_path):
    path = tmp_path / "target.csv"
    write_source(path, ["ppm", "dest_lat", "dest_long"], [[1500, 0, 0]])
    result, = generate_methane_outputs([path], 1000, True)
    assert read_marks(result) == []
    assert result.cleaned_rows == 1


@pytest.mark.parametrize("suffix", [".csv", ".xlsx"])
def test_drone_zero_pair_omitted_without_losing_cleaned_rows(tmp_path, suffix):
    from purway_geotagger.parsers.table_inputs import read_tables

    path = tmp_path / ("drone_zeros" + suffix)
    write_source(path, ["ppm", "latitude", "longitude", "dest_latitude", "dest_longitude"], [
        [1500, 0, 0, 0, 0],
        [1500, "-0.0", "0.0", "", "bad"],
        [1500, 0, 0, 29, -98],  # Valid destination still wins.
        [1500, 0, -97, 0, 0],  # Single-zero drone components remain valid.
        [1500, 28, 0, 0, 0],
        [1500, .00001, .00001, 0, 0],
    ])
    before = path.read_bytes()
    result, = generate_methane_outputs([path], 1000, True)
    marks = read_marks(result)
    assert [m.findtext("k:Point/k:coordinates", namespaces=NS) for m in marks] == [
        "-98.0,29.0,0", "-97.0,0.0,0", "0.0,28.0,0", "1e-05,1e-05,0"]
    assert result.cleaned_rows == 6 and result.kmz_rows == 4
    cleaned = list(read_tables(result.cleaned_csv)[0].data_rows())
    assert len(cleaned) == 6
    assert float(cleaned[0][1]["latitude"]) == float(cleaned[0][1]["longitude"]) == 0
    assert any("2 retained rows omitted" in warning for warning in result.warnings)
    assert any("3 KMZ placemarks used drone" in warning for warning in result.warnings)
    assert path.read_bytes() == before


def test_drone_only_zero_coordinates_omit_marker(tmp_path):
    path = tmp_path / "drone.csv"
    write_source(path, ["ppm", "latitude", "longitude"], [[1500, 0, 0]])
    result, = generate_methane_outputs([path], 1000, True)
    assert read_marks(result) == []
    assert result.cleaned_status == "success" and result.cleaned_rows == 1
