import base64
import os
import sys

# ---- CONFIGURATION ----
TOKEN = sys.argv[1]  # passed as argument
OWNER = "SaiTejaKatravath"
REPO  = "ASKFIRST"
BRANCH = "main"
# -----------------------

import urllib.request, urllib.error, json

API = f"https://api.github.com/repos/{OWNER}/{REPO}/contents"

headers = {
    "Authorization": f"token {TOKEN}",
    "Accept": "application/vnd.github.v3+json",
    "Content-Type": "application/json"
}

FILES = [
    "main.py",
    "app.py",
    "database.py",
    "requirements.txt",
    ".env.example",
    "vercel.json",
    "api/index.py"
]

def push_file(filepath):
    with open(filepath, "rb") as f:
        content = base64.b64encode(f.read()).decode("utf-8")
    
    # Check if file already exists (to get sha for update)
    url = f"{API}/{filepath}"
    req = urllib.request.Request(url, headers=headers, method="GET")
    sha = None
    try:
        with urllib.request.urlopen(req) as resp:
            data = json.loads(resp.read())
            sha = data.get("sha")
    except:
        pass
    
    body = {
        "message": f"Add {filepath}",
        "content": content,
        "branch": BRANCH
    }
    if sha:
        body["sha"] = sha
    
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req) as resp:
            print(f"✅ Pushed: {filepath}")
    except urllib.error.HTTPError as e:
        print(f"❌ Failed {filepath}: {e.read().decode()}")

for f in FILES:
    if os.path.exists(f):
        push_file(f)
    else:
        print(f"⚠️  Skipping (not found): {f}")

print("\n🎉 DONE! Check https://github.com/SaiTejaKatravath/ASKFIRST")
