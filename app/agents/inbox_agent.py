from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class InboxAgent(BaseAgent):
    agent_type_id = "inbox_zero"
    required_integrations = ["gmail"]

    def validate_config(self) -> bool:
        return True

    async def execute(self) -> Dict[str, Any]:
        results = {
            "emails_processed": 0,
            "emails_categorized": 0,
            "emails_archived": 0,
            "emails_flagged": 0,
            "drafts_created": 0,
            "errors": [],
        }

        emails = await self._fetch_unread_emails()
        results["emails_processed"] = len(emails)
        await self._log("info", f"Processing {len(emails)} unread emails")

        for email in emails:
            if self.is_cancelled:
                break

            try:
                category = await self._categorize_email(email)
                results["emails_categorized"] += 1

                action = await self._determine_action(email, category)

                if action == "archive":
                    await self._archive_email(email)
                    results["emails_archived"] += 1
                elif action == "flag":
                    await self._flag_email(email)
                    results["emails_flagged"] += 1
                elif action == "draft_reply":
                    await self._create_draft_reply(email)
                    results["drafts_created"] += 1

            except Exception as e:
                results["errors"].append({"email_id": email.get("id"), "error": str(e)})
                await self._log("warning", f"Failed to process email: {str(e)}")

        return results

    async def _fetch_unread_emails(self) -> List[Dict]:
        await self._log("info", "Fetching unread emails")

        return [
            {
                "id": "email_1",
                "from": "newsletter@company.com",
                "subject": "Weekly Newsletter",
                "snippet": "Here's what happened this week...",
                "labels": ["INBOX", "UNREAD"],
            },
            {
                "id": "email_2",
                "from": "client@important.com",
                "subject": "Urgent: Project Update Needed",
                "snippet": "Hi, we need an update on the project...",
                "labels": ["INBOX", "UNREAD"],
            },
            {
                "id": "email_3",
                "from": "noreply@service.com",
                "subject": "Your receipt",
                "snippet": "Thank you for your purchase...",
                "labels": ["INBOX", "UNREAD"],
            },
        ]

    async def _categorize_email(self, email: Dict) -> str:
        await self._log("debug", f"Categorizing email: {email.get('subject')}")

        if self.llm:
            prompt = f"""
            Categorize this email into one of these categories:
            - important: Requires immediate attention or response
            - newsletter: Marketing or newsletter content
            - receipt: Purchase receipts or confirmations
            - notification: Automated notifications
            - spam: Unwanted or suspicious emails

            Email:
            From: {email.get('from')}
            Subject: {email.get('subject')}
            Preview: {email.get('snippet')}

            Return only the category name.
            """
            category = await self.llm.complete(prompt)
            return category.strip().lower()

        from_addr = email.get("from", "").lower()
        subject = email.get("subject", "").lower()

        if "newsletter" in from_addr or "newsletter" in subject:
            return "newsletter"
        elif "receipt" in subject or "noreply" in from_addr:
            return "receipt"
        elif "urgent" in subject or "important" in subject:
            return "important"
        else:
            return "notification"

    async def _determine_action(self, email: Dict, category: str) -> str:
        action_rules = self.get_config_value(
            "action_rules",
            {
                "important": "flag",
                "newsletter": "archive",
                "receipt": "archive",
                "notification": "archive",
                "spam": "archive",
            },
        )

        auto_reply_categories = self.get_config_value("auto_reply_categories", [])
        if category in auto_reply_categories:
            return "draft_reply"

        return action_rules.get(category, "archive")

    async def _archive_email(self, email: Dict):
        await self._log("info", f"Archiving email: {email.get('subject')}")

    async def _flag_email(self, email: Dict):
        await self._log("info", f"Flagging email as important: {email.get('subject')}")

    async def _create_draft_reply(self, email: Dict):
        await self._log("info", f"Creating draft reply for: {email.get('subject')}")

        if self.llm:
            prompt = f"""
            Write a brief, professional reply to this email:

            From: {email.get('from')}
            Subject: {email.get('subject')}
            Content: {email.get('snippet')}

            Keep the reply concise and professional.
            """
            reply = await self.llm.complete(prompt)
            return reply

        return f"Thank you for your email regarding '{email.get('subject')}'. I will review and get back to you shortly."
