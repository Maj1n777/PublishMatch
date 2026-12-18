package publishmatch;

import java.util.Map;
import java.util.Set;

/** null означает неизвестное свойство. Пустое множество означает известное отсутствие. */
public record Publisher(long id, String name, Set<Long> genres, Set<Long> platforms,
                        Set<Long> stages, Set<Long> formats, Boolean providesFunding,
                        Set<Long> services, Map<Long, Long> experience) {
    public Publisher {
        genres = copyKnown(genres);
        platforms = copyKnown(platforms);
        stages = copyKnown(stages);
        formats = copyKnown(formats);
        services = copyKnown(services);
        experience = experience == null ? Map.of() : Map.copyOf(experience);
    }

    private static Set<Long> copyKnown(Set<Long> values) {
        return values == null ? null : Set.copyOf(values);
    }
}
