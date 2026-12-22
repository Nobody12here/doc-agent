import hashlib
import hmac
import secrets

# Same scrypt settings as Node's defaults, so hashes made by the old server still match.
SETTINGS = {"n": 16384, "r": 8, "p": 1, "dklen": 32}


def hash_password(password):
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{hashlib.scrypt(password.encode(), salt=salt, **SETTINGS).hex()}"


def password_matches(password, stored):
    salt, expected = (bytes.fromhex(part) for part in stored.split(":"))
    return hmac.compare_digest(hashlib.scrypt(password.encode(), salt=salt, **SETTINGS), expected)
