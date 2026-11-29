from django.contrib import admin

from .models import PrivateRisk, TeamMember, TeamRiskGroup, TeamSession

admin.site.register(TeamSession)
admin.site.register(TeamMember)
admin.site.register(TeamRiskGroup)
admin.site.register(PrivateRisk)
