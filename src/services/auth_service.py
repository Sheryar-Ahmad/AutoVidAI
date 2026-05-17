# src/services/auth_service.py
import jwt
import datetime

SECRET_KEY = "your_secret_key_here"

def authenticate(request: dict):
    username = request.get("username")
    password = request.get("password")

    if username == "admin" and password == "secret":
        payload = {
            "user": username,
            "role": "admin",
            "exp": datetime.datetime.utcnow() + datetime.timedelta(hours=1)
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm="HS256")
        return {"token": token}
    else:
        raise Exception("Invalid credentials")
