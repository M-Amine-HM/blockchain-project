"""
Etape 2 - Chiffrement symetrique : une seule cle pour chiffrer ET dechiffrer.
"""
from cryptography.fernet import InvalidToken

from crypto_outils import chiffrer_sym, dechiffrer_sym, generer_cle_symetrique

releve = '{"etudiant": "Ali", "Blockchain": 15, "IA": 17, "Reseaux": 12}'

# 1) La scolarite cree une cle secrete et chiffre le releve
cle = generer_cle_symetrique()
chiffre = chiffrer_sym(cle, releve)
print("Cle secrete     :", cle.decode())
print("Releve chiffre  :", chiffre[:60], "...")

# 2) Avec la bonne cle, on retrouve le releve
print("Dechiffre       :", dechiffrer_sym(cle, chiffre))

# 3) Avec une autre cle : impossible
try:
    dechiffrer_sym(generer_cle_symetrique(), chiffre)
except InvalidToken:
    print("Mauvaise cle    : dechiffrement IMPOSSIBLE")

# 4) Le probleme
print("\nProbleme : pour qu'Ali lise son releve, il faut lui ENVOYER la cle secrete.")
print("Si on l'envoie sur le reseau, n'importe qui peut l'intercepter.")
print("-> Solution : le chiffrement ASYMETRIQUE (etape 3).")
