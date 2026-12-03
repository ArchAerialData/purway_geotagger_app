import csv
import zipfile
from xml.etree import ElementTree as ET

import pytest
from openpyxl import Workbook, load_workbook

from purway_geotagger.ops.methane_outputs import generate_methane_outputs


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
@pytest.mark.parametrize("cutoff", [0, 10, 20, 20.25])
def test_inclusive_cutoff_outputs_kmz_and_source_preservation(tmp_path, extension, cutoff):
    header = ["methane_concentration", "relative_altitude", "latitude", "longitude", "PAC"]
    altitudes = [-1, 0, cutoff, cutoff + .01, "", "bad", "NaN", "inf"]
    rows = [[1500, altitude, 28, -97, "original"] for altitude in altitudes]
    path = tmp_path / f"flight.{extension}"
    if extension == "csv":
        with path.open("w", newline="") as stream:
            csv.writer(stream).writerows([header, *rows])
    else:
        book = Workbook()
        for row in [header, *rows]:
            book.active.append(row)
        book.save(path)
        book.close()
    before = path.read_bytes()
    result, = generate_methane_outputs([path], 1000, True, False, altitude_cutoff_m=cutoff)
    assert result.cleaned_status == "success", result.cleaned_error
    assert result.counts["altitude_excluded"] == 3
    assert result.counts["altitude_unavailable"] == 4
    assert result.cleaned_rows == result.kmz_rows == 5
    assert result.counts["pac_preserved"] == 5
    assert result.warnings
    with zipfile.ZipFile(result.kmz) as archive:
        tree = ET.fromstring(archive.read("doc.kml"))
        assert len(tree.findall(".//{*}Placemark")) == 5
    if extension == "csv":
        with result.cleaned_csv.open(newline="") as stream:
            values = list(csv.reader(stream))
    else:
        book = load_workbook(result.cleaned_csv)
        values = list(book.active.values)
        book.close()
    assert float(values[1][1]) == cutoff + .01
    assert all(row[-1] == "original" for row in values[1:])
    assert path.read_bytes() == before
    disabled, = generate_methane_outputs([path], 1000, False, False)
    assert disabled.cleaned_rows == 8 and disabled.counts["altitude_excluded"] == 0


def test_calibration_altitude_threshold_and_photo_counts_do_not_overlap(tmp_path):
    path = tmp_path / "flight.csv"
    path.write_text("methane_concentration,relative_altitude,photo\n1500,.5,a.jpg\n1500,10,a.jpg\n0,0,a.jpg\n500,30,a.jpg\n1500,30,missing.jpg\n1500,30,a.jpg\n")
    (tmp_path / "a.jpg").touch()
    result, = generate_methane_outputs([path], 1000, False, altitude_cutoff_m=10)
    assert result.counts["calibration_excluded"] == 1
    assert result.counts["altitude_excluded"] == 2  # Includes zero methane.
    assert result.counts["threshold_excluded"] == 1
    assert result.counts["missing_photo_rows"] == 1
    assert result.cleaned_rows == 1
    assert result.counts["input_rows"] == sum(result.counts[key] for key in (
        "calibration_excluded", "altitude_excluded", "threshold_excluded",
        "missing_photo_rows", "invalid_methane_excluded", "retained_rows"))


@pytest.mark.parametrize("cutoff", [-1, float("nan"), float("inf"), "invalid"])
def test_invalid_cutoff_rejected_before_writing(tmp_path, cutoff):
    with pytest.raises(ValueError, match="Altitude cutoff"):
        generate_methane_outputs([], 1000, False, altitude_cutoff_m=cutoff)


def test_missing_altitude_column_retained_with_warning(tmp_path):
    path = tmp_path / "flight.csv"
    path.write_text("methane_concentration\n1500\n")
    result, = generate_methane_outputs([path], 1000, False, altitude_cutoff_m=20)
    assert result.cleaned_rows == 1
    assert result.counts["altitude_excluded"] == 0
    assert result.counts["altitude_unavailable"] == 1 and result.warnings
