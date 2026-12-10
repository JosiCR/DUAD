from datetime import datetime, timedelta, timezone

import jwt

ACCESS_TOKEN = "access"
REFRESH_TOKEN = "refresh"


class JWTManager:
    def __init__(self, private_key, public_key, access_expiration, refresh_expiration):
        self.private_key = private_key
        self.public_key = public_key
        self.access_expiration = access_expiration
        self.refresh_expiration = refresh_expiration

    def encode(self, data, expires_in):
        payload = {
            **data,
            "exp": datetime.now(timezone.utc) + timedelta(seconds=expires_in),
        }
        return jwt.encode(payload, self.private_key, algorithm="RS256")

    def decode(self, token, expected_type):
        try:
            decoded = jwt.decode(token, self.public_key, algorithms=["RS256"])
        except jwt.PyJWTError:
            return None

        if decoded.get("type") != expected_type:
            return None

        return decoded

    def generate_tokens(self, user):
        # "sub" must be a string in the JWT standard.
        claims = {"sub": str(user["id"]), "role": user["role"]}

        access_token = self.encode(
            {**claims, "type": ACCESS_TOKEN}, self.access_expiration
        )
        refresh_token = self.encode(
            {**claims, "type": REFRESH_TOKEN}, self.refresh_expiration
        )

        return {"access_token": access_token, "refresh_token": refresh_token}
