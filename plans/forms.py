from datetime import date

from django import forms

from agents.ai import guardrails

from .models import Plan


def safe(value, limit):
    """Clean free text and refuse anything that looks like an instruction to the AI."""
    try:
        return guardrails.check_text(value, limit)
    except guardrails.InvalidRequest as exc:
        raise forms.ValidationError(str(exc))


class PlanCreateForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ["template", "name", "description"]
        widgets = {
            "template": forms.RadioSelect,
            "name": forms.TextInput(attrs={"placeholder": "e.g. Campus Food Truck Launch"}),
            "description": forms.TextInput(attrs={"placeholder": "One sentence about what you plan to do (optional)"}),
        }

    def clean_name(self):
        name = safe(self.cleaned_data["name"], 120)
        if len(name) < 3:
            raise forms.ValidationError("Give the plan a name of at least 3 characters.")
        return name

    def clean_description(self):
        return safe(self.cleaned_data.get("description", ""), 300)


class GoalStepForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ["goal"]
        labels = {"goal": "What does success look like?"}
        widgets = {"goal": forms.Textarea(attrs={"rows": 5, "placeholder": "Describe the goal, who it is for and why it matters."})}

    def clean_goal(self):
        goal = safe(self.cleaned_data["goal"], 600)
        if len(goal) < 15:
            raise forms.ValidationError("A sentence or two helps the agents: please add a little more detail.")
        return goal


class TimelineStepForm(forms.ModelForm):
    class Meta:
        model = Plan
        fields = ["launch_date", "budget", "team_size", "constraints"]
        labels = {"launch_date": "Target date", "budget": "Total budget (USD)", "team_size": "Team size", "constraints": "Hard constraints (optional)"}
        widgets = {
            "launch_date": forms.DateInput(attrs={"type": "date"}),
            "constraints": forms.Textarea(attrs={"rows": 3, "placeholder": "e.g. Must open before finals week"}),
        }

    def clean_constraints(self):
        return safe(self.cleaned_data.get("constraints", ""), 600)

    def clean_launch_date(self):
        d = self.cleaned_data.get("launch_date")
        if not d:
            raise forms.ValidationError("A target date is required: the agents imagine the failure after it.")
        if d <= date.today():
            raise forms.ValidationError("The target date must be in the future.")
        return d

    def clean_budget(self):
        b = self.cleaned_data.get("budget")
        if b is not None and b < 0:
            raise forms.ValidationError("Budget cannot be negative.")
        return b

    def clean_team_size(self):
        n = self.cleaned_data.get("team_size")
        if not n or n < 1 or n > 500:
            raise forms.ValidationError("Team size must be between 1 and 500.")
        return n


class FollowUpForm(forms.Form):
    """Interviewer follow-up questions: one optional textarea per question."""

    def __init__(self, *args, questions, initial_answers=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.questions = questions
        for n, q in enumerate(questions):
            self.fields[f"q{n}"] = forms.CharField(
                label=q, required=False, max_length=600,
                widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Type your answer, or leave blank to skip"}),
                initial=(initial_answers or {}).get(q, ""),
            )

    def clean(self):
        data = super().clean()
        for n in range(len(self.questions)):
            name = f"q{n}"
            if name in data:
                try:
                    data[name] = safe(data[name], 600)
                except forms.ValidationError as exc:
                    self.add_error(name, exc)
        return data

    def answers(self):
        return [(q, self.cleaned_data.get(f"q{n}", "")) for n, q in enumerate(self.questions)]
