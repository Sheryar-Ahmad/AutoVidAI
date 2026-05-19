import requests

# Auth
auth = requests.post("http://127.0.0.1:8000/auth", json={"username":"admin","password":"secret"}).json()
print("Auth:", auth)

token = auth["data"]["token"]

# Video
video = requests.post("http://127.0.0.1:8000/video",
    headers={"Authorization": f"Bearer {token}"},
    json={"text":"Hello AI","style":"modern","duration":5}).json()
print("Video:", video)

# Storage
storage = requests.post("http://127.0.0.1:8000/storage",
    headers={"Authorization": f"Bearer {token}"},
    json={"filename":"demo.mp4","content":"binarydata"}).json()
print("Storage:", storage)
