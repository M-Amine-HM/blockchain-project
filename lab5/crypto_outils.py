"""
Outils cryptographiques du Lab 5.

Utilises par les exemples (etape2, etape3, etape4) et par le projet (node.py, client.py).

- Symetrique : Fernet (AES-128-CBC + HMAC-SHA256), une seule cle secrete.
- Asymetrique : RSA 2048 bits, chiffrement OAEP-SHA256, signature PSS-SHA256.
- Hybride (enveloppe numerique) : les donnees sont chiffrees avec une cle AES
  aleatoire, et cette cle est chiffree en RSA pour chaque destinataire.

Les cles RSA sont des fichiers PEM dans le dossier cles/ :
    cles/<nom>_privee.pem   (SECRETE, reste chez son proprietaire)
    cles/<nom>_publique.pem (peut etre distribuee a tout le monde)
"""
import base64
import os
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa

DOSSIER_CLES = Path(os.environ.get("DOSSIER_CLES", Path(__file__).resolve().parent / "cles"))

_OAEP = padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA256()), algorithm=hashes.SHA256(), label=None)
_PSS = padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.MAX_LENGTH)


def _b64(data: bytes) -> str:
    return base64.b64encode(data).decode()


def _unb64(text) -> bytes:
    return base64.b64decode(text) if isinstance(text, str) else text


# ---------------------------------------------------------------------------
# Chiffrement symetrique
# ---------------------------------------------------------------------------
def generer_cle_symetrique() -> bytes:
    return Fernet.generate_key()


def chiffrer_sym(cle: bytes, texte: str) -> str:
    return Fernet(cle).encrypt(texte.encode()).decode()


def dechiffrer_sym(cle: bytes, chiffre: str) -> str:
    """Leve cryptography.fernet.InvalidToken si la cle est mauvaise."""
    return Fernet(cle).decrypt(chiffre.encode() if isinstance(chiffre, str) else chiffre).decode()


# ---------------------------------------------------------------------------
# Cles RSA
# ---------------------------------------------------------------------------
def chemin_cle(nom: str, type_cle: str, dossier=None) -> Path:
    return Path(dossier or DOSSIER_CLES) / f"{nom}_{type_cle}.pem"


def cle_existe(nom: str, dossier=None) -> bool:
    return chemin_cle(nom, "privee", dossier).exists()


def generer_paire_rsa(nom: str, dossier=None, taille: int = 2048):
    """Cree cles/<nom>_privee.pem et cles/<nom>_publique.pem, et renvoie la cle privee."""
    Path(dossier or DOSSIER_CLES).mkdir(parents=True, exist_ok=True)
    cle_privee = rsa.generate_private_key(public_exponent=65537, key_size=taille)
    chemin_cle(nom, "privee", dossier).write_bytes(cle_privee.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    ))
    chemin_cle(nom, "publique", dossier).write_bytes(cle_privee.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    ))
    return cle_privee


def charger_cle_privee(nom: str, dossier=None):
    return serialization.load_pem_private_key(chemin_cle(nom, "privee", dossier).read_bytes(), password=None)


def charger_cle_publique(nom: str, dossier=None):
    """Leve FileNotFoundError si personne de ce nom n'est connu."""
    return serialization.load_pem_public_key(chemin_cle(nom, "publique", dossier).read_bytes())


def charger_cle_privee_fichier(chemin):
    return serialization.load_pem_private_key(Path(chemin).read_bytes(), password=None)


# ---------------------------------------------------------------------------
# Chiffrement asymetrique RSA (donnees courtes : ~190 octets max avec 2048 bits)
# ---------------------------------------------------------------------------
def chiffrer_rsa(cle_publique, donnees: bytes) -> str:
    """Leve ValueError si les donnees sont trop longues."""
    return _b64(cle_publique.encrypt(donnees, _OAEP))


def dechiffrer_rsa(cle_privee, chiffre) -> bytes:
    """Leve ValueError si ce n'est pas la bonne cle privee."""
    return cle_privee.decrypt(_unb64(chiffre), _OAEP)


# ---------------------------------------------------------------------------
# Signature numerique
# ---------------------------------------------------------------------------
def signer(cle_privee, message: str) -> str:
    return _b64(cle_privee.sign(message.encode(), _PSS, hashes.SHA256()))


def verifier_signature(cle_publique, message: str, signature: str) -> bool:
    try:
        cle_publique.verify(_unb64(signature), message.encode(), _PSS, hashes.SHA256())
        return True
    except (InvalidSignature, ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Chiffrement hybride : l'enveloppe numerique
# ---------------------------------------------------------------------------
def creer_enveloppe(texte: str, destinataires: dict) -> dict:
    """destinataires = {nom: cle_publique}. Renvoie {"donnees": ..., "cles": {nom: cle AES chiffree}}."""
    cle_aes = generer_cle_symetrique()
    return {
        "donnees": chiffrer_sym(cle_aes, texte),
        "cles": {nom: chiffrer_rsa(cle_publique, cle_aes) for nom, cle_publique in destinataires.items()},
    }


def ouvrir_enveloppe(enveloppe: dict, nom: str, cle_privee) -> str:
    """Leve PermissionError si `nom` n'est pas destinataire, ValueError si la cle privee est mauvaise."""
    if nom not in enveloppe["cles"]:
        raise PermissionError(f"{nom} n'est pas destinataire de cette enveloppe")
    cle_aes = dechiffrer_rsa(cle_privee, enveloppe["cles"][nom])
    return dechiffrer_sym(cle_aes, enveloppe["donnees"])
