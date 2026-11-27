from datetime import date
from io import StringIO

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from .models import Criterion, Observation, Segment
from .services import assess, hierarchy, metrics


class RecruitingWorkflowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_demo", stdout=StringIO())
        cls.it = Segment.objects.get(name="ИТ и разработка")
        cls.sales = Segment.objects.get(name="Продажи")

    def test_dashboard_filters_and_recomputes_score(self):
        response = self.client.get(reverse("dashboard"), {"segment": self.it.pk, "month": "2026-10"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.context["current"].month, date(2026, 10, 1))
        self.assertEqual(len(response.context["chart"]), 5)
        self.assertEqual(response.context["funnel"][-1]["count"], 15)
        report = response.context["report"]
        self.assertAlmostEqual(report["coverage"], 100)
        self.assertEqual(report["weaknesses"][0]["criterion"].metric, "days")

        sales = self.client.get(reverse("dashboard"), {"segment": self.sales.pk})
        self.assertEqual(sales.context["current"].segment, self.sales)
        self.assertEqual(sales.context["current"].hires, 20)
        self.assertGreater(sales.context["report"]["score"], report["score"])

    def test_missing_metric_reduces_coverage_without_scoring_zero(self):
        record = Observation.objects.get(segment=self.it, month=date(2026, 11, 1))
        record.days = None
        tree = hierarchy()
        report = assess(tree, metrics(record))
        self.assertAlmostEqual(report["coverage"], 67.5)
        self.assertNotIn("days", [item["criterion"].metric for item in report["weaknesses"]])
        self.assertIsNone(assess(tree, {})["score"])

    def test_weights_change_through_edit_form(self):
        criterion = Criterion.objects.get(metric="days")
        edit_url = reverse("criterion_edit", args=[criterion.pk])
        page = self.client.get(edit_url)
        self.assertEqual(page.context["form"]["parent"].value(), criterion.parent_id)
        response = self.client.post(edit_url, {
            "parent": criterion.parent_id, "name": criterion.name, "points": 35,
            "metric": "days", "direction": "lower", "target": 25,
        })
        self.assertRedirects(response, reverse("criteria"))
        tree = hierarchy()
        self.assertAlmostEqual(tree[0]["children"][0]["weight"], 0.25)

    def test_observation_entry_rejects_invalid_funnel_and_duplicate(self):
        new_url = reverse("observation_new")
        payload = {
            "segment": self.it.pk, "month": "2026-12", "applications": 20,
            "interviews": 21, "offers": 8, "accepted": 5, "hires": 4,
        }
        invalid = self.client.post(new_url, payload)
        self.assertFormError(
            invalid.context["form"], "interviews",
            "Число не должно превышать значение предыдущего этапа.",
        )
        payload["interviews"] = 10
        self.assertRedirects(self.client.post(new_url, payload), reverse("monitoring"))
        response = self.client.post(new_url, payload)
        self.assertFalse(response.context["form"].is_valid())
        self.assertEqual(Observation.objects.filter(segment=self.it, month=date(2026, 12, 1)).count(), 1)
