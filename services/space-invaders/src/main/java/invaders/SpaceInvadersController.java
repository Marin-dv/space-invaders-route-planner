package invaders;

import org.springframework.core.io.ClassPathResource;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import tools.jackson.databind.json.JsonMapper;

import java.io.IOException;
import java.io.InputStream;
import java.util.Arrays;
import java.util.List;

@RestController
@RequestMapping("/invaders")
public class SpaceInvadersController {
    private final SpaceInvadersRepository repository;

    public SpaceInvadersController(SpaceInvadersRepository repository, JsonMapper jsonMapper) throws IOException {
        this.repository = repository;

        if (repository.count() == 0) {
            try (InputStream in = new ClassPathResource("paris_space_invaders.json").getInputStream()) {
                RawInvader[] raw = jsonMapper.readValue(in, RawInvader[].class);
                repository.saveAll(Arrays.stream(raw).map(RawInvader::toSpaceInvader).toList());
            }
        }
    }

    @GetMapping
    public List<SpaceInvader> getAll() {
        return repository.findAll();
    }

    @GetMapping("/{id}")
    public ResponseEntity<SpaceInvader> getById(@PathVariable String id) {
        return repository.findById(id)
                .map(ResponseEntity::ok)
                .orElse(ResponseEntity.notFound().build());
    }
}
