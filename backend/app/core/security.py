import bcrypt


def hash_password(plain_password: str) -> str:
    """Turn a plain password into a bcrypt hash (safe to store in MongoDB)."""
    password_bytes = plain_password.encode("utf-8")   # bcrypt works with bytes
    salt = bcrypt.gensalt()                           # random salt, new every time
    hashed_bytes = bcrypt.hashpw(password_bytes, salt)
    return hashed_bytes.decode("utf-8")               # store as normal string

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Check if a plain password matches the stored hash. Returns True/False."""
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )