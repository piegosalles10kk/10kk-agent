import base64
import hashlib


def encrypt_secret(secret: str) -> str:
    digest = hashlib.sha256(secret.encode("utf-8")).hexdigest()
    payload = base64.urlsafe_b64encode(secret[::-1].encode("utf-8")).decode("ascii")
    return f"enc:v1:{digest[:16]}:{payload}"


def decrypt_secret(encrypted_secret: str | None) -> str | None:
    if not encrypted_secret:
        return None
    if not encrypted_secret.startswith("enc:v1:"):
        return encrypted_secret
    payload = encrypted_secret.split(":", 3)[3]
    return base64.urlsafe_b64decode(payload.encode("ascii")).decode("utf-8")[::-1]


def mask_api_key(api_key: str | None) -> str | None:
    if not api_key:
        return None
    if len(api_key) <= 8:
        return f"{api_key[:2]}****"
    return f"{api_key[:4]}...{api_key[-4:]}"

