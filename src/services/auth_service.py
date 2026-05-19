import jwt
import datetime

SECRET_KEY = "mysecret"
ALGORITHM = "HS256"

def login(data: dict):
    username = data.get("username")
    password = data.get("password")
    if username == "admin" and password == "secret":
        payload = {
            "user": username,
            "role": "admin",
            "exp": datetime.datetime.utcnow() + datetime.timedelta(minutes=30)
        }
        token = jwt.encode(payload, SECRET_KEY, algorithm=ALGORITHM)
        return {"token": token}
    return {"error": "Invalid credentials"}
