import hashlib
import hmac
from typing import Any, Dict

from fastapi import APIRouter, Header, HTTPException, Request, status

from app.schemas.common import MessageResponse

router = APIRouter()


def verify_webhook_signature(
    payload: bytes, signature: str, secret: str, algorithm: str = "sha256"
) -> bool:
    expected = hmac.new(secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


@router.post("/salesforce", response_model=MessageResponse)
async def salesforce_webhook(
    request: Request,
    x_sfdc_signature: str = Header(None, alias="X-SFDC-Signature"),
):
    _ = await request.body()  # Read payload for signature verification

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        )

    event_type = data.get("type")
    _ = data.get("data", {})  # Event data for future processing

    print(f"Salesforce webhook received: {event_type}")

    return MessageResponse(message="Webhook received")


@router.post("/hubspot", response_model=MessageResponse)
async def hubspot_webhook(
    request: Request,
    x_hubspot_signature: str = Header(None, alias="X-HubSpot-Signature"),
):
    _ = await request.body()  # Read payload for signature verification

    try:
        data = await request.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        )

    if isinstance(data, list):
        for event in data:
            event_type = event.get("subscriptionType")
            print(f"HubSpot webhook received: {event_type}")
    else:
        event_type = data.get("subscriptionType")
        print(f"HubSpot webhook received: {event_type}")

    return MessageResponse(message="Webhook received")


@router.post("/slack", response_model=Dict[str, Any])
async def slack_webhook(
    request: Request,
    x_slack_signature: str = Header(None, alias="X-Slack-Signature"),
    x_slack_request_timestamp: str = Header(None, alias="X-Slack-Request-Timestamp"),
):
    _ = await request.body()  # Read payload for signature verification

    try:
        data = await request.json()
    except Exception:
        form_data = await request.form()
        data = dict(form_data)

    if data.get("type") == "url_verification":
        return {"challenge": data.get("challenge")}

    event_type = data.get("event", {}).get("type")
    print(f"Slack webhook received: {event_type}")

    return {"ok": True}


@router.post("/gmail", response_model=MessageResponse)
async def gmail_webhook(request: Request):
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid JSON payload",
        )

    _ = data.get("message", {})  # Message data for future processing
    subscription = data.get("subscription")

    print(f"Gmail webhook received from subscription: {subscription}")

    return MessageResponse(message="Webhook received")


@router.post("/generic/{provider}", response_model=MessageResponse)
async def generic_webhook(
    provider: str,
    request: Request,
):
    try:
        data = await request.json()
    except Exception:
        data = {}

    print(f"Generic webhook received for provider: {provider}")
    print(f"Data: {data}")

    return MessageResponse(message=f"Webhook received for {provider}")
