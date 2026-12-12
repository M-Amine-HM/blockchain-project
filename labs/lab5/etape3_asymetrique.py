"""
Etape 3 - Chiffrement asymetrique RSA : cle publique (pour chiffrer) / cle privee (pour dechiffrer).
"""
from crypto_outils import (charger_cle_privee, charger_cle_publique, chiffrer_rsa, dechiffrer_rsa,
                           generer_paire_rsa, signer, verifier_signature)

# 1) Chaque acteur cree sa paire de cles (enregistree dans le dossier cles/)
for nom in ["scolarite", "ali", "sarra"]:
    generer_paire_rsa(nom)
    print(f"Paire de cles creee : cles/{nom}_privee.pem (SECRETE) et cles/{nom}_publique.pem")

# 2) La scolarite chiffre un message avec la cle PUBLIQUE d'Ali
message = "Ali : Blockchain 15/20"
chiffre = chiffrer_rsa(charger_cle_publique("ali"), message.encode())
print("\nMessage chiffre pour Ali :", chiffre[:60], "...")

# 3) Seul Ali, avec sa cle PRIVEE, peut le lire
print("Ali dechiffre            :", dechiffrer_rsa(charger_cle_privee("ali"), chiffre).decode())
try:
    dechiffrer_rsa(charger_cle_privee("sarra"), chiffre)
except ValueError:
    print("Sarra essaie             : dechiffrement IMPOSSIBLE")

# 4) Limite de RSA : il ne chiffre que des donnees courtes
try:
    chiffrer_rsa(charger_cle_publique("ali"), ("x" * 300).encode())
except ValueError:
    print("\nRSA refuse 300 octets : il est limite a ~190 octets avec une cle 2048 bits.")
    print("-> Un releve complet est trop long : solution HYBRIDE (etape 4).")

# 5) Rappel : la signature (cle PRIVEE pour signer, cle PUBLIQUE pour verifier)
sig = signer(charger_cle_privee("scolarite"), message)
pub = charger_cle_publique("scolarite")
print("\nSignature de la scolarite valide ?        ", verifier_signature(pub, message, sig))
print("Meme signature sur un message modifie ?   ", verifier_signature(pub, "Ali : Blockchain 20/20", sig))
