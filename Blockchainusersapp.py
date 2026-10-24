import io
from contextlib import redirect_stdout
from datetime import datetime

import pandas as pd  # installed together with Streamlit
import streamlit as st

from SimpleBlockchain import Blockchain  # our blockchain from Parts 1 to 3

st.set_page_config(page_title="Blockchain utilisateurs", page_icon="🔗")

# Streamlit re-runs the whole script on every click, so everything that must
# survive between clicks is kept in st.session_state.
if "blockchain" not in st.session_state:
    st.session_state.blockchain = None   # no chain until the form is submitted
if "verif" not in st.session_state:
    # (is_valid, details) of the last verification
    st.session_state.verif = None
if "flash" not in st.session_state:
    st.session_state.flash = None        # one-time message shown after a rerun

CHOICES = ["Oui", "Non"]

st.title("🔗 Blockchain d'utilisateurs")
st.write(
    "Choisissez le nombre d'utilisateurs, saisissez leurs informations, "
    "puis créez, vérifiez et modifiez la blockchain."
)

if st.session_state.flash:
    st.warning(st.session_state.flash)
    st.session_state.flash = None

# ---------------------------------------------------------------
# 1. Create the blockchain (one block per user)
# ---------------------------------------------------------------
st.header("👥 1. Création de la blockchain")
blockchain = st.session_state.blockchain

if blockchain is None:
    n_users = st.number_input(
        "Combien d'utilisateurs ?", min_value=1, max_value=20, value=3, step=1
    )

    with st.form("users_form"):
        entries = []
        for i in range(n_users):
            st.subheader(f"Utilisateur {i + 1}")
            name = st.text_input("Nom", key=f"name_{i}")
            age = st.number_input(
                "Âge", min_value=0, max_value=120, step=1, value=None, key=f"age_{i}"
            )
            id_number = st.text_input(
                "Numéro d'identité (chiffres)", key=f"id_{i}")
            choice = st.radio("Choix", CHOICES,
                              horizontal=True, key=f"choice_{i}")
            entries.append((name, age, id_number, choice))
        submitted = st.form_submit_button("Créer la blockchain")

    if submitted:
        errors = []
        users = []
        seen_ids = set()
        for i, (name, age, id_number, choice) in enumerate(entries, start=1):
            name, id_number = name.strip(), id_number.strip()
            if not name:
                errors.append(f"Utilisateur {i} : le nom est obligatoire.")
            if age is None:
                errors.append(f"Utilisateur {i} : l'âge est obligatoire.")
            if not id_number:
                errors.append(
                    f"Utilisateur {i} : le numéro d'identité est obligatoire.")
            elif not id_number.isdigit():
                errors.append(
                    f"Utilisateur {i} : le numéro d'identité doit contenir uniquement des chiffres.")
            elif id_number in seen_ids:
                errors.append(
                    f"Utilisateur {i} : ce numéro d'identité est déjà utilisé.")
            seen_ids.add(id_number)
            users.append({"Nom": name, "Âge": age,
                         "Numéro ID": id_number, "Choix": choice})

        if errors:
            for message in errors:
                st.error(message)
        else:
            new_chain = Blockchain()
            for user in users:
                new_chain.add_block(user)   # one block per user
            st.session_state.blockchain = new_chain
            st.session_state.verif = None
            st.rerun()
    st.stop()  # nothing else to show until the chain exists

st.success(
    f"Blockchain créée : bloc genesis + {len(blockchain.chain) - 1} utilisateur(s).")
if st.button("🔄 Recommencer"):
    st.session_state.blockchain = None
    st.session_state.verif = None
    st.rerun()

# ---------------------------------------------------------------
# 2. Display the blockchain
# ---------------------------------------------------------------
st.header("📜 2. Contenu de la Blockchain")
for block in blockchain.chain:
    with st.expander(f"Bloc {block.index}"):
        if block.index == 0:
            st.write("Bloc genesis (aucune donnée).")
        else:
            for field, value in block.data.items():
                st.write(f"**{field} :** {value}")
        st.write(f"**Horodatage :** {datetime.fromtimestamp(block.timestamp)}")
        st.write("**Hash précédent :**")
        st.code(block.previous_hash, language=None)
        st.write("**Hash :**")
        st.code(block.hash, language=None)

# ---------------------------------------------------------------
# 3. Results: number of "Oui" and "Non"
# ---------------------------------------------------------------
st.header("📊 3. Résultats : Oui / Non")
# skip the genesis block
user_blocks = blockchain.chain[1:]
yes_count = sum(1 for b in user_blocks if b.data["Choix"] == "Oui")
no_count = sum(1 for b in user_blocks if b.data["Choix"] == "Non")
total = len(user_blocks)

col_yes, col_no, col_total = st.columns(3)
col_yes.metric("Oui", yes_count, f"{yes_count / total:.0%}", delta_color="off")
col_no.metric("Non", no_count, f"{no_count / total:.0%}", delta_color="off")
col_total.metric("Total", total)

chart_data = pd.DataFrame(
    {"Nombre": [yes_count, no_count]}, index=["Oui", "Non"])
st.bar_chart(chart_data, y="Nombre",
             y_label="Nombre d'utilisateurs", x_label="Choix")

# ---------------------------------------------------------------
# 4. Verify the integrity
# ---------------------------------------------------------------
st.header("🧩 4. Vérification de l'intégrité")
if st.button("Vérifier la validité de la blockchain"):
    output = io.StringIO()
    # capture the message printed by is_chain_valid()
    with redirect_stdout(output):
        is_valid = blockchain.is_chain_valid()
    st.session_state.verif = (is_valid, output.getvalue().strip())

if st.session_state.verif is not None:
    is_valid, details = st.session_state.verif
    if is_valid:
        st.success("La blockchain est valide.")
    else:
        st.error("La blockchain n'est pas valide.")
        if details:
            st.code(details, language=None)

# ---------------------------------------------------------------
# 5. Update some data (simulates an attack)
# ---------------------------------------------------------------
st.header("✏️ 5. Modifier des données")
st.caption(
    "La donnée est modifiée sans recalculer le hash du bloc, "
    "comme dans l'attaque du TP. Vérifiez ensuite la blockchain."
)

block_index = st.selectbox(
    "Bloc à modifier",
    [b.index for b in blockchain.chain[1:]],
    format_func=lambda i: f"Bloc {i} — {blockchain.chain[i].data['Nom']}",
)
target = blockchain.chain[block_index]
field = st.selectbox("Champ à modifier", list(target.data.keys()))
old_value = target.data[field]
widget_key = f"new_{block_index}_{field}"

if field == "Âge":
    new_value = st.number_input(
        "Nouvelle valeur", min_value=0, max_value=120, step=1, value=int(old_value), key=widget_key
    )
elif field == "Choix":
    new_value = st.selectbox(
        "Nouvelle valeur", CHOICES, index=CHOICES.index(old_value), key=widget_key
    )
else:
    new_value = st.text_input(
        "Nouvelle valeur", value=str(old_value), key=widget_key)

if st.button("Modifier les données"):
    if isinstance(new_value, str):
        new_value = new_value.strip()
    if new_value == "":
        st.error("La nouvelle valeur ne peut pas être vide.")
    elif field == "Numéro ID" and not new_value.isdigit():
        st.error("Le numéro d'identité doit contenir uniquement des chiffres.")
    elif new_value == old_value:
        st.info("La valeur est identique à l'ancienne : rien n'a changé.")
    else:
        # the stored hash is NOT recalculated
        target.data[field] = new_value
        st.session_state.verif = None
        st.session_state.flash = (
            f"Bloc {block_index} : « {field} » modifié de {old_value} à {new_value}. "
            "Cliquez sur « Vérifier la validité de la blockchain »."
        )
        st.rerun()
