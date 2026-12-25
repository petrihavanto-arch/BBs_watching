import os

import requests
from collections import Counter
import time
from dotenv import load_dotenv
load_dotenv()

# Configuration
RAM_DISK = os.getenv("RAM_DISK")
# The URL of your Raspberry Pi Flask server
SERVER_URL = os.getenv("SERVER_URL")
SERVER_PORT = os.getenv("SERVER_PORT")

def get_remote_inventory():
    try:
        response = requests.get(SERVER_URL)
        response.raise_for_status()  # Check for errors

        # 1. Get data as a standard dictionary
        data_dict = response.json()

        # 2. Convert back to a Counter object
        remote_inventory = Counter(data_dict)

        return remote_inventory
    except Exception as e:
        print(f"Error connecting to server: {e}")
        return None

# --- Example Usage ---
if __name__ == "__main__":
    print("Fetching remote inventory...")
    inv = get_remote_inventory()

    if inv:
        print(f"Total objects: {sum(inv.values())}")
        print(f"Boxes detected: {inv['box']}") # Returns 0 if no boxes
        print(inv)

        # You can now do Counter math!
        # new_items = inv - previous_inv
