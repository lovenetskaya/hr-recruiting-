from datetime import date

from django.core.management.base import BaseCommand
from django.db import transaction

from analytics.models import Criterion, Observation, Segment

from ..demo_criteria import create_demo_criteria


class Command(BaseCommand):
    help = "Заполняет пустую базу демонстрационными данными."

    @transaction.atomic
    def handle(self, *args, **options):
        if Segment.objects.exists() or Criterion.objects.exists():
            self.stdout.write("База уже содержит данные. Демонстрационный набор пропущен.")
            return

        it = Segment.objects.create(name="ИТ и разработка")
        sales = Segment.objects.create(name="Продажи")
        create_demo_criteria(days_target=25, cost_target=24000)

        for segment, rows in (
            (it, [
                (6, 260, 85, 22, 13, 10, 45, 340000, 86),
                (7, 281, 92, 24, 16, 12, 40, 366000, 88),
                (8, 307, 109, 27, 19, 15, 35, 405000, 90),
                (9, 334, 114, 29, 21, 15, 38, 420000, 89),
                (10, 348, 127, 28, 21, 15, 33, 402000, 92),
                (11, 386, 142, 30, 23, 18, 31.5, 491400, 92),
            ]),
            (sales, [
                (9, 212, 84, 22, 18, 13, 28, 270000, 84),
                (10, 234, 92, 26, 22, 17, 26, 300000, 86),
                (11, 251, 101, 31, 25, 20, 23, 360000, 88),
            ]),
        ):
            for month, applications, interviews, offers, accepted, hires, days, spend, retention in rows:
                Observation.objects.create(
                    segment=segment, month=date(2026, month, 1),
                    applications=applications, interviews=interviews, offers=offers,
                    accepted=accepted, hires=hires, days=days, spend=spend, retention=retention,
                )
        self.stdout.write(self.style.SUCCESS("Демонстрационные данные загружены."))
