# TP3 : Blockchain distribuée (simulation avec des threads)
#
# Chaque nœud possède sa propre copie de la blockchain. Pour chaque transaction,
# tous les nœuds minent en parallèle (un thread par nœud). Le premier qui trouve
# un hash valide arrête les autres, ajoute le bloc, reçoit la récompense (score)
# et partage sa chaîne : la plus longue chaîne valide l'emporte.
#
# Lancer :  python blockchain_distribuee.py

import copy
import hashlib
import threading
import time

DIFFICULTÉ = 4                  # nombre de zéros au début du hash
VERROU_RÉSULTAT = threading.Lock()  # un seul gagnant même si deux nœuds trouvent en même temps


# ---------------------------------------------------------------
# Partie 1 : classes Bloc et Blockchain
# ---------------------------------------------------------------
class Bloc:
    def __init__(self, index, données, hachage_précédent):
        self.index = index                          # Numéro du bloc dans la chaîne
        self.horodatage = time.time()               # Heure de création du bloc
        self.données = données                      # Contenu du bloc (transactions)
        self.hachage_précédent = hachage_précédent  # Hachage du bloc précédent
        self.nonce = 0                              # Compteur utilisé pour le minage (preuve de travail)
        self.hachage = self.calculer_hachage()      # Calcul du hachage initial du bloc

    def calculer_hachage(self):
        contenu = f"{self.index}{self.horodatage}{self.données}{self.hachage_précédent}{self.nonce}"
        return hashlib.sha256(contenu.encode()).hexdigest()

    def proof_of_work(self, difficulté, stop_event):
        # Boucle jusqu'à ce que le hachage commence par un certain nombre de zéros
        while self.hachage[:difficulté] != "0" * difficulté:
            if stop_event.is_set():   # Un autre nœud a déjà trouvé la solution : arrêter le minage
                return None
            self.nonce += 1           # Incrément du nonce pour générer un nouveau hachage
            self.hachage = self.calculer_hachage()
        return self.hachage           # Retourne le hachage valide trouvé


class Blockchain:
    def __init__(self, difficulté=DIFFICULTÉ):
        self.chaîne = []
        self.difficulté = difficulté
        self.transactions_en_attente = []   # Transactions pas encore incluses dans un bloc
        self.créer_bloc_genèse()

    def créer_bloc_genèse(self):
        genèse = Bloc(0, "Bloc genèse", "0")
        # Horodatage fixe : tous les nœuds créent exactement le même bloc genèse
        genèse.horodatage = 0
        genèse.hachage = genèse.calculer_hachage()
        self.chaîne.append(genèse)

    def dernier_bloc(self):
        return self.chaîne[-1]

    def ajouter_transaction(self, données):
        self.transactions_en_attente.append(données)

    def ajouter_bloc(self, bloc):
        self.chaîne.append(bloc)            # Ajoute le bloc miné à la chaîne
        self.transactions_en_attente = []   # Vide la liste des transactions en attente

    def valide(self):
        for i in range(1, len(self.chaîne)):
            bloc, précédent = self.chaîne[i], self.chaîne[i - 1]
            if bloc.hachage != bloc.calculer_hachage():
                return False    # contenu modifié
            if bloc.hachage_précédent != précédent.hachage:
                return False    # lien cassé
            if not bloc.hachage.startswith("0" * self.difficulté):
                return False    # pas de preuve de travail
        return True


# ---------------------------------------------------------------
# Partie 2 : système compétitif
# ---------------------------------------------------------------
class Node:
    def __init__(self, nom, difficulté=DIFFICULTÉ):
        self.nom = nom                              # Nom du nœud (identifiant)
        self.blockchain = Blockchain(difficulté)    # Chaque nœud possède sa propre copie de la blockchain
        self.noeuds_connectés = []                  # Liste des autres nœuds connectés
        self.score = 0                              # Nombre de blocs minés par ce nœud

    def connecter_a_noeud(self, autre_noeud):
        if autre_noeud is not self and autre_noeud not in self.noeuds_connectés:
            self.noeuds_connectés.append(autre_noeud)

    def partager_blockchain(self):
        # Consensus : la chaîne la plus longue (et valide) l'emporte
        for noeud in self.noeuds_connectés:
            if len(self.blockchain.chaîne) > len(noeud.blockchain.chaîne) and self.blockchain.valide():
                # Copie indépendante : chaque nœud garde SA copie de la blockchain
                # (avec "= self.blockchain", tous les nœuds partageraient le même objet)
                noeud.blockchain = copy.deepcopy(self.blockchain)

    def miner(self, stop_event, résultat):
        bloc_précédent = self.blockchain.dernier_bloc()  # Récupère le dernier bloc
        # Le bloc contient les transactions en attente + la récompense du mineur
        données = list(self.blockchain.transactions_en_attente) + [f"Récompense : 1 jeton pour {self.nom}"]
        bloc = Bloc(len(self.blockchain.chaîne), données, bloc_précédent.hachage)
        hachage_trouvé = bloc.proof_of_work(self.blockchain.difficulté, stop_event)  # Lance le minage
        if hachage_trouvé:
            with VERROU_RÉSULTAT:
                if stop_event.is_set():   # un autre nœud a gagné au même instant
                    return
                stop_event.set()          # Signale aux autres threads d'arrêter (bloc trouvé)
                résultat["bloc"] = bloc   # Enregistre le bloc trouvé
                résultat["noeud"] = self  # Enregistre le nœud gagnant
            print(f"{self.nom} a miné le bloc : {bloc.index} (nonce {bloc.nonce})")

    def ajouter_et_miner_transaction(self, données):
        # La transaction est diffusée à tous les nœuds pour que chacun puisse la miner
        tous_les_noeuds = [self] + self.noeuds_connectés  # Tous les nœuds participant au minage
        for noeud in tous_les_noeuds:
            noeud.blockchain.ajouter_transaction(données)

        stop_event = threading.Event()  # Signal d'arrêt partagé entre threads
        résultat = {}                   # Bloc et nœud gagnant
        threads = []

        # Démarre le minage sur tous les nœuds en parallèle
        for noeud in tous_les_noeuds:
            t = threading.Thread(target=noeud.miner, args=(stop_event, résultat))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()  # Attend que tous les threads se terminent

        # Le premier nœud à trouver le bloc le diffuse
        gagnant = résultat["noeud"]
        bloc_valide = résultat["bloc"]
        gagnant.score += 1
        gagnant.blockchain.ajouter_bloc(bloc_valide)
        gagnant.partager_blockchain()
        print(f"{gagnant.nom} obtient un score de {gagnant.score}.")
        return gagnant


# ---------------------------------------------------------------
# Partie 3 : simulation et tests
# ---------------------------------------------------------------
def afficher_chaîne(noeud):
    print(f"\nBlockchain de {noeud.nom} :")
    for bloc in noeud.blockchain.chaîne:
        print(f"  Bloc {bloc.index} | nonce {bloc.nonce:>7} | hash {bloc.hachage[:16]}... "
              f"| précédent {bloc.hachage_précédent[:16]}...")
        print(f"      données : {bloc.données}")


if __name__ == "__main__":
    # 3.1 Réseau de 3 nœuds entièrement maillé
    noeuds = [Node("Nœud A"), Node("Nœud B"), Node("Nœud C")]
    for noeud in noeuds:
        for autre in noeuds:
            noeud.connecter_a_noeud(autre)
    print("Réseau créé :")
    for noeud in noeuds:
        print(f"  {noeud.nom} connecté à {[n.nom for n in noeud.noeuds_connectés]}")

    # 3.2 Transactions venant de plusieurs nœuds différents
    transactions = [
        (noeuds[0], "Alice envoie 10 jetons à Bob"),
        (noeuds[1], "Bob envoie 4 jetons à Charlie"),
        (noeuds[2], "Charlie envoie 2 jetons à Alice"),
        (noeuds[0], "Alice envoie 1 jeton à Dave"),
        (noeuds[1], "Dave envoie 3 jetons à Bob"),
        (noeuds[2], "Bob envoie 5 jetons à Alice"),
    ]
    for émetteur, transaction in transactions:
        print(f"\n--- {émetteur.nom} soumet : {transaction}")
        émetteur.ajouter_et_miner_transaction(transaction)

    afficher_chaîne(noeuds[0])

    # 3.3 Scores finaux
    print("\nScores finaux :")
    for noeud in noeuds:
        print(f"  {noeud.nom} : {noeud.score} bloc(s) miné(s)")

    # 3.4 Vérifications
    print("\nVérifications :")
    longueurs = [len(n.blockchain.chaîne) for n in noeuds]
    même_longueur = len(set(longueurs)) == 1
    print(f"  [{'OK' if même_longueur else 'ÉCHEC'}] Toutes les chaînes ont la même longueur : {longueurs}")

    toutes_valides = all(n.blockchain.valide() for n in noeuds)
    print(f"  [{'OK' if toutes_valides else 'ÉCHEC'}] Toutes les blockchains sont valides")

    mêmes_blocs = len({n.blockchain.dernier_bloc().hachage for n in noeuds}) == 1
    print(f"  [{'OK' if mêmes_blocs else 'ÉCHEC'}] Tous les nœuds ont le même dernier bloc")

    blocs_minés = longueurs[0] - 1  # sans le bloc genèse
    somme_scores = sum(n.score for n in noeuds)
    print(f"  [{'OK' if somme_scores == blocs_minés else 'ÉCHEC'}] Somme des scores ({somme_scores}) "
          f"= nombre de blocs minés hors genèse ({blocs_minés})")

    # Bonus : une attaque sur la copie d'un nœud est détectée
    print("\nAttaque : modification du bloc 1 dans la copie du Nœud B")
    noeuds[1].blockchain.chaîne[1].données = ["Bob reçoit 1000 jetons"]
    print(f"  Blockchain du Nœud B valide ? {noeuds[1].blockchain.valide()}")
    print(f"  Blockchain du Nœud A valide ? {noeuds[0].blockchain.valide()} (copie indépendante, intacte)")
