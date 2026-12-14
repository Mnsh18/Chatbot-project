from datetime import datetime, timedelta, timezone
import jwt

from config import SECRET_KEY, ALGORITHM
from fastapi import HTTPException


def create_widget_session_token(
    integration_id: int,
    knowledge_base_id: int
):
    expire = datetime.now(timezone.utc) + timedelta(minutes=10)

    payload = {
        "token_type": "widget",
        "integration_id": integration_id,
        "knowledge_base_id": knowledge_base_id,
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


def verify_widget_session_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        if payload.get("token_type") != "widget":
            raise HTTPException(
                status_code=401,
                detail="Invalid widget token"
            )

        integration_id = payload.get("integration_id")
        knowledge_base_id = payload.get("knowledge_base_id")

        if not isinstance(integration_id, int) or not isinstance(
            knowledge_base_id, int
        ):
            raise HTTPException(
                status_code=401,
                detail="Invalid widget token payload"
            )

        return {
            "integration_id": integration_id,
            "knowledge_base_id": knowledge_base_id
        }

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired widget token"
        )