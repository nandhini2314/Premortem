from django.urls import path

from . import views

urlpatterns = [
    path("", views.team_home, name="team_home"),
    path("add/", views.add_risk, name="team_add"),
    path("remove/<int:pk>/", views.remove_risk, name="team_remove"),
    path("submit/", views.submit, name="team_submit"),
    path("invite/", views.invite, name="team_invite"),
    path("members/<int:pk>/remove/", views.remove_member, name="team_remove_member"),
    path("remind/", views.remind, name="team_remind"),
    path("reveal/", views.reveal, name="team_reveal"),
    path("groups/<int:pk>/", views.group_update, name="team_group"),
    path("send/", views.send_to_quantifier, name="team_send"),
    path("new-round/", views.new_round, name="team_new_round"),
]
