"""Envío de correo por SMTP. Credenciales SOLO desde variables de entorno (app.core.config).

En producción configure, por ejemplo, Gmail con contraseña de aplicación:
SMTP_HOST=smtp.gmail.com SMTP_PORT=587 SMTP_TLS=starttls SMTP_USER=cuenta@gmail.com
SMTP_PASSWORD=<contraseña de aplicación de 16 caracteres> SMTP_FROM=cuenta@gmail.com
"""
import logging
import smtplib
import ssl
from email.message import EmailMessage

from app.core.config import config

log = logging.getLogger("presu.correo")


class CorreoNoConfigurado(RuntimeError):
    pass


def smtp_configurado() -> bool:
    return bool(config.SMTP_HOST and config.SMTP_FROM)


def construir_mensaje(destinatario: str, asunto: str, cuerpo: str, adjunto: bytes, nombre: str, mime: str) -> EmailMessage:
    msg = EmailMessage()
    msg["From"] = config.SMTP_FROM
    msg["To"] = destinatario
    msg["Subject"] = asunto
    msg.set_content(cuerpo)
    principal, sub = mime.split("/", 1)
    msg.add_attachment(adjunto, maintype=principal, subtype=sub, filename=nombre)
    return msg


def enviar(msg: EmailMessage) -> None:
    if not smtp_configurado():
        raise CorreoNoConfigurado("SMTP no configurado: defina SMTP_HOST y SMTP_FROM en las variables de entorno")
    modo = config.SMTP_TLS.lower()
    if modo == "ssl":
        srv = smtplib.SMTP_SSL(config.SMTP_HOST, config.SMTP_PORT, timeout=config.SMTP_TIMEOUT,
                               context=ssl.create_default_context())
    else:
        srv = smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=config.SMTP_TIMEOUT)
    try:
        if modo == "starttls":
            srv.starttls(context=ssl.create_default_context())
        if config.SMTP_USER:
            srv.login(config.SMTP_USER, config.SMTP_PASSWORD)
        srv.send_message(msg)
    finally:
        try:
            srv.quit()
        except Exception:  # noqa: BLE001
            pass
    log.info("Correo enviado a %s (%s)", msg["To"], msg["Subject"])
