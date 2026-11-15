import re

from django import template
from django.urls import reverse
from django.utils.html import conditional_escape
from django.utils.safestring import mark_safe

register = template.Library()
TAG = re.compile(r"\[(R\d+)\]")


@register.filter
def linkify_story(text, plan_id):
    """Escape the story, then turn [R1] tags into links to the risk register."""
    base = reverse("risk_list", args=[plan_id])
    out, last = [], 0
    for m in TAG.finditer(text or ""):
        out.append(conditional_escape(text[last:m.start()]))
        code = m.group(1)
        out.append(f'<a class="cause-tag" href="{base}?focus={code}#{code}">{code}</a>')
        last = m.end()
    out.append(conditional_escape((text or "")[last:]))
    return mark_safe("".join(out))
