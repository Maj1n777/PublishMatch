package publishmatch;

public final class GenreCriterion extends BinaryCriterion {
    @Override
    public CriterionKey key() {
        return CriterionKey.GENRE;
    }

    @Override
    protected Boolean matches(GameProject project, Publisher publisher) {
        return publisher.genres() == null ? null : publisher.genres().contains(project.genreId());
    }
}
