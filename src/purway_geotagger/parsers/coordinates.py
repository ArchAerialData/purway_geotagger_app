"""Coordinate validation without mixing values from different location sources."""
from purway_geotagger.parsers.table_inputs import finite_number


def valid_coordinate_pair(latitude: object, longitude: object) -> tuple[float, float] | None:
    """Validate KMZ positions; both coordinate sources treat (0, 0) as unavailable."""
    lat, lon = finite_number(latitude), finite_number(longitude)
    if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
        return None
    if lat == 0 and lon == 0:
        return None
    return lat, lon
