"""
Prepare the secrets of the online deployment (Render).

    python make_render_secrets.py

For each actor it prints the two secret values to paste into its Render service:
- PRIVATE_KEY_B64: its RSA private key (keys/<actor>_private.pem), base64 on one line;
- ACTOR_PASSWORD: a random password to open its web page.

They are also written to render_secrets.txt (ignored by git). Never commit or share this file:
anyone with a private key can sign or decrypt as that actor.
The PUBLIC keys (keys/*_public.pem) are committed: every node needs them to verify and encrypt.
"""
import base64
import secrets

from config import ACTORS, HERE, name_of
from crypto_utils import create_keys, has_keys, key_path


def main():
    lines = []
    for actor in ACTORS:
        if not has_keys(actor):
            create_keys(actor)
        private_b64 = base64.b64encode(key_path(actor, "private").read_bytes()).decode()
        password = secrets.token_urlsafe(9)
        lines += [f"=== {name_of(actor)}  (ACTOR={actor})",
                  f"ACTOR_PASSWORD={password}",
                  f"PRIVATE_KEY_B64={private_b64}", ""]
    out = HERE / "render_secrets.txt"
    out.write_text("\n".join(lines), encoding="utf-8")
    print(f"written {out.name}: for each Render service, paste its ACTOR_PASSWORD and PRIVATE_KEY_B64.")
    print("Keep this file private (it is ignored by git).")


if __name__ == "__main__":
    main()
