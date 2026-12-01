package invaders;

import org.springframework.data.mongodb.core.geo.GeoJsonPoint;
import org.springframework.data.mongodb.core.index.GeoSpatialIndexType;
import org.springframework.data.mongodb.core.index.GeoSpatialIndexed;

public record SpaceInvader(
        String id, String city, String status, String hint,
        double lat, double lon, long points,
        @GeoSpatialIndexed(type = GeoSpatialIndexType.GEO_2DSPHERE) GeoJsonPoint location) {

    public SpaceInvader(String id, String city, String status, String hint,
                        double lat, double lon, long points) {
        this(id, city, status, hint, lat, lon, points, new GeoJsonPoint(lon, lat));
    }
}
