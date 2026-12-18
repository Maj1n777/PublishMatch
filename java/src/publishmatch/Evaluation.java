package publishmatch;

import java.util.Collections;
import java.util.EnumMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

public record Evaluation(Publisher publisher, List<String> rejected, List<String> missing,
                         Map<CriterionKey, Rational> scores, Map<CriterionKey, Rational> contributions,
                         Rational total, Set<Long> matchedServices) {
    public Evaluation {
        rejected = List.copyOf(rejected);
        missing = List.copyOf(missing);
        scores = immutableScores(scores);
        contributions = immutableScores(contributions);
        matchedServices = matchedServices == null ? null : Set.copyOf(matchedServices);
    }

    private static Map<CriterionKey, Rational> immutableScores(Map<CriterionKey, Rational> values) {
        if (values == null) {
            return null;
        }
        var copy = new EnumMap<CriterionKey, Rational>(CriterionKey.class);
        copy.putAll(values);
        return Collections.unmodifiableMap(copy);
    }
}
