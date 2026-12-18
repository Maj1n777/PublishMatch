package publishmatch;

public final class ExperienceCriterion implements Criterion {
    @Override
    public CriterionKey key() {
        return CriterionKey.EXPERIENCE;
    }

    @Override
    public Rational score(GameProject project, Publisher publisher) {
        Long games = publisher.experience().get(project.genreId());
        if (games == null) {
            return null;
        }
        if (games < 0) {
            throw new IllegalArgumentException("Количество игр не может быть отрицательным");
        }
        if (games == 0) {
            return Rational.ZERO;
        }
        return games == 1 ? new Rational(50, 1) : Rational.HUNDRED;
    }
}
