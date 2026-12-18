package publishmatch;

import java.util.List;

public record MatchResult(List<Evaluation> ranked, List<Evaluation> incomplete,
                          List<Evaluation> excluded) {
    public MatchResult {
        ranked = List.copyOf(ranked);
        incomplete = List.copyOf(incomplete);
        excluded = List.copyOf(excluded);
    }
}
