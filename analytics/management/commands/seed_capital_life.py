from calendar import monthrange
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
from random import Random

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from analytics.models import Criterion, Observation, Segment

from ..demo_criteria import create_demo_criteria


@dataclass(frozen=True)
class HiringProfile:
    name: str
    hires: tuple[int, int]
    days: tuple[int, int]
    monthly_cost: int
    cost_per_hire: int
    interview_rate: float
    offer_rate: float
    acceptance_rate: float
    retention_rate: float
    start_rate: float = 0.90


# Параметры учебного сценария для Москвы, без использования данных работодателя.
PROFILES = (
    HiringProfile("ДМС", (2, 5), (30, 43), 35000, 64000, .28, .23, .79, .91),
    HiringProfile("Партнёрские продажи", (4, 9), (31, 46), 65000, 59000, .29, .22, .78, .86),
    HiringProfile("Маркетинг", (1, 3), (32, 49), 28000, 66000, .23, .22, .81, .92),
    HiringProfile("Документооборот", (2, 5), (21, 32), 24000, 35000, .27, .25, .86, .90),
    HiringProfile("Кадры", (1, 3), (25, 38), 18000, 43000, .31, .23, .85, .93),
    HiringProfile("ИТ", (2, 5), (45, 62), 65000, 96000, .25, .19, .72, .93),
    HiringProfile("АХО", (1, 3), (18, 31), 14000, 32500, .34, .30, .88, .90),
    HiringProfile("Колл-центр", (10, 22), (16, 26), 75000, 25500, .27, .31, .82, .77, .81),
    HiringProfile("Прямые продажи", (5, 13), (23, 36), 58000, 39500, .27, .24, .79, .83, .85),
    HiringProfile("Сопровождение договоров", (2, 6), (24, 38), 32000, 45200, .29, .24, .84, .91),
    HiringProfile("Страховые выплаты", (1, 4), (30, 45), 25000, 54000, .31, .22, .82, .92),
    HiringProfile("Финансы и актуарные расчёты", (0, 2), (44, 63), 30000, 105000, .29, .19, .77, .94),
    HiringProfile("Юридическое сопровождение", (0, 2), (34, 53), 23000, 69000, .25, .21, .83, .94),
)

# Последний закрытый месяц демонстрационного периода.
OBSERVED_THROUGH = date(2026, 10, 31)
MONTHLY_DEMAND = (.62, .84, 1.00, 1.03, .87, .98, .95, 1.07, 1.23, 1.11)


def previous_stage(rng, count, rate):
    return round(count / min(rate * rng.uniform(.88, 1.12), 1))


def observation_for(rng, segment, profile, month, demand, month_end):
    hires = round(rng.randint(*profile.hires) * demand)
    accepted = previous_stage(rng, hires, profile.start_rate)
    if hires == 0:
        accepted = rng.choice((0, 0, 1))
    offers = max(previous_stage(rng, accepted, profile.acceptance_rate), rng.randint(1, 2))
    interviews = previous_stage(rng, offers, profile.offer_rate)
    applications = previous_stage(rng, interviews, profile.interview_rate)
    days = Decimal(f"{rng.uniform(*profile.days):.1f}") if hires else None
    planned_spend = profile.monthly_cost + profile.cost_per_hire * hires
    spend = round(planned_spend * rng.uniform(.86, 1.16) / 100) * 100

    retention = None
    if hires and month_end + timedelta(days=90) <= OBSERVED_THROUGH:
        retained = sum(rng.random() < profile.retention_rate for _ in range(hires))
        retention = Decimal(f"{100 * retained / hires:.1f}")

    return Observation(
        segment=segment, month=month, hires=hires, accepted=accepted, offers=offers,
        interviews=interviews, applications=applications, days=days,
        spend=spend, retention=retention,
    )


class Command(BaseCommand):
    help = "Загружает учебную выборку по подбору в московском офисе страховой компании."

    @transaction.atomic
    def handle(self, *args, **options):
        default_path = settings.BASE_DIR / "db.sqlite3"
        selected_path = Path(settings.DATABASES["default"]["NAME"])
        if selected_path.resolve() == default_path.resolve():
            raise CommandError("Укажите отдельный файл SQLite через переменную HR_DATABASE.")
        if Segment.objects.exists() or Criterion.objects.exists():
            raise CommandError("Выбранная база уже содержит записи. Укажите новый файл SQLite.")

        create_demo_criteria(days_target=35, cost_target=65000)
        rng = Random(202610)
        observations = []
        for profile in PROFILES:
            segment = Segment.objects.create(name=profile.name)
            for month_number, demand in enumerate(MONTHLY_DEMAND, start=1):
                month = date(OBSERVED_THROUGH.year, month_number, 1)
                month_end = month.replace(day=monthrange(month.year, month.month)[1])
                record = observation_for(rng, segment, profile, month, demand, month_end)
                # Ограничения на уникальность обеспечиваются самой БД при вставке.
                record.full_clean(validate_unique=False, validate_constraints=False)
                observations.append(record)
        Observation.objects.bulk_create(observations)
        self.stdout.write(self.style.SUCCESS(
            f"Загружены синтетические данные: {len(PROFILES)} подразделений, "
            f"{len(observations)} записей мониторинга."
        ))
