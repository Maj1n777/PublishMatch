package publishmatch;

import java.util.EnumMap;

public final class Weights {
    private final EnumMap<CriterionKey, Integer> percentages = new EnumMap<>(CriterionKey.class);

    public Weights(int... values) {
        CriterionKey[] keys = CriterionKey.values();
        if (values.length != keys.length) {
            throw new IllegalArgumentException("Для каждого критерия нужен один вес");
        }
        int sum = 0;
        for (int i = 0; i < keys.length; i++) {
            if (values[i] < 0 || values[i] > 100) {
                throw new IllegalArgumentException("Вес должен быть в диапазоне от 0 до 100");
            }
            percentages.put(keys[i], values[i]);
            sum += values[i];
        }
        if (sum != 100) {
            throw new IllegalArgumentException("Сумма весов должна быть равна 100%");
        }
    }

    public int percent(CriterionKey key) {
        return percentages.get(key);
    }

    public Rational contribution(CriterionKey key, Rational score) {
        if (score.compareTo(Rational.ZERO) < 0 || score.compareTo(Rational.HUNDRED) > 0) {
            throw new IllegalArgumentException("Оценка должна быть в диапазоне от 0 до 100");
        }
        return score.multiply(new Rational(percent(key), 100));
    }
}
