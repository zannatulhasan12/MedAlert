"""Messages to people.

shortcut: messages are printed in the backend terminal, not sent. Connect a real email
service, and limit how many messages one address can get, before the app goes online.
"""

from app.core.config import settings


def _show(to: str, subject: str, text: str) -> None:
    print(f"\n----- EMAIL (not really sent) -----\nTo: {to}\nSubject: {subject}\n{text}\n", flush=True)


def send_verify_email(to: str, token: str) -> None:
    _show(
        to,
        "Confirm your MedAlert email",
        f"Link: {settings.frontend_url}/verify-email?token={token}\nCode: {token}\n"
        "It works once, for 24 hours. If you did not register, ignore this email.",
    )


def send_already_registered(to: str) -> None:
    _show(
        to,
        "You already have a MedAlert account",
        "Someone tried to register with your email. If it was you, log in, or reset your password.",
    )


def send_reset_password(to: str, token: str) -> None:
    _show(
        to,
        "Set a new MedAlert password",
        f"Link: {settings.frontend_url}/reset-password?token={token}\nCode: {token}\n"
        "It works once, for 30 minutes. If you did not ask for it, ignore this email.",
    )


def send_invitation(to: str, pharmacy_name: str, role_name: str) -> None:
    _show(
        to,
        f"{pharmacy_name} invited you to MedAlert",
        f"Role: {role_name}\nLog in with this email to accept or decline. If you have no account, register first.",
    )
