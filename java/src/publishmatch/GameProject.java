package publishmatch;

import java.util.Set;

public record GameProject(String title, long genreId, long platformId, long stageId,
                          long preferredFormatId, boolean needsFunding, Set<Long> services) {
    public GameProject {
        services = Set.copyOf(services);
    }
}
