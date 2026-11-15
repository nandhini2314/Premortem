from django import forms

from .models import Risk


class RiskScoreForm(forms.ModelForm):
    class Meta:
        model = Risk
        fields = ["likelihood", "impact", "status"]

    def _check(self, name):
        v = self.cleaned_data[name]
        if not 1 <= v <= 5:
            raise forms.ValidationError("Must be between 1 and 5.")
        return v

    def clean_likelihood(self):
        return self._check("likelihood")

    def clean_impact(self):
        return self._check("impact")


class RiskCreateForm(forms.ModelForm):
    class Meta:
        model = Risk
        fields = ["title", "category", "likelihood", "impact"]

    def clean_title(self):
        t = self.cleaned_data["title"].strip()
        if len(t) < 5:
            raise forms.ValidationError("Describe the risk in at least 5 characters.")
        return t

    clean_likelihood = RiskScoreForm.clean_likelihood
    clean_impact = RiskScoreForm.clean_impact
    _check = RiskScoreForm._check
