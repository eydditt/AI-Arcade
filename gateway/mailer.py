import smtplib
from email.message import EmailMessage
from shared.arcade import setting

def send_reset(email, token):
    message = EmailMessage()
    message["Subject"] = "AI Arcade password reset"
    message["From"] = "no-reply@arcade.local"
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
        smtp.send_message(message)
