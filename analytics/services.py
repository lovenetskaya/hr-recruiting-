from collections import defaultdict

from .models import Criterion

DEFAULT_RECOMMENDATIONS = {
    "days": "Сравните длительность этапов. Установите срок обратной связи и заранее резервируйте окна для интервью.",
    "cost": "Сравните стоимость найма по каналам. Перенесите часть бюджета на каналы с устойчивой конверсией.",
    "acceptance": "Фиксируйте причины отказов от офферов и сверяйте ожидания кандидатов по условиям до финального интервью.",
    "retention": "Разберите причины ранних уходов и добавьте контрольные встречи с новичками в первые 30 и 90 дней.",
    "conversion": "Проверьте требования в вакансиях и разберите причины отсева на каждом этапе воронки.",
    "hires": "Уточните приоритеты вакансий и проверьте, хватает ли рекрутеров на этапах с наибольшим отставанием.",
}

MONTHS = (
    "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
)


def percent(numerator, denominator):
    return float(numerator / denominator * 100) if denominator else None


def metrics(observation):
    if observation is None:
        return {}
    return {
        "days": float(observation.days) if observation.days is not None else None,
        "cost": float(observation.spend / observation.hires)
        if observation.spend is not None and observation.hires else None,
        "acceptance": percent(observation.accepted, observation.offers),
        "retention": float(observation.retention) if observation.retention is not None else None,
        "conversion": percent(observation.hires, observation.applications),
        "hires": observation.hires,
    }


def hierarchy():
    by_parent = defaultdict(list)
    for criterion in Criterion.objects.all():
        by_parent[criterion.parent_id].append(criterion)
    groups = by_parent[None]
    group_total = sum(group.points for group in groups)
    result = []
    for group in groups:
        group_weight = group.points / group_total
        children = by_parent[group.pk]
        child_total = sum(child.points for child in children)
        result.append({
            "criterion": group,
            "weight": group_weight,
            "weight_pct": group_weight * 100,
            "children": [
                {"criterion": child, "local_pct": child.points / child_total * 100,
                 "weight": group_weight * child.points / child_total,
                 "weight_pct": group_weight * child.points / child_total * 100}
                for child in children
            ],
        })
    return result


def attainment(actual, target, direction):
    if actual is None:
        return None
    if direction == Criterion.Direction.HIGHER:
        return min(actual / target, 1)
    return min(target / actual, 1) if actual else 1


def assess(tree, values):
    rows = []
    covered = earned = 0.0
    for group in tree:
        for item in group["children"]:
            criterion = item["criterion"]
            actual = values.get(criterion.metric)
            score = attainment(actual, float(criterion.target), criterion.direction)
            if score is not None:
                covered += item["weight"]
                earned += score * item["weight"]
            rows.append({
                **item, "actual": actual,
                "score": score * 100 if score is not None else None,
                "loss": (1 - score) * item["weight"] * 100 if score is not None else 0,
                "recommendation": criterion.recommendation or DEFAULT_RECOMMENDATIONS[criterion.metric],
            })
    return {
        "score": earned / covered * 100 if covered else None,
        "coverage": covered * 100,
        "rows": rows,
        "weaknesses": sorted(
            (row for row in rows if row["loss"] > 0), key=lambda row: -row["loss"],
        ),
    }


def funnel(observation):
    stages = [
        ("Отклики", observation.applications), ("Собеседования", observation.interviews),
        ("Офферы", observation.offers), ("Принятые офферы", observation.accepted),
        ("Наймы", observation.hires),
    ]
    return [
        {"name": name, "count": count, "width": percent(count, observation.applications) or 0,
         "transition": percent(count, stages[index - 1][1]) if index else None}
        for index, (name, count) in enumerate(stages)
    ]
