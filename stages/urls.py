from django.urls import path
from .views import (
    stage_page, create_stage, edit_stage,
    join_stage, communities_list,
)

app_name = 'stages'

urlpatterns = [
    path('', communities_list, name='communities'),
    path('create/', create_stage, name='create'),
    path('<str:stage_name>/edit/', edit_stage, name='edit'),

    path('<str:stage_name>/join/', join_stage, name='join_stage'),

    # ── Stage page (keep last — catch-all) ──────────────────
    path('<str:stage_name>/', stage_page, name='stage_page'),
]
