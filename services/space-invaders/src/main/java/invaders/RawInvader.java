package invaders;

public record RawInvader(String city, String id, String status, String hint, String lat, String lng, String points) {
    SpaceInvader toSpaceInvader() {
        return new SpaceInvader(id, city, status, hint, toDouble(lat), toDouble(lng), toLong(points));
    }

    private static double toDouble(String s) {
        return (s == null || s.isBlank()) ? 0 : Double.parseDouble(s.replace(',', '.'));
    }

    private static long toLong(String s) {
        return (s == null || s.isBlank()) ? 0 : Long.parseLong(s.trim());
    }
}
