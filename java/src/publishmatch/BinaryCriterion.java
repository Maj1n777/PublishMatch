package publishmatch;

public abstract class BinaryCriterion implements Criterion {
    protected abstract Boolean matches(GameProject project, Publisher publisher);

    @Override
    public final Rational score(GameProject project, Publisher publisher) {
        Boolean match = matches(project, publisher);
        if (match == null) {
            return null;
        }
        return match ? Rational.HUNDRED : Rational.ZERO;
    }
}
