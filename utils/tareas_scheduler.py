"""Generación anticipada de semanas recurrentes; ejecución solo en scheduler elegido."""
import logging
from datetime import datetime
from zoneinfo import ZoneInfo
from apscheduler.schedulers.background import BackgroundScheduler

_scheduler = None


def run():
    from services.tareas_diarias_service import generate_recurring
    try:
        generate_recurring()
    except Exception:
        logging.getLogger(__name__).exception('No se pudo generar el plan semanal de tareas')


def init_tareas_scheduler(app):
    global _scheduler
    if _scheduler is not None:
        return
    zone = ZoneInfo('America/Argentina/Buenos_Aires')
    _scheduler = BackgroundScheduler(daemon=True, timezone=zone)
    _scheduler.add_job(run, 'interval', hours=1, id='tareas_semanales', max_instances=1,
                       coalesce=True, next_run_time=datetime.now(zone))
    _scheduler.start()


def shutdown_tareas_scheduler(wait=True):
    global _scheduler
    if _scheduler is not None:
        _scheduler.shutdown(wait=wait)
        _scheduler = None
