import smtplib, ssl
from email.message import EmailMessage
from shared.arcade import setting

def send_reset(email, token):
    message = EmailMessage()
    message["Subject"] = "AI Arcade password reset"
    if setting("SMTP_DISABLED","0")=="1":return
    message["From"] = setting("SMTP_USER","no-reply@arcade.local")
    message["To"] = email

    site = setting("SITE_URL", "https://localhost:8443")

    message.set_content(
        "Reset your AI Arcade password. "
        "This link expires in 30 minutes.\n\n"
        + site + "/reset#" + token
    )

    with smtplib.SMTP(
        setting("SMTP_HOST", "127.0.0.1"),
        int(setting("SMTP_PORT", "1025")),
        timeout=10
    ) as smtp:
        if setting("SMTP_STARTTLS","0")=="1":smtp.starttls(context=ssl.create_default_context())
        if setting("SMTP_USER",""):smtp.login(setting("SMTP_USER"),setting("SMTP_PASSWORD"))
        smtp.send_message(message)
