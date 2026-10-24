from datetime import datetime

import streamlit as st

from SimpleBlockchain import Blockchain  # our blockchain from Parts 1 to 3

st.set_page_config(page_title="Blockchain simple", page_icon="🔗")

# Streamlit re-runs this whole script on every click, so a normal variable would
# be reset each time. st.session_state keeps the blockchain alive between runs.
if "blockchain" not in st.session_state:
    st.session_state.blockchain = Blockchain()

blockchain = st.session_state.blockchain

# ---------------------------------------------------------------
# Title
# ---------------------------------------------------------------
st.title("🔗 Simulation d'une Blockchain simple")
st.write(
    "Interface Streamlit interactive pour visualiser la création "
    "et la vérification d'une blockchain."
)

# ---------------------------------------------------------------
# Add a new block
# ---------------------------------------------------------------
st.header("➕ Ajouter un nouveau bloc")
data = st.text_input("Entrez les données du bloc")

if st.button("Ajouter le bloc"):
    if data.strip():
        blockchain.add_block(data)
        st.success(f"Bloc {len(blockchain.chain) - 1} ajouté avec succès.")
    else:
        st.warning("Veuillez entrer des données avant d'ajouter un bloc.")

# ---------------------------------------------------------------
# Display the blockchain
# ---------------------------------------------------------------
st.header("📜 Contenu de la Blockchain")

for block in blockchain.chain:
    with st.expander(f"Bloc {block.index}"):
        st.write(f"**Index :** {block.index}")
        st.write(f"**Données :** {block.data}")
        st.write(f"**Horodatage :** {datetime.fromtimestamp(block.timestamp)}")
        st.write("**Hash précédent :**")
        st.code(block.previous_hash, language=None)
        st.write("**Hash :**")
        st.code(block.hash, language=None)

# ---------------------------------------------------------------
# Integrity verification
# ---------------------------------------------------------------
st.header("🧩 Vérification de l'intégrité")

if st.button("Vérifier la validité de la blockchain"):
    if blockchain.is_chain_valid():
        st.success("La blockchain est valide.")
    else:
        st.error("La blockchain n'est pas valide.")
