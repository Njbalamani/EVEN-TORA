from django.apps import AppConfig
from django.contrib import admin


class CoreConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "apps.core"
    verbose_name = "Eventora Core"

    def ready(self):
        admin.site.site_header = "Eventora Administration"
        admin.site.site_title = "Eventora Admin"
        admin.site.index_title = "Operations Console"
