"""
find_ig_id.py - helper script to automatically find your Instagram Business Account ID using your token.
"""
import json
import os
import urllib.request

token = input("Paste your IG_TOKEN here: ").strip()

urls = [
    f"https://graph.facebook.com/v25.0/me?access_token={token}",
    f"https://graph.facebook.com/v25.0/me/accounts?access_token={token}",
    f"https://graph.facebook.com/v25.0/me/accounts?fields=instagram_business_account,name&access_token={token}",
    f"https://graph.facebook.com/v25.0/me?fields=instagram_accounts&access_token={token}"
]

for url in urls:
    print("\n--- Trying endpoint:", url.split("?")[0], "---")
    try:
        req = urllib.request.Request(url)
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.loads(r.read())
            print(json.dumps(data, indent=2, ensure_ascii=False))
    except Exception as e:
        print("Error:", e)
