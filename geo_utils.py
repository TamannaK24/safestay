import json
import math

#check if a point is inside a polygon
def point_in_polygon(lon, lat, polygon):
    inside = False
    j = len(polygon) - 1

    for i in range(len(polygon)):
        xi, yi = polygon[i][:2]
        xj, yj = polygon[j][:2]

        if (yi > lat) != (yj > lat):
            intersection = (
                (xj - xi) * (lat - yi)
                / (yj - yi) + xi
            )

            if lon < intersection:
                inside = not inside

        j = i

    return inside


#load chicago community boundaries
def load_boundaries():
    with open(
        "data/chicago_boundaries.geojson",
        encoding="utf-8"
    ) as f:
        data = json.load(f)

    boundaries = []

    for feature in data["features"]:
        properties = feature["properties"]
        geometry = feature["geometry"]

        if geometry["type"] == "Polygon":
            polygons = [geometry["coordinates"]]

        elif geometry["type"] == "MultiPolygon":
            polygons = geometry["coordinates"]

        else:
            continue

        for polygon in polygons:
            outer = polygon[0]

            xs = [p[0] for p in outer]
            ys = [p[1] for p in outer]

            boundaries.append({
                "area": int(properties["area_numbe"]),
                "name": properties["community"].title(),
                "polygon": polygon,
                "bbox": (
                    min(xs), min(ys),
                    max(xs), max(ys)
                )
            })

    return boundaries


#find the community area containing a point
def find_area(lon, lat, boundaries):
    if lon is None or lat is None:
        return None

    for area in boundaries:
        xmin, ymin, xmax, ymax = area["bbox"]

        #skip polygons that are too far away
        if not (xmin <= lon <= xmax):
            continue

        if not (ymin <= lat <= ymax):
            continue

        polygon = area["polygon"]

        if point_in_polygon(lon, lat, polygon[0]):

            #exclude holes inside polygons
            if not any(
                point_in_polygon(lon, lat, hole)
                for hole in polygon[1:]
            ):
                return area["area"]

    return None


#calculate distance between coordinates in km
def haversine(lat1, lon1, lat2, lon2):
    radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians,
        [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1)
        * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    a = min(1, max(0, a))

    return 2 * radius * math.asin(math.sqrt(a))