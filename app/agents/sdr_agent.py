from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class SDRAgent(BaseAgent):
    agent_type_id = "sdr"
    required_integrations = ["linkedin", "gmail"]

    def validate_config(self) -> bool:
        required_fields = [
            "target_persona",
            "company_context",
            "email_template_style",
            "daily_limit",
        ]
        return all(field in self.config for field in required_fields)

    async def execute(self) -> Dict[str, Any]:
        results = {
            "prospects_found": 0,
            "emails_drafted": 0,
            "emails_sent": 0,
            "errors": [],
        }

        prospects = await self._find_prospects()
        results["prospects_found"] = len(prospects)
        await self._log("info", f"Found {len(prospects)} prospects")

        daily_limit = self.get_config_value("daily_limit", 10)
        for prospect in prospects[:daily_limit]:
            if self.is_cancelled:
                break

            try:
                profile_data = await self._research_prospect(prospect)

                email = await self._generate_email(profile_data)
                results["emails_drafted"] += 1

                if self.get_config_value("auto_send", False):
                    await self._send_email(email)
                    results["emails_sent"] += 1
                else:
                    await self._queue_for_review(email)

            except Exception as e:
                results["errors"].append({"prospect": prospect.get("name"), "error": str(e)})
                await self._log("warning", f"Failed for prospect: {str(e)}")

        return results

    async def _find_prospects(self) -> List[Dict]:
        await self._log("info", "Searching for prospects based on target persona")

        target_persona = self.get_config_value("target_persona", {})

        return [
            {
                "id": "prospect_1",
                "name": "John Doe",
                "email": "john.doe@example.com",
                "title": target_persona.get("job_titles", ["CEO"])[0],
                "company": "Example Corp",
                "profile_url": "https://linkedin.com/in/johndoe",
            },
            {
                "id": "prospect_2",
                "name": "Jane Smith",
                "email": "jane.smith@example.com",
                "title": "VP of Sales",
                "company": "Tech Startup Inc",
                "profile_url": "https://linkedin.com/in/janesmith",
            },
        ]

    async def _research_prospect(self, prospect: Dict) -> Dict:
        await self._log("info", f"Researching prospect: {prospect.get('name')}")

        analysis = {
            "personalization_hooks": [
                "Recently promoted to their current role",
                "Active in industry discussions on LinkedIn",
                "Company recently raised funding",
            ],
            "pain_points": [
                "Scaling sales team efficiently",
                "Improving lead qualification",
                "Reducing time spent on manual outreach",
            ],
            "talking_points": [
                "Congratulate on recent company milestone",
                "Reference their recent post about industry trends",
            ],
        }

        return {
            "profile": prospect,
            "company": {"name": prospect.get("company"), "industry": "Technology"},
            "analysis": analysis,
        }

    async def _generate_email(self, profile_data: Dict) -> Dict:
        await self._log("info", "Generating personalized email")

        prospect = profile_data["profile"]
        analysis = profile_data["analysis"]

        if self.llm:
            email_prompt = f"""
            Write a cold outreach email for this prospect.

            Prospect: {prospect.get('name')} - {prospect.get('title')} at {prospect.get('company')}

            Personalization hooks: {analysis.get('personalization_hooks')}

            Style Guidelines: {self.get_config_value('email_template_style', 'professional and concise')}

            Rules:
            - Keep under 150 words
            - One clear CTA
            - Reference something specific to them
            - No pushy sales language
            - Sound human, not AI-generated

            Output JSON with: subject, body
            """

            response = await self.llm.complete(email_prompt, response_format="json")
            import json

            email_content = json.loads(response)
        else:
            email_content = {
                "subject": f"Quick question about {prospect.get('company')}'s growth",
                "body": f"""Hi {prospect.get('name')},

I noticed {prospect.get('company')} has been making waves in the industry.
Congratulations on the recent progress!

I'm reaching out because we help companies like yours automate their sales outreach
while keeping it personal and effective.

Would you be open to a quick 15-minute chat to see if this could be valuable for your team?

Best,
[Your Name]""",
            }

        return {
            "to": prospect.get("email"),
            "to_name": prospect.get("name"),
            "subject": email_content["subject"],
            "body": email_content["body"],
            "metadata": {
                "prospect_id": prospect.get("id"),
                "personalization_hooks": analysis.get("personalization_hooks"),
            },
        }

    async def _send_email(self, email: Dict):
        await self._log("info", f"Sending email to {email.get('to')}")

    async def _queue_for_review(self, email: Dict):
        await self._log("info", f"Queued email for review: {email.get('to')}")
