import uuid
from datetime import datetime, timezone
from typing import List, Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import field_encryption
from app.models.integration import Integration

AVAILABLE_INTEGRATIONS = [
    {
        "provider": "salesforce",
        "name": "Salesforce",
        "description": "Connect to Salesforce CRM for lead and contact management",
        "category": "crm",
        "oauth_scopes": ["api", "refresh_token", "offline_access"],
    },
    {
        "provider": "hubspot",
        "name": "HubSpot",
        "description": "Connect to HubSpot CRM for marketing and sales automation",
        "category": "crm",
        "oauth_scopes": ["crm.objects.contacts.read", "crm.objects.contacts.write"],
    },
    {
        "provider": "gmail",
        "name": "Gmail",
        "description": "Connect to Gmail for email management and automation",
        "category": "email",
        "oauth_scopes": [
            "https://www.googleapis.com/auth/gmail.readonly",
            "https://www.googleapis.com/auth/gmail.send",
            "https://www.googleapis.com/auth/gmail.labels",
        ],
    },
    {
        "provider": "outlook",
        "name": "Microsoft Outlook",
        "description": "Connect to Outlook for email and calendar management",
        "category": "email",
        "oauth_scopes": ["Mail.Read", "Mail.Send", "Calendars.ReadWrite"],
    },
    {
        "provider": "slack",
        "name": "Slack",
        "description": "Connect to Slack for team communication and notifications",
        "category": "communication",
        "oauth_scopes": ["chat:write", "channels:read", "users:read"],
    },
    {
        "provider": "teams",
        "name": "Microsoft Teams",
        "description": "Connect to Microsoft Teams for team collaboration",
        "category": "communication",
        "oauth_scopes": ["Chat.ReadWrite", "ChannelMessage.Send"],
    },
    {
        "provider": "linkedin",
        "name": "LinkedIn",
        "description": "Connect to LinkedIn for professional networking and outreach",
        "category": "social",
        "oauth_scopes": ["r_liteprofile", "r_emailaddress", "w_member_social"],
    },
    {
        "provider": "notion",
        "name": "Notion",
        "description": "Connect to Notion for knowledge management",
        "category": "productivity",
        "oauth_scopes": [],
    },
]


class IntegrationService:
    def __init__(self, db: AsyncSession):
        self.db = db

    def get_available_integrations(self) -> List[dict]:
        return AVAILABLE_INTEGRATIONS

    async def get_by_id(self, integration_id: str | uuid.UUID) -> Optional[Integration]:
        if isinstance(integration_id, str):
            integration_id = uuid.UUID(integration_id)
        result = await self.db.execute(select(Integration).where(Integration.id == integration_id))
        return result.scalar_one_or_none()

    async def get_by_organization(
        self,
        organization_id: uuid.UUID,
        status: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[Integration]:
        query = select(Integration).where(Integration.organization_id == organization_id)
        if status:
            query = query.where(Integration.status == status)
        query = query.offset(skip).limit(limit).order_by(Integration.created_at.desc())
        result = await self.db.execute(query)
        return list(result.scalars().all())

    async def get_by_provider(
        self, organization_id: uuid.UUID, provider: str
    ) -> Optional[Integration]:
        result = await self.db.execute(
            select(Integration).where(
                Integration.organization_id == organization_id,
                Integration.provider == provider,
            )
        )
        return result.scalar_one_or_none()

    async def create(
        self,
        organization_id: uuid.UUID,
        provider: str,
        name: Optional[str] = None,
        credentials: Optional[dict] = None,
        settings: Optional[dict] = None,
    ) -> Integration:
        encrypted_credentials = None
        if credentials:
            encrypted_credentials = {
                k: field_encryption.encrypt(v) if isinstance(v, str) else v
                for k, v in credentials.items()
            }

        integration = Integration(
            organization_id=organization_id,
            provider=provider,
            name=name,
            credentials=encrypted_credentials,
            settings=settings,
            status="connected" if credentials else "disconnected",
        )
        self.db.add(integration)
        await self.db.commit()
        await self.db.refresh(integration)
        return integration

    async def update(
        self,
        integration: Integration,
        name: Optional[str] = None,
        credentials: Optional[dict] = None,
        settings: Optional[dict] = None,
        status: Optional[str] = None,
        error_message: Optional[str] = None,
    ) -> Integration:
        if name is not None:
            integration.name = name
        if credentials is not None:
            integration.credentials = {
                k: field_encryption.encrypt(v) if isinstance(v, str) else v
                for k, v in credentials.items()
            }
        if settings is not None:
            integration.settings = settings
        if status is not None:
            integration.status = status
        if error_message is not None:
            integration.error_message = error_message

        await self.db.commit()
        await self.db.refresh(integration)
        return integration

    async def delete(self, integration: Integration) -> None:
        await self.db.delete(integration)
        await self.db.commit()

    async def update_last_sync(self, integration: Integration) -> Integration:
        integration.last_sync_at = datetime.now(timezone.utc)
        await self.db.commit()
        await self.db.refresh(integration)
        return integration

    def get_decrypted_credentials(self, integration: Integration) -> Optional[dict]:
        if not integration.credentials:
            return None
        return {
            k: field_encryption.decrypt(v) if isinstance(v, str) else v
            for k, v in integration.credentials.items()
        }
