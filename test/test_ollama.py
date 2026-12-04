
import json
import urllib.request

url = "http://localhost:11434/api/chat"

data = {
    "model": "qwen2.5:1.5b",
    "messages": [
        {
            "role": "user",
            "content": "Introduce yourself as Nexus's AI brain."
        }
    ],
    "stream": False
}

request = urllib.request.Request(
    url,
    data=json.dumps(data).encode("utf-8"),
    headers={"Content-Type": "application/json"},
    method="POST"
)

try:
    with urllib.request.urlopen(request) as response:
        result = json.loads(response.read().decode("utf-8"))

    print("\nNexus AI:", result["message"]["content"])

except Exception as error:
    print("Connection failed:", error)
