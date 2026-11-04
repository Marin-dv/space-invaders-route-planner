import json
import math

def dist_point_line(line, point):
    (x, y) = point
    ((start_x, start_y), (end_x, end_y)) = line
    a = end_y - start_y
    b = end_x - start_x
    c = start_x * end_y - start_y * end_x
    numerateur = (a*x + b*y + c)
    denom = a*a + b*b
    return (x-a*numerateur/denom, y-b*numerateur/denom)


def point_in_cirlce(radius, center, point):
    (xp, yp) = point
    (xc, yc) = center
    return ( (xp-xc)*(xp-xc) + (yp-yc)*(yp-yc) <= radius*radius )

def midpoint_gps_coords(lat1, lon1, lat2, lon2):
        """
    Calculate the great-circle distance between two points 
    on the Earth's surface using their latitude and longitude in degrees.
    """
    # Mean radius of Earth in kilometers
    R = 6371.0
    
    # Convert degrees to radians
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    
    # Haversine core formula
    a = math.sin(delta_phi / 2)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2)**2
    c = 2 * math.asin(math.sqrt(a))
    
    # Compute the final distance
    distance = R * c
    return distance