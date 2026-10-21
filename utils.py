import json

def dist_point_line(line, point):
    (x, y) = point
    ((start_x, start_y), (end_x, end_y)) = line
    a = end_y - start_y
    b = end_x - start_x
    c = start_x * end_y - start_y * end_x
    numerateur = (a*x + b*y + c)
    denom = a*a + b*b
    return (x-a*numerateur/denom, y-b*numerateur/denom)


def points_in_cirlce(radius, center, point):
    (xp, yp) = point
    (xc, yc) = center
    return ( (xp-xc)*(xp-xc) + (yp-yc)*(yp-yc) <= radius*radius )
