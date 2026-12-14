from django.apps import AppConfig


class DailysConfig(AppConfig):
    name = "apps.dailys"
    label = "dailys"

    def ready(self) -> None:
        from . import listeners

        listeners.register()
