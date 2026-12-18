package publishmatch;

import java.io.PrintWriter;
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Map;
import java.util.Set;

public final class MatchingDemo {
    private static final Map<String, String> LABELS = Map.of(
            "genre", "Жанровая специализация", "marketing", "Маркетинговая поддержка",
            "cooperation", "Формат сотрудничества", "funding", "Финансирование",
            "experience", "Опыт издания", "platforms", "Целевая платформа",
            "stages", "Стадия разработки");

    private MatchingDemo() {}

    public static void main(String[] args) {
        var output = new PrintWriter(System.out, true, StandardCharsets.UTF_8);
        var project = new GameProject("Почта туманных островов (учебный сценарий)",
                1, 2, 3, 4, true, Set.of(1L, 2L, 3L, 4L));
        var weights = new Weights(30, 25, 20, 15, 10);
        var publishers = List.of(
                new Publisher(11, "Маяк Семи Морей", Set.of(1L, 3L), Set.of(2L), Set.of(3L),
                        Set.of(4L), true, Set.of(1L, 2L, 3L, 5L), Map.of(1L, 1L)),
                new Publisher(12, "Перо Грифона", Set.of(1L), Set.of(2L), Set.of(3L),
                        Set.of(4L), true, Set.of(1L, 2L), Map.of(1L, 0L)),
                new Publisher(13, "Кубик Севера", Set.of(1L), Set.of(1L), Set.of(2L),
                        Set.of(4L), false, Set.of(), Map.of()),
                new Publisher(14, "Лисья Орбита", Set.of(1L), Set.of(2L), Set.of(3L),
                        Set.of(4L), true, Set.of(1L), Map.of()));
        var result = new PublisherMatcher().match(project, publishers, weights);
        output.println("Проект — " + project.title());
        output.println("Вымышленные данные. Веса критериев");
        for (CriterionKey key : CriterionKey.values()) {
            output.printf("  %s — %d%%%n", LABELS.get(key.key()), weights.percent(key));
        }
        output.println("\nРейтинг издателей");
        int rank = 0;
        for (Evaluation row : result.ranked()) {
            output.printf("%d. %s — %s%%%n", ++rank, row.publisher().name(), decimal(row.total()));
            printScores(output, row);
        }
        output.println("\nНедостаточно данных");
        for (Evaluation row : result.incomplete()) {
            output.printf("%s — %s%n", row.publisher().name(), reasons(row.missing()));
            printScores(output, row);
        }
        output.println("\nИсключены из подбора");
        for (Evaluation row : result.excluded()) {
            output.printf("%s — несовпадение по условиям: %s%n", row.publisher().name(), reasons(row.rejected()));
            if (!row.missing().isEmpty()) {
                output.println("  Нет данных — " + reasons(row.missing()));
            }
        }
    }

    private static String reasons(List<String> keys) {
        return String.join(", ", keys.stream().map(LABELS::get).toList());
    }

    private static void printScores(PrintWriter output, Evaluation row) {
        if (row.scores() == null) {
            return;
        }
        for (CriterionKey key : CriterionKey.values()) {
            Rational score = row.scores().get(key);
            output.printf("  %s — %s%n", LABELS.get(key.key()),
                    score == null ? "нет данных" : decimal(score) + " / 100");
        }
    }

    static String decimal(Rational value) {
        return new BigDecimal(value.numerator()).divide(new BigDecimal(value.denominator()),
                2, RoundingMode.HALF_EVEN).toPlainString().replace('.', ',');
    }
}
