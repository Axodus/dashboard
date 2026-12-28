import re

import streamlit as st

from frontend.st_utils import backend_fragment, get_backend_api_client, initialize_st_page

initialize_st_page(title="Credentials", icon="🔑")

# Page content
NUM_COLUMNS = 4


def get_all_connectors_config_map():
    connectors = get_backend_api_client().connectors.list_connectors()
    config_map_dict = {}
    for connector_name in connectors:
        try:
            config_map = get_backend_api_client().connectors.get_config_map(connector_name=connector_name)
            config_map_dict[connector_name] = config_map
        except Exception as e:
            st.warning(f"Could not get config map for {connector_name}: {e}")
            config_map_dict[connector_name] = []
    return config_map_dict


all_connector_config_map = get_all_connectors_config_map()


@st.fragment
@backend_fragment
def accounts_section():
    # Get fresh accounts list
    accounts = get_backend_api_client().accounts.list_accounts()

    if accounts:
        n_accounts = len(accounts)
        # Ensure master_account is first, but handle if it doesn't exist
        if "master_account" in accounts:
            accounts.remove("master_account")
            accounts.insert(0, "master_account")
        for i in range(0, n_accounts, NUM_COLUMNS):
            cols = st.columns(NUM_COLUMNS)
            for j, account in enumerate(accounts[i:i + NUM_COLUMNS]):
                with cols[j]:
                    st.subheader(f"🏦  {account}")
                    credentials = get_backend_api_client().accounts.list_account_credentials(account)
                    st.json(credentials)
    else:
        st.write("No accounts available.")

    st.markdown("---")

    # Account management actions
    c1, c2, c3 = st.columns([1, 1, 1])
    with c1:
        # Section to create a new account
        st.header("Create a New Account")
        new_account_name = st.text_input("New Account Name")
        if st.button("Create Account"):
            new_account_name = new_account_name.replace(" ", "_")
            if new_account_name:
                if new_account_name in accounts:
                    st.warning(f"Account {new_account_name} already exists.")
                    st.stop()
                elif new_account_name == "" or all(char == "_" for char in new_account_name):
                    st.warning("Please enter a valid account name.")
                    st.stop()
                response = get_backend_api_client().accounts.add_account(new_account_name)
                st.write(response)
                st.rerun()
            else:
                st.write("Please enter an account name.")

    with c2:
        # Section to delete an existing account
        st.header("Delete an Account")
        delete_account_name = st.selectbox("Select Account to Delete",
                                           options=accounts if accounts else ["No accounts available"], )
        if st.button("Delete Account"):
            if delete_account_name and delete_account_name != "No accounts available":
                response = get_backend_api_client().accounts.delete_account(delete_account_name)
                st.warning(response)
                st.rerun()
            else:
                st.write("Please select a valid account.")

    with c3:
        # Section to delete a credential from an existing account
        st.header("Delete Credential")
        delete_account_cred_name = st.selectbox("Select the credentials account",
                                                options=accounts if accounts else ["No accounts available"], )
        credentials_data = (
            get_backend_api_client().accounts.list_account_credentials(delete_account_cred_name) if accounts else []
        )
        # Handle different possible return formats
        if isinstance(credentials_data, list):
            # If it's a list of strings in format "connector.key"
            if credentials_data and isinstance(credentials_data[0], str):
                creds_for_account = [credential.split(".")[0] for credential in credentials_data]
            # If it's a list of dicts, extract connector names
            elif credentials_data and isinstance(credentials_data[0], dict):
                creds_for_account = list(
                    set([cred.get('connector', cred.get('connector_name', '')) for cred in credentials_data if
                         cred.get('connector') or cred.get('connector_name')]))
            else:
                creds_for_account = []
        elif isinstance(credentials_data, dict):
            # If it's a dict with connectors as keys
            creds_for_account = list(credentials_data.keys())
        else:
            creds_for_account = []
        delete_cred_name = st.selectbox("Select a Credential to Delete",
                                        options=creds_for_account if creds_for_account else [
                                            "No credentials available"])
        if st.button("Delete Credential"):
            if (delete_account_cred_name and delete_account_cred_name != "No accounts available") and \
                    (delete_cred_name and delete_cred_name != "No credentials available"):
                response = get_backend_api_client().accounts.delete_credential(delete_account_cred_name, delete_cred_name)
                st.warning(response)
                st.rerun()
            else:
                st.write("Please select a valid account.")

    return accounts


accounts = accounts_section()

st.markdown("---")


def credential_error_message(connector_name, exc):
    status = getattr(exc, "status", None)
    detail = getattr(exc, "message", "")
    if (status == 400 and connector_name.startswith("binance") and
            isinstance(detail, str) and re.search(r"(?<![0-9])-2015(?![0-9])", detail)):
        return ("A Binance recusou a validação (código -2015). Confira se a chave e o segredo "
                "correspondem ao ambiente do conector, se o IP de saída do backend está autorizado "
                "e se a chave tem acesso ao produto selecionado.")
    if status:
        return f"Falha ao cadastrar credenciais (HTTP {status})."
    return "Falha na comunicação. Confira o cadastro antes de tentar novamente."


def submit_credentials(account_name, connector_name, config_inputs):
    if not config_inputs or any(not value.strip() for value in config_inputs.values()):
        st.warning("Preencha os campos do conector antes de enviar.")
        return
    try:
        response = get_backend_api_client().accounts.add_credential(account_name, connector_name, config_inputs)
    except Exception as exc:
        st.error(credential_error_message(connector_name, exc))
        return
    if not response or (isinstance(response, dict) and response.get("status") in ("error", "failed")):
        st.error("O backend não confirmou o cadastro.")
        return
    st.session_state["credential_saved"] = connector_name
    st.rerun()


if saved := st.session_state.pop("credential_saved", None):
    st.success(f"Credenciais de {saved} cadastradas.")


# Section to add credentials
@st.fragment
@backend_fragment
def add_credentials_section():
    st.header("Add Credentials")
    if not accounts:
        st.info("Crie uma conta antes de cadastrar credenciais.")
        return
    c1, c2 = st.columns([1, 1])
    with c1:
        account_name = st.selectbox("Select Account", options=accounts if accounts else ["No accounts available"])
    with c2:
        all_connectors = list(all_connector_config_map.keys())
        binance_perpetual_index = all_connectors.index(
            "binance_perpetual") if "binance_perpetual" in all_connectors else None
        connector_name = st.selectbox("Select Connector", options=all_connectors, index=binance_perpetual_index)
        config_map = all_connector_config_map.get(connector_name, [])

    st.write(f"Configuration Map for {connector_name}:")
    config_inputs = {}

    # Custom logic for XRPL connector
    if connector_name == "xrpl":
        # Define custom XRPL fields with default values
        xrpl_fields = {
            "xrpl_secret_key": "",
            "wss_node_urls": "wss://xrplcluster.com,wss://s1.ripple.com,wss://s2.ripple.com",
        }

        # Display XRPL-specific fields
        for field, default_value in xrpl_fields.items():
            if field == "xrpl_secret_key":
                config_inputs[field] = st.text_input(field, type="password", key=f"{connector_name}_{field}")
            else:
                config_inputs[field] = st.text_input(field, value=default_value, key=f"{connector_name}_{field}")

        if st.button("Submit Credentials"):
            submit_credentials(account_name, connector_name, config_inputs)
    else:
        # Default behavior for other connectors
        cols = st.columns(NUM_COLUMNS)
        for i, config in enumerate(config_map):
            with cols[i % (NUM_COLUMNS - 1)]:
                config_inputs[config] = st.text_input(config, type="password", key=f"{connector_name}_{config}")

        with cols[-1]:
            if st.button("Submit Credentials"):
                submit_credentials(account_name, connector_name, config_inputs)


add_credentials_section()
