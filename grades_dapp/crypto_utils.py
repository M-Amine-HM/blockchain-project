"""
Cryptography of the application.

- RSA-2048 key pair per actor: keys/<actor>_private.pem (secret, stays with its owner)
  and keys/<actor>_public.pem (shared: it is the public key directory).
- Digital signatures: RSA-PSS with SHA-256 (integrity and authenticity).
- Hybrid encryption ("digital envelope", confidentiality): the grade is encrypted
  with a random AES key (Fernet = AES-128-CBC + HMAC-SHA256), and that AES key is
  encrypted with RSA-OAEP for each authorized reader.
"""
import base64
import os

from cryptography.exceptions import InvalidSignature
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from config import KEYS_DIR

OAEP = padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)


# ---------------------------------------------------------------------------
# Keys
# ---------------------------------------------------------------------------
def key_path(actor, kind):
    return KEYS_DIR / f"{actor}_{kind}.pem"          # kind: "private" or "public"


def has_keys(actor):
    return key_path(actor, "private").exists() and key_path(actor, "public").exists()


def create_keys(actor):
    KEYS_DIR.mkdir(parents=True, exist_ok=True)
    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    key_path(actor, "private").write_bytes(private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ))
    key_path(actor, "public").write_bytes(private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ))
    return private_key


def load_private_key(actor):
    # Online deployment: the node's private key comes from a secret environment variable,
    # never from a file in the repository
    if os.environ.get("PRIVATE_KEY_B64") and os.environ.get("ACTOR") == actor:
        return serialization.load_pem_private_key(base64.b64decode(os.environ["PRIVATE_KEY_B64"]), password=None)
    return serialization.load_pem_private_key(key_path(actor, "private").read_bytes(), password=None)


def has_private_key(actor):
    return bool(os.environ.get("PRIVATE_KEY_B64") and os.environ.get("ACTOR") == actor) or has_keys(actor)


def load_public_key(actor):
    """Raises FileNotFoundError if the actor is unknown."""
    return serialization.load_pem_public_key(key_path(actor, "public").read_bytes())


# ---------------------------------------------------------------------------
# Signatures
# ---------------------------------------------------------------------------
def sign(private_key, message):
    return base64.b64encode(private_key.sign(message.encode(), PSS, hashes.SHA256())).decode()


def verify(public_key, message, signature):
    try:
        public_key.verify(base64.b64decode(signature), message.encode(), PSS, hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Digital envelope (hybrid encryption)
# ---------------------------------------------------------------------------
def seal(plaintext, readers):
    """readers = {actor: public_key}. Returns {"data": AES ciphertext, "keys": {actor: RSA-encrypted AES key}}."""
    aes_key = Fernet.generate_key()
    return {
        "data": Fernet(aes_key).encrypt(plaintext.encode()).decode(),
        "keys": {actor: base64.b64encode(public_key.encrypt(aes_key, OAEP)).decode()
                 for actor, public_key in readers.items()},
    }


def envelope_key(envelope, actor, private_key):
    """The AES key of the envelope, for `actor`.
    Raises PermissionError if `actor` is not a reader, ValueError if the private key is wrong."""
    if actor not in envelope.get("keys", {}):
        raise PermissionError(f"{actor} is not an authorized reader")
    return private_key.decrypt(base64.b64decode(envelope["keys"][actor]), OAEP)


def open_envelope(envelope, actor, private_key):
    """Decrypt the envelope. Raises PermissionError, ValueError, or
    cryptography.fernet.InvalidToken if the ciphertext was modified."""
    return Fernet(envelope_key(envelope, actor, private_key)).decrypt(envelope["data"].encode()).decode()


def encrypt_with_key(aes_key, plaintext):
    return Fernet(aes_key).encrypt(plaintext.encode()).decode()
