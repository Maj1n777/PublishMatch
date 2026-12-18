package publishmatch;

public interface Criterion {
    CriterionKey key();

    /** Возвращает точный балл либо null при недостатке сведений. */
    Rational score(GameProject project, Publisher publisher);
}
