from datetime import date

from django import forms
from django.core.exceptions import ValidationError

from .models import Criterion, Observation, Segment


class MonthInput(forms.DateInput):
    input_type = "month"

    def __init__(self):
        super().__init__(format="%Y-%m")


class MonthField(forms.DateField):
    widget = MonthInput

    def to_python(self, value):
        if not value:
            return None
        if isinstance(value, date):
            return value.replace(day=1)
        try:
            return date.fromisoformat(f"{value}-01")
        except (TypeError, ValueError):
            raise ValidationError("Укажите месяц в формате ГГГГ-ММ.")


class ObservationForm(forms.ModelForm):
    month = MonthField(label="Месяц")

    class Meta:
        model = Observation
        fields = [
            "segment", "month", "applications", "interviews", "offers",
            "accepted", "hires", "days", "spend", "retention",
        ]


class CriterionForm(forms.ModelForm):
    class Meta:
        model = Criterion
        fields = ["parent", "name", "points", "metric", "direction", "target", "recommendation"]
        widgets = {"recommendation": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["parent"].queryset = Criterion.objects.filter(parent__isnull=True).exclude(
            pk=self.instance.pk,
        )
        self.fields["parent"].empty_label = "Без группы · верхний уровень"


class SegmentForm(forms.ModelForm):
    class Meta:
        model = Segment
        fields = ["name"]
