"""
Etape 4 - Chiffrement hybride : l'enveloppe numerique.
Prerequis : avoir lance etape3_asymetrique.py (cles de scolarite, ali, sarra).
"""
import json

from crypto_outils import charger_cle_privee, charger_cle_publique, creer_enveloppe, ouvrir_enveloppe

releve = json.dumps({"etudiant": "Ali", "annee": "2025-2026",
                     "notes": {"Blockchain": 15, "IA": 17, "Reseaux": 12, "Securite": 14,
                               "Big Data": 16, "Anglais": 13, "Cloud": 15, "Vision": 14},
                     "moyenne": 14.5, "rang": 7,
                     "appreciation": "Bon semestre, travail regulier ; peut viser plus haut en Reseaux."},
                    ensure_ascii=False)
print("Taille du releve :", len(releve.encode()), "octets : trop long pour RSA seul (~190 octets max)")

# 1) La scolarite fabrique l'enveloppe : destinataires = Ali et la scolarite elle-meme
enveloppe = creer_enveloppe(releve, {"ali": charger_cle_publique("ali"),
                                     "scolarite": charger_cle_publique("scolarite")})
print("\nContenu de l'enveloppe :")
print("  donnees (AES)      :", enveloppe["donnees"][:50], "...")
for nom, cle in enveloppe["cles"].items():
    print(f"  cle AES pour {nom:9}:", cle[:40], "...")

# 2) Ali ouvre l'enveloppe avec SA cle privee
print("\nAli lit         :", ouvrir_enveloppe(enveloppe, "ali", charger_cle_privee("ali")))
print("Scolarite lit   :", ouvrir_enveloppe(enveloppe, "scolarite", charger_cle_privee("scolarite"))[:40], "...")

# 3) Sarra n'est pas destinataire
try:
    ouvrir_enveloppe(enveloppe, "sarra", charger_cle_privee("sarra"))
except PermissionError as e:
    print("Sarra essaie    :", e)
