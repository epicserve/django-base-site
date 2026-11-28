import os

from celery import Celery

# set the default Django settings module for the 'celery' program.
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")


app = Celery("config")

# Using a string here means the worker doesn't have to serialize
# the configuration object to child processes.
# - namespace='CELERY' means all celery-related configuration keys
#   should have a `CELERY_` prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Load task modules from all registered Django app configs.
app.autodiscover_tasks()
# `common` isn't a Django app, so autodiscovery skips it: load its tasks (common/tasks.py) by name.
app.autodiscover_tasks(["common"])


@app.task(bind=True)
def debug_task(self):
    print(f"Request: {self.request!r}")
