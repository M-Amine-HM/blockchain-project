import io
from contextlib import redirect_stdout

import pandas as pd  # installed together with Streamlit
import streamlit as st

from SimpleBlockchain import Blockchain  # our blockchain from Parts 1 to 3

MAX_USERS = 10          # keeps the whole page on one screen
CHOICES = ["Oui", "Non"]
# relative widths: name, age, id number, choice
FORM_COLUMNS = [3, 1.3, 2.5, 2]

st.set_page_config(page_title="Blockchain utilisateurs",
                   page_icon="🔗", layout="wide")

# Compact layout: less padding and smaller gaps, so everything fits without scrolling.
st.markdown(
    """
    <style>
    .block-container {padding-top: 3rem; padding-bottom: 0.5rem;}
    div[data-testid="stVerticalBlock"] {gap: 0.5rem;}
    h1 {padding: 0; font-size: 1.7rem;}
    </style>
    """,
    unsafe_allow_html=True,
)

# Streamlit re-runs the whole script on every click, so everything that must
# survive between clicks is kept in st.session_state.
if "blockchain" not in st.session_state:
    st.session_state.blockchain = None   # no chain until the form is submitted
if "verif" not in st.session_state:
    # (is_valid, details) of the last verification
    st.session_state.verif = None
if "flash" not in st.session_state:
    st.session_state.flash = None        # one-time message shown after a rerun

if st.session_state.flash:
    st.toast(st.session_state.flash, icon="⚠️")
    st.session_state.flash = None

blockchain = st.session_state.blockchain

# ---------------------------------------------------------------
# Title row
# ---------------------------------------------------------------
title_col, reset_col = st.columns([6, 1], vertical_alignment="center")
title_col.title("🔗 Blockchain d'utilisateurs")
if blockchain is not None and reset_col.button("🔄 Recommencer", use_container_width=True):
    st.session_state.blockchain = None
    st.session_state.verif = None
    st.rerun()

# ---------------------------------------------------------------
# Step 1: choose the number of users and create the blockchain
# ---------------------------------------------------------------
if blockchain is None:
    n_users = st.columns([1, 4])[0].number_input(
        "Combien d'utilisateurs ?", min_value=1, max_value=MAX_USERS, value=3, step=1
    )

    with st.form("users_form", border=False):
        header = st.columns(FORM_COLUMNS)
        for col, label in zip(header, ["Nom", "Âge", "Numéro d'identité (chiffres)", "Choix"]):
            col.markdown(f"**{label}**")

        entries = []
        for i in range(n_users):
            c_name, c_age, c_id, c_choice = st.columns(FORM_COLUMNS)
            name = c_name.text_input(
                "Nom", key=f"name_{i}", label_visibility="collapsed",
                placeholder=f"Utilisateur {i + 1}",
            )
            age = c_age.number_input(
                "Âge", min_value=0, max_value=120, step=1, value=None, key=f"age_{i}",
                label_visibility="collapsed", placeholder="Âge",
            )
            id_number = c_id.text_input(
                "Numéro d'identité", key=f"id_{i}", label_visibility="collapsed",
                placeholder="Numéro d'identité",
            )
            choice = c_choice.radio(
                "Choix", CHOICES, horizontal=True, key=f"choice_{i}",
                label_visibility="collapsed",
            )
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
            st.error("\n".join(f"- {message}" for message in errors))
        else:
            new_chain = Blockchain()
            for user in users:
                new_chain.add_block(user)   # one block per user
            st.session_state.blockchain = new_chain
            st.session_state.verif = None
            st.rerun()
    st.stop()  # nothing else to show until the chain exists

# ---------------------------------------------------------------
# Step 2: one-screen dashboard (table | results | controls)
# ---------------------------------------------------------------
col_chain, col_results, col_controls = st.columns([5, 3, 3])
user_blocks = blockchain.chain[1:]          # skip the genesis block

# --- Blockchain table ---
with col_chain:
    st.markdown("**📜 Blockchain**")
    rows = []
    for block in blockchain.chain:
        data = block.data if block.index else {}
        rows.append({
            "Bloc": block.index,
            "Nom": data.get("Nom", "genesis"),
            "Âge": str(data.get("Âge", "")),
            "Numéro ID": data.get("Numéro ID", ""),
            "Choix": data.get("Choix", ""),
            "Hash": block.hash[:10] + "…",
            "Hash précédent": block.previous_hash[:10] + "…" if block.index else "0",
        })
    st.dataframe(
        pd.DataFrame(rows),
        hide_index=True,
        use_container_width=True,
        height=35 * (len(rows) + 1) + 3,   # header + one 35px row per block
    )
    st.caption("Le « Hash précédent » d'un bloc est le « Hash » du bloc d'avant.")

# --- Results: number of Oui / Non ---
with col_results:
    st.markdown("**📊 Résultats : Oui / Non**")
    yes_count = sum(1 for b in user_blocks if b.data["Choix"] == "Oui")
    no_count = sum(1 for b in user_blocks if b.data["Choix"] == "Non")
    total = len(user_blocks)

    m_yes, m_no, m_total = st.columns(3)
    m_yes.metric(f"Oui ({yes_count / total:.0%})", yes_count)
    m_no.metric(f"Non ({no_count / total:.0%})", no_count)
    m_total.metric("Total", total)

    chart_data = pd.DataFrame(
        {"Nombre": [yes_count, no_count]}, index=["Oui", "Non"])
    st.bar_chart(chart_data, y="Nombre", y_label="Utilisateurs",
                 x_label="Choix", height=230)

# --- Verification and update ---
with col_controls:
    st.markdown("**🧩 Vérification de l'intégrité**")
    if st.button("Vérifier la validité de la blockchain", use_container_width=True):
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
            st.error(f"La blockchain n'est pas valide. {details}")

    st.markdown("**✏️ Modifier des données**")
    pick_block, pick_field = st.columns(2)
    block_index = pick_block.selectbox(
        "Bloc",
        [b.index for b in user_blocks],
        format_func=lambda i: f"{i} · {blockchain.chain[i].data['Nom']}",
    )
    target = blockchain.chain[block_index]
    field = pick_field.selectbox("Champ", list(target.data.keys()))
    old_value = target.data[field]
    widget_key = f"new_{block_index}_{field}"

    if field == "Âge":
        new_value = st.number_input(
            "Nouvelle valeur", min_value=0, max_value=120, step=1,
            value=int(old_value), key=widget_key,
        )
    elif field == "Choix":
        new_value = st.selectbox(
            "Nouvelle valeur", CHOICES, index=CHOICES.index(old_value), key=widget_key
        )
    else:
        new_value = st.text_input(
            "Nouvelle valeur", value=str(old_value), key=widget_key)

    if st.button("Modifier les données", use_container_width=True):
        if isinstance(new_value, str):
            new_value = new_value.strip()
        if new_value == "":
            st.error("La nouvelle valeur ne peut pas être vide.")
        elif field == "Numéro ID" and not new_value.isdigit():
            st.error("Le numéro d'identité doit contenir uniquement des chiffres.")
        elif new_value == old_value:
            st.info("Valeur identique : rien n'a changé.")
        else:
            # the stored hash is NOT recalculated
            target.data[field] = new_value
            st.session_state.verif = None
            st.session_state.flash = (
                f"Bloc {block_index} : « {field} » modifié ({old_value} → {new_value}). "
                "Cliquez sur « Vérifier »."
            )
            st.rerun()
