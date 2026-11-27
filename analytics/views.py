from urllib.parse import urlencode

from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods, require_POST

from .forms import CriterionForm, ObservationForm, SegmentForm
from .models import Criterion, Observation, Segment
from .services import MONTHS, assess, funnel, hierarchy, metrics

KPI_CARDS = [
    ("hires", "Выходы на работу", "", 0),
    ("days", "Средний срок закрытия", "дн.", 1),
    ("acceptance", "Принятие офферов", "%", 1),
    ("cost", "Стоимость найма", "₽", 0),
]


def dashboard(request):
    segments = list(Segment.objects.all())
    selected = next(
        (segment for segment in segments if str(segment.pk) == request.GET.get("segment")), None,
    )
    if selected is None:
        selected = segments[0] if segments else None
    observations = list(Observation.objects.filter(segment=selected).order_by("-month"))
    current = next(
        (item for item in observations if item.month.strftime("%Y-%m") == request.GET.get("month")),
        observations[0] if observations else None,
    )
    tree = hierarchy()
    current_metrics = metrics(current)
    report = assess(tree, current_metrics)
    chart = []
    if current:
        history = [item for item in observations if item.month <= current.month][:8]
        for item in reversed(history):
            score = assess(tree, metrics(item))
            chart.append({
                "label": f"{item.month:%m.%y}",
                "value": round(score["score"], 1) if score["score"] is not None else None,
                "coverage": round(score["coverage"], 1),
            })
    return render(request, "analytics/dashboard.html", {
        "segments": segments, "selected": selected, "observations": observations,
        "current": current, "report": report, "chart": chart,
        "month_label": f"{MONTHS[current.month.month - 1]} {current.month.year}" if current else "",
        "funnel": funnel(current) if current else [],
        "kpis": [
            {"label": label, "value": current_metrics.get(key), "unit": unit, "precision": precision}
            for key, label, unit, precision in KPI_CARDS
        ],
    })


def criteria(request, error=None):
    return render(request, "analytics/criteria.html", {"tree": hierarchy(), "error": error})


def monitoring(request):
    records = Observation.objects.select_related("segment")
    return render(request, "analytics/monitoring.html", {"records": records})


@require_http_methods(["GET", "POST"])
def criterion_form(request, pk=None):
    instance = get_object_or_404(Criterion, pk=pk) if pk is not None else None
    form = CriterionForm(
        request.POST if request.method == "POST" else None, instance=instance,
        initial={"parent": request.GET.get("parent")} if instance is None else None,
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("criteria")
    return render(request, "analytics/form.html", {
        "form": form, "section": "criteria", "back": reverse("criteria"),
        "title": "Редактирование критерия" if instance else "Новый элемент иерархии",
        "description": "Для группы оставьте поле «Группа» пустым. Для критерия выберите группу, показатель и его цель.",
        "criterion": instance,
    })


@require_POST
def criterion_delete(request, pk):
    item = get_object_or_404(Criterion, pk=pk)
    try:
        item.delete()
    except ProtectedError:
        return criteria(request, error="Перенесите или удалите критерии группы перед её удалением.")
    return redirect("criteria")


@require_http_methods(["GET", "POST"])
def observation_form(request, pk=None):
    instance = get_object_or_404(Observation, pk=pk) if pk is not None else None
    form = ObservationForm(request.POST if request.method == "POST" else None, instance=instance)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                form.save()
        except IntegrityError:
            form.add_error(None, "Для этого подразделения уже есть запись за выбранный месяц.")
        else:
            return redirect("monitoring")
    return render(request, "analytics/form.html", {
        "form": form, "section": "monitoring", "back": reverse("monitoring"),
        "title": "Редактирование записи" if instance else "Внести показатели",
        "description": "Укажите итоги по одному подразделению за месяц. Для воронки используйте одну и ту же группу кандидатов.",
    })


@require_http_methods(["GET", "POST"])
def segment_form(request):
    form = SegmentForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                segment = form.save()
        except IntegrityError:
            form.add_error("name", "Подразделение с таким названием уже существует.")
        else:
            query = urlencode({"segment": segment.pk})
            return HttpResponseRedirect(f"{reverse('dashboard')}?{query}")
    return render(request, "analytics/form.html", {
        "form": form, "section": "monitoring", "back": reverse("monitoring"),
        "title": "Новое подразделение",
    })
