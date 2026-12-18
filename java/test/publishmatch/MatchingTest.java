package publishmatch;

import java.math.BigDecimal;
import java.math.BigInteger;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.LongStream;

public final class MatchingTest {
    private static final String[] RESULT_FIELDS = {"publisher_id", "status", "rejected",
            "missing", "scores", "total", "rank"};

    public static void main(String[] args) throws Exception {
        Path path = Path.of(args.length == 0 ? "tests/matching.tsv" : args[0]);
        boolean emit = args.length == 2 && args[1].equals("--emit");
        var lines = Files.readAllLines(path);
        String[] header = lines.getFirst().split("\t", -1);
        var scenarios = new LinkedHashMap<String, List<Map<String, String>>>();
        for (String line : lines.subList(1, lines.size())) {
            String[] fields = line.split("\t", -1);
            check(fields.length == header.length, "Неверное число столбцов в TSV");
            var row = new HashMap<String, String>();
            for (int i = 0; i < fields.length; i++) {
                row.put(header[i], fields[i]);
            }
            scenarios.computeIfAbsent(row.get("case"), ignored -> new ArrayList<>()).add(row);
        }
        check(scenarios.containsKey("control"), "Нет контрольного примера");
        var matcher = new PublisherMatcher();
        for (var entry : scenarios.entrySet()) {
            var rows = entry.getValue();
            var first = rows.getFirst();
            var project = new GameProject(entry.getKey(), id(first, "genre_id"), id(first, "platform_id"),
                    id(first, "stage_id"), id(first, "preferred_format_id"),
                    flag(first.get("needs_funding")), ids(first.get("required_services")));
            var catalog = rows.stream().map(MatchingTest::publisher).toList();
            var actual = new HashMap<Long, List<String>>();
            Weights weights;
            try {
                weights = new Weights(Arrays.stream(first.get("weights").split("\\|"))
                        .mapToInt(Integer::parseInt).toArray());
            } catch (IllegalArgumentException ex) {
                for (Publisher p : catalog) {
                    actual.put(p.id(), List.of(Long.toString(p.id()), "invalid", "-", "-", "-", "-", "-"));
                }
                verifyRows(entry.getKey(), rows, actual, emit);
                continue;
            }
            var result = matcher.match(project, catalog, weights);
            collect(actual, result.ranked(), "ranked");
            collect(actual, result.incomplete(), "incomplete");
            collect(actual, result.excluded(), "excluded");
            verifyRows(entry.getKey(), rows, actual, emit);
        }

        checkExactSorting(matcher);
        if (!emit) {
            System.out.printf("Java: %d TSV scenarios, %d rows, exact ordering and empty catalog OK%n",
                    scenarios.size(), lines.size() - 1);
        }
    }

    private static void verifyRows(String scenario, List<Map<String, String>> rows,
                                   Map<Long, List<String>> actual, boolean emit) {
        check(rows.size() == actual.size(), scenario + ": число результатов");
        for (var row : rows) {
            List<String> values = actual.get(id(row, "publisher_id"));
            check(values != null, scenario + ": издатель отсутствует в результате");
            if (emit) {
                System.out.println(scenario + "\t" + String.join("\t", values));
                continue;
            }
            var expected = Arrays.stream(RESULT_FIELDS).map(row::get).toList();
            var normalized = new ArrayList<>(expected);
            normalized.set(4, Arrays.stream(expected.get(4).split("\\|"))
                    .map(MatchingTest::normalizeNumber).collect(Collectors.joining("|")));
            normalized.set(5, normalizeNumber(expected.get(5)));
            check(normalized.equals(values), scenario + ": ожидалось " + normalized + ", получено " + values);
        }
    }

    private static void collect(Map<Long, List<String>> results, List<Evaluation> group, String status) {
        for (int i = 0; i < group.size(); i++) {
            Evaluation row = group.get(i);
            String scores = row.scores() == null ? "-" : Arrays.stream(CriterionKey.values())
                    .map(key -> row.scores().get(key) == null ? "?" : row.scores().get(key).toString())
                    .collect(Collectors.joining("|"));
            results.put(row.publisher().id(), List.of(Long.toString(row.publisher().id()), status,
                    joined(row.rejected()), joined(row.missing()), scores,
                    row.total() == null ? "-" : row.total().toString(),
                    status.equals("ranked") ? Integer.toString(i + 1) : "-"));
        }
    }

    private static String joined(List<String> values) {
        return values.isEmpty() ? "-" : String.join("|", values);
    }

    private static String normalizeNumber(String token) {
        if (token.equals("-") || token.equals("?")) {
            return token;
        }
        if (token.contains("/")) {
            String[] pair = token.split("/");
            return new Rational(new BigInteger(pair[0]), new BigInteger(pair[1])).toString();
        }
        BigDecimal value = new BigDecimal(token);
        return new Rational(value.unscaledValue(), BigInteger.TEN.pow(value.scale())).toString();
    }

    private static long id(Map<String, String> row, String key) {
        return Long.parseLong(row.get(key));
    }

    private static Boolean flag(String token) {
        return switch (token) {
            case "?" -> null;
            case "1" -> true;
            case "0" -> false;
            default -> throw new IllegalArgumentException("Недопустимый флаг " + token);
        };
    }

    private static Set<Long> ids(String token) {
        if (token.equals("?")) {
            return null;
        }
        var values = new HashSet<Long>();
        if (!token.equals("-")) {
            Arrays.stream(token.split("\\|")).map(Long::valueOf).forEach(values::add);
        }
        return values;
    }

    private static Publisher publisher(Map<String, String> row) {
        String games = row.get("games_in_genre");
        var experience = games.equals("?") ? Map.<Long, Long>of()
                : Map.of(id(row, "genre_id"), Long.valueOf(games));
        return new Publisher(id(row, "publisher_id"), row.get("publisher_id"), ids(row.get("genres")),
                ids(row.get("platforms")), ids(row.get("stages")), ids(row.get("formats")),
                flag(row.get("provides_funding")), ids(row.get("services")), experience);
    }

    private static void checkExactSorting(PublisherMatcher matcher) {
        Set<Long> services = LongStream.range(0, 1000).boxed().collect(Collectors.toSet());
        var project = new GameProject("Точная сортировка", 1, 2, 3, 4, true, services);
        List<Publisher> catalog = LongStream.of(3, 1, 2).mapToObj(id ->
                new Publisher(id, "", Set.of(1L), Set.of(2L), Set.of(3L), Set.of(4L), true,
                        id == 1 ? Set.<Long>of() : Set.of(1L), Map.of(1L, 1L))).toList();
        var weights = new Weights(99, 1, 0, 0, 0);
        var ranked = matcher.match(project, catalog, weights).ranked();
        check(ranked.stream().map(r -> r.publisher().id()).toList().equals(List.of(2L, 3L, 1L)),
                "Сортировка до округления");
        check(ranked.getFirst().total().equals(new Rational(99001, 1000)), "Точная дробь");
        check(MatchingDemo.decimal(ranked.getFirst().total()).equals("99,00")
                && MatchingDemo.decimal(new Rational(99005, 1000)).equals("99,00"), "Округление");
        check(matcher.match(project, List.of(), weights).ranked().isEmpty(), "Пустой каталог");
    }

    private static void check(boolean condition, String message) {
        if (!condition) {
            throw new AssertionError(message);
        }
    }
}
