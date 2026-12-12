import streamlit as st

from blockchain_pow import Blockchain, difficulty_experiment

st.set_page_config(page_title="Blockchain - Proof of Work", page_icon="⛏️")

# Streamlit re-runs this script on every click: keep the blockchain in the session.
if "blockchain" not in st.session_state:
    st.session_state.blockchain = Blockchain(difficulty=3)
if "experiment" not in st.session_state:
    st.session_state.experiment = None

blockchain = st.session_state.blockchain

# ---------------------------------------------------------------
# Sidebar: difficulty
# ---------------------------------------------------------------
st.sidebar.header("⚙️ Paramètres")
blockchain.difficulty = st.sidebar.slider(
    "Difficulté (nombre de zéros au début du hash)", min_value=1, max_value=6,
    value=blockchain.difficulty,
)
st.sidebar.caption(f"Nombre moyen d'essais : 16^{blockchain.difficulty} = {16 ** blockchain.difficulty:,}")
if blockchain.difficulty >= 6:
    st.sidebar.warning("Difficulté 6 : le minage peut prendre plus d'une minute.")
if st.sidebar.button("Réinitialiser la blockchain"):
    st.session_state.blockchain = Blockchain(difficulty=blockchain.difficulty)
    st.rerun()

# ---------------------------------------------------------------
# Title
# ---------------------------------------------------------------
st.title("⛏️ Blockchain avec preuve de travail")
st.write(
    "Chaque bloc doit être **miné** : on cherche un *nonce* tel que le hash du bloc "
    "commence par un certain nombre de zéros (la difficulté)."
)

# ---------------------------------------------------------------
# Mine a new block
# ---------------------------------------------------------------
st.header("➕ Miner un nouveau bloc")
data = st.text_input("Entrez les données du bloc")

if st.button("Miner et ajouter le bloc"):
    if data.strip():
        with st.spinner(f"Minage en cours (difficulté {blockchain.difficulty})..."):
            block = blockchain.add_block(data)
        st.success(f"Bloc {block.index} miné et ajouté.")
        col1, col2, col3 = st.columns(3)
        col1.metric("Nonce trouvé", f"{block.nonce:,}")
        col2.metric("Difficulté", block.difficulty)
        col3.metric("Temps de minage", f"{block.mining_time:.3f} s")
        st.code(block.hash, language=None)
    else:
        st.warning("Veuillez entrer des données avant de miner un bloc.")

# ---------------------------------------------------------------
# Display the blockchain
# ---------------------------------------------------------------
st.header("📜 Contenu de la Blockchain")

for block in blockchain.chain:
    with st.expander(f"Bloc {block.index}  ·  nonce {block.nonce:,}  ·  difficulté {block.difficulty}"):
        st.write(f"**Données :** {block.data}")
        st.write(f"**Nonce :** {block.nonce:,}")
        st.write(f"**Difficulté :** {block.difficulty}")
        st.write(f"**Temps de minage :** {block.mining_time:.3f} s")
        st.write("**Hash précédent :**")
        st.code(block.previous_hash, language=None)
        st.write("**Hash :**")
        st.code(block.hash, language=None)

# ---------------------------------------------------------------
# Integrity verification
# ---------------------------------------------------------------
st.header("🧩 Vérification de l'intégrité")

if st.button("Vérifier la validité de la blockchain"):
    problem = blockchain.find_problem()
    if problem is None:
        st.success("La blockchain est valide.")
    else:
        st.error(f"La blockchain n'est pas valide. {problem}")

# ---------------------------------------------------------------
# Attack simulation
# ---------------------------------------------------------------
st.header("🕵️ Simuler une attaque")

if len(blockchain.chain) < 2:
    st.info("Minez au moins un bloc pour pouvoir simuler une attaque.")
else:
    target_index = st.selectbox("Bloc à modifier", range(1, len(blockchain.chain)))
    new_data = st.text_input("Nouvelles données", value="CONTENT MODIFICATION")
    recompute = st.checkbox("Recalculer aussi le hash du bloc (sans miner)")

    if st.button("Modifier le bloc"):
        target = blockchain.chain[target_index]
        target.data = new_data
        if recompute:
            target.hash = target.calculate_hash()
        st.warning(f"Bloc {target_index} modifié. Vérifiez à nouveau la blockchain.")

# ---------------------------------------------------------------
# Difficulty experiment
# ---------------------------------------------------------------
st.header("📊 Impact de la difficulté")
st.write("Mine un bloc pour chaque difficulté et compare le nonce et le temps de minage.")

max_difficulty = st.select_slider("Difficulté maximale", options=[3, 4, 5, 6], value=5)
if st.button("Lancer l'expérience"):
    with st.spinner("Minage des blocs de l'expérience..."):
        st.session_state.experiment = difficulty_experiment(max_difficulty)

results = st.session_state.experiment
if results:
    st.dataframe(
        [{
            "Difficulté": r["difficulty"],
            "Nonce trouvé": r["nonce"],
            "Essais attendus (16^d)": r["expected_attempts"],
            "Temps (s)": round(r["seconds"], 3),
            "Hash": r["hash"][:24] + "...",
        } for r in results],
        hide_index=True,
        use_container_width=True,
    )
    speeds = [r["hashes_per_second"] for r in results if r["hashes_per_second"]]
    speed = max(speeds) if speeds else 0
    st.write(
        f"Vitesse mesurée : environ **{speed:,.0f} hash/s**. Chaque zéro supplémentaire rend un "
        "hash valide environ **16 fois plus rare**, donc le temps moyen de minage est multiplié par 16. "
        "Le nonce d'un seul bloc peut être chanceux ou non : c'est la tendance qui compte."
    )
    if speed:
        estimate = 16 ** 8 / speed
        st.write(f"Estimation pour une difficulté de 8 : environ **{estimate / 3600:,.1f} heures**.")
