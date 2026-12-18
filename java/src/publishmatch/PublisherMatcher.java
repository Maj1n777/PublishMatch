package publishmatch;

import java.util.ArrayList;
import java.util.Comparator;
import java.util.EnumMap;
import java.util.List;
import java.util.Set;

public final class PublisherMatcher {
    private final List<Criterion> criteria = List.of(new GenreCriterion(), new MarketingCriterion(),
            new CooperationCriterion(), new FundingCriterion(), new ExperienceCriterion());

    public MatchResult match(GameProject project, List<Publisher> publishers, Weights weights) {
        var ranked = new ArrayList<Evaluation>();
        var incomplete = new ArrayList<Evaluation>();
        var excluded = new ArrayList<Evaluation>();
        for (Publisher publisher : publishers) {
            Evaluation row = evaluate(project, publisher, weights);
            if (!row.rejected().isEmpty()) {
                excluded.add(row);
            } else if (row.total() == null) {
                incomplete.add(row);
            } else {
                ranked.add(row);
            }
        }
        ranked.sort(Comparator.comparing(Evaluation::total).reversed()
                .thenComparingLong(row -> row.publisher().id()));
        return new MatchResult(ranked, incomplete, excluded);
    }

    private Evaluation evaluate(GameProject project, Publisher publisher, Weights weights) {
        var rejected = new ArrayList<String>();
        var missing = new ArrayList<String>();
        checkSupport("platforms", project.platformId(), publisher.platforms(), rejected, missing);
        checkSupport("stages", project.stageId(), publisher.stages(), rejected, missing);
        if (!rejected.isEmpty() || !missing.isEmpty()) {
            return new Evaluation(publisher, rejected, missing, null, null, null, null);
        }

        var scores = new EnumMap<CriterionKey, Rational>(CriterionKey.class);
        var parts = new EnumMap<CriterionKey, Rational>(CriterionKey.class);
        Rational total = Rational.ZERO;
        boolean complete = true;
        for (Criterion criterion : criteria) {
            CriterionKey key = criterion.key();
            Rational score = criterion.score(project, publisher);
            scores.put(key, score);
            if (score == null) {
                missing.add(key.key());
                parts.put(key, null);
                complete &= weights.percent(key) == 0;
            } else {
                Rational contribution = weights.contribution(key, score);
                parts.put(key, contribution);
                total = total.add(contribution);
            }
        }
        return new Evaluation(publisher, rejected, missing, scores, parts, complete ? total : null,
                MarketingCriterion.matchedServices(project, publisher));
    }

    private static void checkSupport(String key, long target, Set<Long> supported,
                                     List<String> rejected, List<String> missing) {
        if (supported == null) {
            missing.add(key);
        } else if (!supported.contains(target)) {
            rejected.add(key);
        }
    }
}
