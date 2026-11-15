
from django import forms

from .models import Mitigation


class MitigationForm(forms.ModelForm):
    class Meta:
        model = Mitigation
        fields = ["risk", "title", "owner", "due_date"]
        widgets = {"due_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, plan=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = self.fields["risk"].queryset.none()
        if plan is not None and plan.latest_run:
            qs = self.fields["risk"].queryset.model.objects.filter(plan=plan, run=plan.latest_run)
        self.fields["risk"].queryset = qs
        self.fields["risk"].label_from_instance = lambda r: f"{r.code} - {r.title}"

    def clean_title(self):
        t = self.cleaned_data["title"].strip()
        if len(t) < 4:
            raise forms.ValidationError("Describe the action in at least 4 characters.")
        return t
