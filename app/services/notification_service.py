from typing import Optional

from app.config import settings
from app.models.agent import AgentInstance
from app.models.user import User


class NotificationService:
    async def send_email(
        self,
        to_email: str,
        subject: str,
        body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        if not settings.SMTP_PASSWORD:
            print(f"Email notification (mock): {subject} to {to_email}")
            return True

        import smtplib
        from email.mime.multipart import MIMEMultipart
        from email.mime.text import MIMEText

        try:
            msg = MIMEMultipart("alternative")
            msg["Subject"] = subject
            msg["From"] = settings.FROM_EMAIL
            msg["To"] = to_email

            msg.attach(MIMEText(body, "plain"))
            if html_body:
                msg.attach(MIMEText(html_body, "html"))

            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
                server.starttls()
                server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
                server.sendmail(settings.FROM_EMAIL, to_email, msg.as_string())

            return True
        except Exception as e:
            print(f"Failed to send email: {e}")
            return False

    async def send_agent_error(self, agent: AgentInstance, error_message: str) -> None:
        _ = f"[Shiftora] Agent Error: {agent.name}"  # Subject for future use
        _ = f"""
Your agent "{agent.name}" encountered an error:

{error_message}

Please check the agent logs for more details.

---
Shiftora AI Automation Platform
        """  # Body for future use
        pass

    async def send_welcome_email(self, user: User) -> None:
        subject = "Welcome to Shiftora!"
        body = f"""
Hi {user.full_name or 'there'},

Welcome to Shiftora! We're excited to have you on board.

Get started by:
1. Setting up your first AI agent
2. Connecting your integrations
3. Creating custom workflows

If you have any questions, our support team is here to help.

Best,
The Shiftora Team
        """
        await self.send_email(user.email, subject, body)

    async def send_password_reset(self, user: User, reset_token: str) -> None:
        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={reset_token}"
        subject = "Reset Your Shiftora Password"
        body = f"""
Hi {user.full_name or 'there'},

You requested to reset your password. Click the link below to set a new password:

{reset_url}

This link will expire in 1 hour.

If you didn't request this, you can safely ignore this email.

Best,
The Shiftora Team
        """
        await self.send_email(user.email, subject, body)

    async def send_invite_email(
        self, email: str, inviter_name: str, org_name: str, invite_token: str
    ) -> None:
        invite_url = f"{settings.FRONTEND_URL}/accept-invite?token={invite_token}"
        subject = f"You've been invited to join {org_name} on Shiftora"
        body = f"""
Hi,

{inviter_name} has invited you to join {org_name} on Shiftora.

Click the link below to accept the invitation:

{invite_url}

This link will expire in 7 days.

Best,
The Shiftora Team
        """
        await self.send_email(email, subject, body)
