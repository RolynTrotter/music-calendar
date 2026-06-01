"""
Run this once on your local machine to generate token.json.
Then upload token.json alongside credentials.json to your deployment.

Usage:
  python setup_google_auth.py

This is only needed for OAuth credentials (the "Desktop app" flow).
Service account credentials don't need this step.
"""

import json
import sys
from google_auth_oauthlib.flow import InstalledAppFlow
import config

SCOPES = ["https://www.googleapis.com/auth/calendar"]


def main():
    with open(config.GOOGLE_CREDENTIALS_FILE) as f:
        data = json.load(f)

    if data.get("type") == "service_account":
        print("Your credentials.json is a service account — no OAuth setup needed.")
        print("Just make sure you've shared the target calendar with the service account email:")
        print(f"  {data.get('client_email', '(see credentials.json)')}")
        sys.exit(0)

    print("Opening browser for Google authorisation…")
    flow = InstalledAppFlow.from_client_secrets_file(config.GOOGLE_CREDENTIALS_FILE, SCOPES)
    creds = flow.run_local_server(port=0)

    with open(config.GOOGLE_TOKEN_FILE, "w") as f:
        f.write(creds.to_json())

    print(f"Success! Token saved to {config.GOOGLE_TOKEN_FILE}")
    print("Upload that file to your Railway/server deployment alongside credentials.json.")


if __name__ == "__main__":
    main()
