from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models


class Segment(models.Model):
    name = models.CharField("Название подразделения", max_length=100, unique=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class Criterion(models.Model):
    class Metric(models.TextChoices):
        DAYS = "days", "Срок закрытия, дни"
        COST = "cost", "Стоимость найма, ₽"
        ACCEPTANCE = "acceptance", "Принятие офферов, %"
        RETENTION = "retention", "Удержание через 90 дней, %"
        CONVERSION = "conversion", "Конверсия в найм, %"
        HIRES = "hires", "Наймы, чел."

    class Direction(models.TextChoices):
        HIGHER = "higher", "Чем больше, тем лучше"
        LOWER = "lower", "Чем меньше, тем лучше"

    name = models.CharField("Название", max_length=120)
    parent = models.ForeignKey(
        "self", verbose_name="Группа", on_delete=models.PROTECT,
        related_name="children", null=True, blank=True,
    )
    points = models.PositiveSmallIntegerField(
        "Баллы важности", default=10,
        validators=[MinValueValidator(1), MaxValueValidator(1000)],
        help_text="От 1 до 1000. Доля рассчитывается среди элементов одного уровня.",
    )
    metric = models.CharField("Показатель", max_length=16, choices=Metric.choices, blank=True)
    direction = models.CharField("Направление", max_length=8, choices=Direction.choices, blank=True)
    target = models.DecimalField(
        "Целевое значение", max_digits=12, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0.01)],
    )
    recommendation = models.TextField(
        "Предложение по улучшению", max_length=700, blank=True,
    )

    class Meta:
        ordering = ["pk"]

    def __str__(self):
        return self.name

    def clean(self):
        details = ("metric", "direction", "target", "recommendation")
        if self.parent_id:
            if self.parent_id == self.pk or self.parent.parent_id:
                raise ValidationError({"parent": "Выберите группу верхнего уровня."})
            if self.pk and self.children.exists():
                raise ValidationError({"parent": "Сначала перенесите критерии из этой группы."})
            errors = {
                field: "Заполните поле для критерия."
                for field in ("metric", "direction", "target") if not getattr(self, field)
            }
            if self.metric in {"acceptance", "retention", "conversion"} and self.target and self.target > 100:
                errors["target"] = "Цель для показателя в процентах не может превышать 100."
            if errors:
                raise ValidationError(errors)
        elif any(getattr(self, field) for field in details):
            raise ValidationError("Для группы заполните только название и баллы важности.")


class Observation(models.Model):
    segment = models.ForeignKey(Segment, verbose_name="Подразделение", on_delete=models.PROTECT)
    month = models.DateField("Месяц")
    applications = models.PositiveIntegerField("Отклики")
    interviews = models.PositiveIntegerField("Собеседования")
    offers = models.PositiveIntegerField("Выданные офферы")
    accepted = models.PositiveIntegerField("Принятые офферы")
    hires = models.PositiveIntegerField("Выходы на работу")
    days = models.DecimalField(
        "Средний срок закрытия, дни", max_digits=7, decimal_places=1,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )
    spend = models.DecimalField(
        "Расходы на подбор, ₽", max_digits=14, decimal_places=2,
        null=True, blank=True, validators=[MinValueValidator(0)],
    )
    retention = models.DecimalField(
        "Удержание через 90 дней, %", max_digits=5, decimal_places=1,
        null=True, blank=True, validators=[MinValueValidator(0), MaxValueValidator(100)],
    )

    class Meta:
        ordering = ["-month", "segment__name"]
        constraints = [
            models.UniqueConstraint(fields=["segment", "month"], name="unique_segment_month"),
        ]

    def clean(self):
        if self.month:
            self.month = self.month.replace(day=1)
        stages = ("applications", "interviews", "offers", "accepted", "hires")
        errors = {}
        for previous, current in zip(stages, stages[1:]):
            before, after = getattr(self, previous), getattr(self, current)
            if before is not None and after is not None and after > before:
                errors[current] = "Число не должно превышать значение предыдущего этапа."
        if errors:
            raise ValidationError(errors)
