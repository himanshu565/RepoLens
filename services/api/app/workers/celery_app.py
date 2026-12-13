from celery import Celery

celery_app = Celery("repolens")
celery_app.conf.update(
    accept_content=["json"],
    task_ignore_result=True,
    task_serializer="json",
    broker_connection_max_retries=0,
    broker_connection_timeout=5,
    broker_transport_options={"socket_connect_timeout": 5, "socket_timeout": 5},
)

INGESTION_TASK_NAME = "app.workers.tasks.process_repository_ingestion"
