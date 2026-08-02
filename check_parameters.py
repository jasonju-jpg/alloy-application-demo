import json
import os
import sys

import requests
from dotenv import load_dotenv

load_dotenv()

ALLOY_PARAMETERS_URL = "https://sandbox.alloy.co/v1/parameters/"

workflow_token = os.getenv("ALLOY_WORKFLOW_TOKEN")
workflow_secret = os.getenv("ALLOY_WORKFLOW_SECRET")


def main():
    if not workflow_token or not workflow_secret:
        print(
            "ERROR: Alloy credentials were not found. "
            "Check your .env file."
        )
        sys.exit(1)

    print("Requesting workflow parameters from Alloy sandbox...")

    try:
        response = requests.get(
            ALLOY_PARAMETERS_URL,
            auth=(workflow_token, workflow_secret),
            headers={
                "Accept": "application/json",
            },
            timeout=15,
        )
    except requests.Timeout:
        print("ERROR: The Alloy request timed out.")
        sys.exit(1)
    except requests.RequestException as error:
        print(f"ERROR: Could not connect to Alloy: {error}")
        sys.exit(1)

    print(f"HTTP status: {response.status_code}")

    try:
        response_data = response.json()
    except ValueError:
        print("ERROR: Alloy returned a non-JSON response.")
        print(response.text)
        sys.exit(1)

    if not response.ok:
        print("Alloy returned an error:")
        print(json.dumps(response_data, indent=2))
        sys.exit(1)

    with open("parameters.json", "w", encoding="utf-8") as output_file:
        json.dump(response_data, output_file, indent=2)

    print("Success.")
    print("The response was saved to parameters.json.")
    print()
    print(json.dumps(response_data, indent=2))


if __name__ == "__main__":
    main()