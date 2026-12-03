import csv
from html.parser import HTMLParser
from xml.etree import ElementTree as ET
import zipfile

import pytest
from openpyxl import Workbook

from purway_geotagger.ops.methane_outputs import generate_methane_outputs
from purway_geotagger.ops.kmz_popup import reading_description, serialize_kml

NS = {"k": "http://www.opengis.net/kml/2.2"}


class HtmlContent(HTMLParser):
    def __init__(self, html):
        super().__init__(convert_charrefs=True)
        self.tags, self.text = [], []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)

    def handle_data(self, data):
        self.text.append(data)


@pytest.mark.parametrize("extension", ["csv", "xlsx"])
def test_popup_metadata_sidebar_and_retained_rows(tmp_path, extension):
    header = ["methane_concentration", "relative_altitude", "latitude", "longitude", "file_name", "PAC", "Notes <&>"]
    attack = '<script>alert("bad")</script> & ]]> <a href="javascript:bad">link</a>'
    rows = [[1600, 21, 28, -97, "flight.jpg", "preserved", attack],
            [1500, 20, 28, -97, "flight.jpg", "excluded", "Not retained"]]
    path = tmp_path / f"readings & data.{extension}"
    if extension == "xlsx":
        book = Workbook()
        sheet = book.active
        sheet.title = "Flight & A"
        sheet.append(["Introductory text"])
        for row in [header, *rows]:
            sheet.append(row)
        book.create_sheet("Notes").append(["Unrelated"])
        book.save(path)
        book.close()
    else:
        with path.open("w", newline="", encoding="utf-8") as stream:
            csv.writer(stream).writerows([header, *rows])
    (tmp_path / "flight.jpg").touch()
    before = path.read_bytes()
    result, = generate_methane_outputs([path], 1000, True, altitude_cutoff_m=20)
    assert result.kmz_status == "success", result.kmz_error
    assert result.kmz_rows == result.cleaned_rows == 1
    with zipfile.ZipFile(result.kmz) as archive:
        assert archive.namelist() == ["doc.kml"]  # No external workflow or photo copies.
        raw = archive.read("doc.kml")
    assert b"<![CDATA[" in raw
    root = ET.fromstring(raw)
    mark, = root.findall(".//k:Placemark", NS)
    assert mark.findtext("k:name", namespaces=NS) == "1600 PPM - flight.jpg"
    assert mark.find("k:Snippet", NS).get("maxLines") == "0"
    style = mark.findtext("k:styleUrl", namespaces=NS)
    assert root.find(f".//k:Style[@id='{style[1:]}']/k:LabelStyle/k:scale", NS).text == "0"
    html = mark.findtext("k:description", namespaces=NS)
    parsed = HtmlContent(html)
    assert "script" not in parsed.tags and "a" not in parsed.tags
    assert attack in parsed.text and "Notes <&>" in parsed.text
    assert path.name in parsed.text and "preserved" in parsed.text
    assert "excluded" not in parsed.text and "Not retained" not in parsed.text
    assert str(3 if extension == "xlsx" else 2) in parsed.text
    assert all(color in html for color in ("#9CBCE2", "#FFFFFF", "#D4E4F3"))
    assert "word-wrap:break-word" in html and "overflow:auto" in html
    assert path.read_bytes() == before
    if extension == "xlsx":
        assert root.findtext(".//k:Folder/k:name", namespaces=NS) == "Flight & A"
        assert "Flight & A" in parsed.text


def test_missing_photo_fallback_and_calculated_pac(tmp_path):
    path = tmp_path / "flight.csv"
    path.write_text("ppm,relative_altitude,latitude,longitude\n1500,30,28,-97\n")
    result, = generate_methane_outputs([path], 1000, True)
    with zipfile.ZipFile(result.kmz) as archive:
        root = ET.fromstring(archive.read("doc.kml"))
    mark = root.find(".//k:Placemark", NS)
    assert mark.findtext("k:name", namespaces=NS) == "1500 PPM - Row 2"
    parsed = HtmlContent(mark.findtext("k:description", namespaces=NS))
    assert "PAC" in parsed.text and "50.0" in parsed.text


def test_plain_values_blanks_zero_unicode_controls_and_cdata_round_trip():
    html = reading_description([("PAC", None), ("Zero", 0), ("Pilot", "José\x00 & <b>Hi</b>")])
    parsed = HtmlContent(html)
    assert "0" in parsed.text and "José & <b>Hi</b>" in parsed.text
    assert "\x00" not in html
    root = ET.Element("kml")
    ET.SubElement(root, "description").text = "before ]]> after"
    assert ET.fromstring(serialize_kml(root)).findtext("description") == "before ]]> after"


def test_unnamed_columns_keep_their_individual_values(tmp_path):
    path = tmp_path / "flight.csv"
    path.write_text("ppm,latitude,longitude,,\n1500,28,-97,first value,second value\n")
    result, = generate_methane_outputs([path], 1000, True)
    assert result.kmz_status == "success", result.kmz_error
    with zipfile.ZipFile(result.kmz) as archive:
        root = ET.fromstring(archive.read("doc.kml"))
    parsed = HtmlContent(root.findtext(".//k:Placemark/k:description", namespaces=NS))
    assert "Column 4" in parsed.text and "Column 5" in parsed.text
    assert "first value" in parsed.text and "second value" in parsed.text
