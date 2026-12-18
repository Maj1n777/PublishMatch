package publishmatch;

import java.util.Locale;

/** Порядок значений совпадает с CRITERIA в matching.py и векторами TSV. */
public enum CriterionKey {
    GENRE, MARKETING, COOPERATION, FUNDING, EXPERIENCE;

    public String key() {
        return name().toLowerCase(Locale.ROOT);
    }
}
