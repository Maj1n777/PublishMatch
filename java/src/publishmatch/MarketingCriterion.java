package publishmatch;

import java.util.HashSet;
import java.util.Set;

public final class MarketingCriterion implements Criterion {
    @Override
    public CriterionKey key() {
        return CriterionKey.MARKETING;
    }

    static Set<Long> matchedServices(GameProject project, Publisher publisher) {
        Set<Long> required = project.services();
        Set<Long> offered = publisher.services();
        if (required.isEmpty() || offered == null) {
            return null;
        }
        boolean fewerRequired = required.size() <= offered.size();
        var matches = new HashSet<>(fewerRequired ? required : offered);
        matches.retainAll(fewerRequired ? offered : required);
        return matches;
    }

    @Override
    public Rational score(GameProject project, Publisher publisher) {
        if (project.services().isEmpty()) {
            return Rational.HUNDRED;
        }
        Set<Long> matches = matchedServices(project, publisher);
        return matches == null ? null : new Rational(100L * matches.size(), project.services().size());
    }
}
