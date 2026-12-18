package publishmatch;

public final class FundingCriterion extends BinaryCriterion {
    @Override
    public CriterionKey key() {
        return CriterionKey.FUNDING;
    }

    @Override
    protected Boolean matches(GameProject project, Publisher publisher) {
        if (!project.needsFunding()) {
            return true;
        }
        return publisher.providesFunding();
    }
}
