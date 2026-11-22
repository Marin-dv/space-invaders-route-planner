package invaders;

public class SpaceInvader {
    private String id;
    private String city;
    private String status;
    private String hint;
    private double lat;
    private double lon;
    private long points;

    public SpaceInvader(String id, String city, String status, String hint, double lat, double lon, long points) {
        this.id = id;
        this.city = city;
        this.status = status;
        this.hint = hint;
        this.lat = lat;
        this.lon = lon;
        this.points = points;
    }


    public String getId() {
        return id;
    }

    public String getCity() {
        return city;
    }

    public String getStatus() {
        return status;
    }

    public String getHint() {
        return hint;
    }

    public double getLat() {
        return lat;
    }

    public double getLon() {
        return lon;
    }

    public long getPoints() {
        return points;
    }
}
