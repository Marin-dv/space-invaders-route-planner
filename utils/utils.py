import json
import math

R = 6371000  # Earth radius in metres

def _angular_dist(lat1, lon1, lat2, lon2):
    """Haversine angular distance in radians."""
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))

def _bearing(lat1, lon1, lat2, lon2):
    dlon = lon2 - lon1
    y = math.sin(dlon) * math.cos(lat2)
    x = math.cos(lat1)*math.sin(lat2) - math.sin(lat1)*math.cos(lat2)*math.cos(dlon)
    return math.atan2(y, x)

def dist_point_line(A, B, P, segment=True):
    """
    Distance in metres from P to the line through A and B (all (lat, lon) in degrees).
    If segment=True, the distance is to the segment A-B (clamped to its endpoints).
    """
    lat1, lon1, lat2, lon2, lat3, lon3 = map(math.radians, (*A, *B, *P))

    d13 = _angular_dist(lat1, lon1, lat3, lon3)   # A -> P
    d12 = _angular_dist(lat1, lon1, lat2, lon2)   # A -> B
    th13 = _bearing(lat1, lon1, lat3, lon3)       # bearing A -> P
    th12 = _bearing(lat1, lon1, lat2, lon2)       # bearing A -> B

    # cross-track: perpendicular distance to the great circle through A and B
    dxt = math.asin(math.sin(d13) * math.sin(th13 - th12))

    if segment:
        # along-track: how far along A->B the perpendicular foot lies
        dat = math.atan2(math.sin(d13) * math.cos(th13 - th12), math.cos(d13))
        if dat < 0:
            return R * d13  # nearest point is A
        if dat > d12:
            return R * _angular_dist(lat2, lon2, lat3, lon3)  # nearest point is B

    return R * abs(dxt)


def distance_m(p1, p2):
    """
    Great-circle distance in metres between two GPS points.
    p1, p2: (lat, lon) in degrees
    """
    lat1, lon1, lat2, lon2 = map(math.radians, (*p1, *p2))
    dlat, dlon = lat2 - lat1, lon2 - lon1
    a = math.sin(dlat/2)**2 + math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return 2 * R * math.asin(math.sqrt(a))


def midpoint_gps_coords(p1, p2):
    """
    Midpoint along the great circle between two GPS points.
    p1, p2: (lat, lon) in degrees
    Returns (lat, lon) in degrees.
    """
    def to_vec(lat, lon):
        la, lo = math.radians(float(lat)), math.radians(float(lon))
        return (math.cos(la)*math.cos(lo), math.cos(la)*math.sin(lo), math.sin(la))

    x1, y1, z1 = to_vec(*p1)
    x2, y2, z2 = to_vec(*p2)

    x, y, z = x1 + x2, y1 + y2, z1 + z2
    norm = math.sqrt(x*x + y*y + z*z)
    if norm == 0:
        raise ValueError("Points are antipodal; the midpoint is undefined")
    x, y, z = x/norm, y/norm, z/norm

    lat = math.degrees(math.asin(z))
    lon = math.degrees(math.atan2(y, x))
    return (lat, lon)

