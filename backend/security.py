from pwdlib import PasswordHash
from datetime import datetime, timedelta, timezone
import jwt

from config import SECRET_KEY, ALGORITHM
from fastapi import HTTPException, status

password_hash = PasswordHash.recommended()


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(plain_password, hashed_password)


def create_access_token(data: dict):
    to_encode = data.copy()

    expire = datetime.now(timezone.utc) + timedelta(minutes=30)

    to_encode.update({"exp": expire})

    encoded_jwt = jwt.encode(
        to_encode,
        SECRET_KEY,
        algorithm=ALGORITHM
    )

    return encoded_jwt

def verify_access_token(token: str):
    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")

        if user_id is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token"
            )

        return user_id

    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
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