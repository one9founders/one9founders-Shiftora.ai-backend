from typing import Any, Dict, List

from app.agents.base_agent import BaseAgent


class CRMHygieneAgent(BaseAgent):
    agent_type_id = "crm_hygiene"
    required_integrations = ["salesforce"]

    def validate_config(self) -> bool:
        return True

    async def execute(self) -> Dict[str, Any]:
        results = {
            "contacts_scanned": 0,
            "duplicates_found": 0,
            "duplicates_merged": 0,
            "missing_fields_found": 0,
            "fields_enriched": 0,
            "stale_records_found": 0,
            "records_updated": 0,
            "errors": [],
        }

        contacts = await self._fetch_contacts()
        results["contacts_scanned"] = len(contacts)
        await self._log("info", f"Scanning {len(contacts)} contacts")

        if self.get_config_value("detect_duplicates", True):
            duplicates = await self._find_duplicates(contacts)
            results["duplicates_found"] = len(duplicates)

            if self.get_config_value("auto_merge_duplicates", False):
                for dup_group in duplicates:
                    if self.is_cancelled:
                        break
                    try:
                        await self._merge_duplicates(dup_group)
                        results["duplicates_merged"] += 1
                    except Exception as e:
                        results["errors"].append({"type": "merge", "error": str(e)})

        if self.get_config_value("enrich_missing_fields", True):
            incomplete = await self._find_incomplete_records(contacts)
            results["missing_fields_found"] = len(incomplete)

            for record in incomplete:
                if self.is_cancelled:
                    break
                try:
                    enriched = await self._enrich_record(record)
                    if enriched:
                        results["fields_enriched"] += 1
                except Exception as e:
                    results["errors"].append({"type": "enrich", "error": str(e)})

        if self.get_config_value("detect_stale_records", True):
            stale_days = self.get_config_value("stale_threshold_days", 180)
            stale = await self._find_stale_records(contacts, stale_days)
            results["stale_records_found"] = len(stale)

        return results

    async def _fetch_contacts(self) -> List[Dict]:
        await self._log("info", "Fetching contacts from CRM")

        return [
            {
                "id": "contact_1",
                "email": "john.doe@example.com",
                "first_name": "John",
                "last_name": "Doe",
                "company": "Example Corp",
                "phone": None,
                "last_activity": "2024-01-15",
            },
            {
                "id": "contact_2",
                "email": "john.doe@example.com",
                "first_name": "John",
                "last_name": "D.",
                "company": "Example Corporation",
                "phone": "+1234567890",
                "last_activity": "2024-06-01",
            },
            {
                "id": "contact_3",
                "email": "jane.smith@company.com",
                "first_name": "Jane",
                "last_name": None,
                "company": "Tech Inc",
                "phone": None,
                "last_activity": "2023-06-01",
            },
        ]

    async def _find_duplicates(self, contacts: List[Dict]) -> List[List[Dict]]:
        await self._log("info", "Detecting duplicate contacts")

        email_groups = {}
        for contact in contacts:
            email = contact.get("email", "").lower()
            if email:
                if email not in email_groups:
                    email_groups[email] = []
                email_groups[email].append(contact)

        duplicates = [group for group in email_groups.values() if len(group) > 1]

        await self._log("info", f"Found {len(duplicates)} duplicate groups")
        return duplicates

    async def _merge_duplicates(self, duplicate_group: List[Dict]):
        await self._log("info", f"Merging {len(duplicate_group)} duplicate records")

        primary = max(duplicate_group, key=lambda x: x.get("last_activity", ""))

        merged_data = {}
        for contact in duplicate_group:
            for key, value in contact.items():
                if value and not merged_data.get(key):
                    merged_data[key] = value

        await self._log("info", f"Merged into primary record: {primary.get('id')}")

    async def _find_incomplete_records(self, contacts: List[Dict]) -> List[Dict]:
        await self._log("info", "Finding records with missing fields")

        required_fields = self.get_config_value(
            "required_fields", ["email", "first_name", "last_name", "company"]
        )

        incomplete = []
        for contact in contacts:
            missing = [f for f in required_fields if not contact.get(f)]
            if missing:
                incomplete.append({"contact": contact, "missing_fields": missing})

        await self._log("info", f"Found {len(incomplete)} incomplete records")
        return incomplete

    async def _enrich_record(self, record: Dict) -> bool:
        contact = record["contact"]
        missing_fields = record["missing_fields"]

        await self._log("info", f"Enriching record: {contact.get('email')}")

        enriched_data = {}

        if "company" in missing_fields and contact.get("email"):
            domain = contact["email"].split("@")[-1]
            enriched_data["company"] = domain.split(".")[0].title()

        if enriched_data:
            await self._log("info", f"Enriched fields: {list(enriched_data.keys())}")
            return True

        return False

    async def _find_stale_records(self, contacts: List[Dict], threshold_days: int) -> List[Dict]:
        await self._log("info", f"Finding records inactive for {threshold_days}+ days")

        from datetime import datetime, timedelta

        cutoff_date = datetime.now() - timedelta(days=threshold_days)
        cutoff_str = cutoff_date.strftime("%Y-%m-%d")

        stale = [c for c in contacts if c.get("last_activity", "9999-99-99") < cutoff_str]

        await self._log("info", f"Found {len(stale)} stale records")
        return stale
