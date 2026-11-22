package invaders;

import org.springframework.data.mongodb.repository.MongoRepository;

public interface SpaceInvadersRepository extends MongoRepository<SpaceInvader, String> {
}
