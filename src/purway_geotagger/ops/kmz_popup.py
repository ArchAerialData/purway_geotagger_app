"""Presentation only: escaped reading tables and shared Google Earth styles."""
from html import escape
import re
import xml.etree.ElementTree as ET
from xml.dom import minidom


STYLE_ID = "methaneReading"
_INVALID_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ud800-\udfff\ufffe\uffff]")


def plain_text(value: object) -> str:
    return _INVALID_XML.sub("", "" if value is None else str(value))


def reading_description(rows: list[tuple[str, object]]) -> str:
    """All source headers/values are text, never trusted markup or links."""
    cells = []
    for index, (label, value) in enumerate(rows):
        background = "#FFFFFF" if index % 2 == 0 else "#D4E4F3"
        cells.append(
            f'<tr bgcolor="{background}"><td width="180"><b>{escape(plain_text(label))}</b></td>'
            f'<td>{escape(plain_text(value))}</td></tr>'
        )
    return (
        '<style type="text/css">'
        '.reading_table td {padding:6px;border:1px solid #8A9FB5;'
        'white-space:normal;word-wrap:break-word;overflow-wrap:break-word;}'
        '</style>'
        '<div style="width:640px;max-height:600px;overflow:auto;'
        'color:#111111;background-color:#FFFFFF;font:13px Arial,sans-serif;">'
        '<table class="reading_table" width="620" border="1" cellpadding="6" cellspacing="0" '
        'style="width:620px;table-layout:fixed;border-collapse:collapse;color:#111111;">'
        '<tr bgcolor="#9CBCE2"><td colspan="2" align="center"><b>METHANE READING</b></td></tr>'
        '<tr bgcolor="#9CBCE2"><td width="180"><b>Field</b></td><td><b>Value</b></td></tr>'
        + "".join(cells) + '</table></div>'
    )


def add_reading_style(document: ET.Element) -> None:
    style = ET.SubElement(document, "Style", id=STYLE_ID)
    icon = ET.SubElement(style, "IconStyle")
    # Use Google Earth's default marker; no remote image dependency.
    ET.SubElement(icon, "scale").text = "1.0"
    label = ET.SubElement(style, "LabelStyle")
    ET.SubElement(label, "scale").text = "0"
    balloon = ET.SubElement(style, "BalloonStyle")
    ET.SubElement(balloon, "bgColor").text = "ffffffff"
    ET.SubElement(balloon, "textColor").text = "ff111111"
    ET.SubElement(balloon, "text").text = "$[description]"


def serialize_kml(root: ET.Element) -> bytes:
    """Use an XML serializer for names and real CDATA for balloon HTML."""
    document = minidom.parseString(ET.tostring(root, encoding="utf-8"))
    try:
        for description in document.getElementsByTagName("description"):
            text = "".join(child.data for child in description.childNodes)
            for child in list(description.childNodes):
                description.removeChild(child).unlink()
            # Split any terminator across CDATA sections without changing its text.
            parts = text.split("]]>")
            for index, part in enumerate(parts):
                description.appendChild(document.createCDATASection(
                    (">" if index else "") + part + ("]]" if index < len(parts) - 1 else "")
                ))
        return document.toxml(encoding="utf-8")
    finally:
        document.unlink()
