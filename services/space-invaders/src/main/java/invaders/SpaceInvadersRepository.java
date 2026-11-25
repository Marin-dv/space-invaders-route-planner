package invaders;

import org.springframework.data.mongodb.core.geo.Sphere;
import org.springframework.data.mongodb.repository.MongoRepository;

import java.util.List;

public interface SpaceInvadersRepository extends MongoRepository<SpaceInvader, String> {
    public List<SpaceInvader> findByLocationWithin(Sphere sphere);
}
