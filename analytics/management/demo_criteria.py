from analytics.models import Criterion


def create_demo_criteria(*, days_target, cost_target):
    speed = Criterion.objects.create(name="Скорость и затраты", points=50)
    quality = Criterion.objects.create(name="Качество найма", points=35)
    funnel = Criterion.objects.create(name="Результативность воронки", points=15)
    for group, metric, name, points, direction, target in [
        (speed, "days", "Срок закрытия вакансии", 65, "lower", days_target),
        (speed, "cost", "Стоимость найма", 35, "lower", cost_target),
        (quality, "acceptance", "Доля принятых офферов", 60, "higher", 80),
        (quality, "retention", "Удержание через 90 дней", 40, "higher", 90),
        (funnel, "conversion", "Конверсия отклика в найм", 100, "higher", 5),
    ]:
        Criterion.objects.create(
            parent=group, metric=metric, name=name, points=points,
            direction=direction, target=target,
        )
