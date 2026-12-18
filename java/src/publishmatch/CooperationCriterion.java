package publishmatch;

public final class CooperationCriterion extends BinaryCriterion {
    @Override
    public CriterionKey key() {
        return CriterionKey.COOPERATION;
    }

    @Override
    protected Boolean matches(GameProject project, Publisher publisher) {
        return publisher.formats() == null ? null : publisher.formats().contains(project.preferredFormatId());
    }
}
