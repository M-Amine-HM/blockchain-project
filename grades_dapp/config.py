"""
Configuration shared by every node: the actors, their ports and the consensus settings.

Each actor runs its own node (its own Flask server and its own copy of the blockchain).
"""
import os
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA_DIR = HERE / "data"      # each node saves its copy of the blockchain here
KEYS_DIR = HERE / "keys"      # RSA key pairs (the *_public.pem files act as the public key directory)

HOST = "127.0.0.1"
DIFFICULTY = 4                # proof of work: the block hash must start with 4 zeros

# actor id -> display name, role, port of its node
ACTORS = {
    "teacher":         {"name": "Teacher",         "role": "teacher",   "port": 5001},
    "mohamed_elamine": {"name": "Mohamed ElAmine", "role": "student",   "port": 5002},
    "sami":            {"name": "Sami",            "role": "student",   "port": 5003},
    "registrar":       {"name": "Registrar",       "role": "registrar", "port": 5004},
    "dean":            {"name": "Dean",            "role": "dean",      "port": 5005},
}

COURSES = ["Blockchain", "Artificial Intelligence", "Networks", "Security", "Big Data"]


def _node_urls():
    """Online deployment (Render): NODE_URLS="teacher=https://...,sami=https://...".
    Without it, every node runs on this computer: http://127.0.0.1:<port>."""
    urls = {}
    for item in os.environ.get("NODE_URLS", "").split(","):
        if "=" in item:
            actor, url = item.split("=", 1)
            urls[actor.strip()] = url.strip().rstrip("/")
    return urls


NODE_URLS = _node_urls()


def address_of(actor):
    return NODE_URLS.get(actor) or f"http://{HOST}:{ACTORS[actor]['port']}"


def name_of(actor):
    return ACTORS.get(actor, {}).get("name", actor)


def actors_with_role(role):
    return [actor for actor, info in ACTORS.items() if info["role"] == role]
