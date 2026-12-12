from celery import shared_task

from .sms import get_sms_sender


@shared_task(
    name="apps.accounts.tasks.send_otp_sms",
    autoretry_for=(Exception,),
    retry_backoff=True,
    max_retries=3,
)
def send_otp_sms(phone: str, code: str) -> None:
    get_sms_sender().send_otp(phone, code)
