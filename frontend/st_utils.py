import inspect
import os.path
from functools import wraps
from pathlib import Path
from typing import Optional, Union

import pandas as pd
import streamlit as st
import streamlit_authenticator as stauth
import yaml
from streamlit.commands.page_config import InitialSideBarState, Layout
from yaml import SafeLoader

from CONFIG import AUTH_SYSTEM_ENABLED
from frontend.pages.permissions import main_page, private_pages, public_pages


def initialize_st_page(title: Optional[str] = None, icon: str = "🤖", layout: Layout = 'wide',
                       initial_sidebar_state: InitialSideBarState = "expanded",
                       show_readme: bool = True):
    st.set_page_config(
        page_title=title,
        page_icon=icon,
        layout=layout,
        initial_sidebar_state=initial_sidebar_state
    )

    # Add page title
    if title:
        st.title(title)

    # Get caller frame info safely
    frame: Optional[Union[inspect.FrameInfo, inspect.Traceback]] = None
    try:
        caller_frame = inspect.currentframe()
        if caller_frame is not None:
            caller_frame = caller_frame.f_back
            if caller_frame is not None:
                frame = inspect.getframeinfo(caller_frame)
    except Exception:
        pass

    if frame is not None and show_readme:
        current_directory = Path(os.path.dirname(frame.filename))
        readme_path = current_directory / "README.md"
        if readme_path.exists():
            with st.expander("About This Page"):
                st.write(readme_path.read_text())
        else:
            # Only show expander if README exists
            pass


def download_csv_button(df: pd.DataFrame, filename: str, key: str):
    csv = df.to_csv(index=False).encode('utf-8')
    return st.download_button(
        label="Download CSV",
        data=csv,
        file_name=f"{filename}.csv",
        mime="text/csv",
        key=key
    )


def style_metric_cards():
    # Removed custom metric styling to use default Streamlit styling
    pass


def private_dev():
    return st.get_option("server.address") == "127.0.0.1" and (
        not AUTH_SYSTEM_ENABLED or st.session_state.get("authentication_status") is True
    )


def interface_text(english, portuguese):
    return portuguese if private_dev() else english


def get_backend_api_client(*, optional=False):

    from hummingbot_api_client import SyncHummingbotAPIClient

    from CONFIG import BACKEND_API_HOST, BACKEND_API_PASSWORD, BACKEND_API_PORT, BACKEND_API_USERNAME

    # Use Streamlit session state to store singleton instance
    if 'backend_api_client' not in st.session_state or st.session_state.backend_api_client is None:
        try:
            # Create and enter the client context
            # Ensure URL has proper protocol
            if not BACKEND_API_HOST.startswith(('http://', 'https://')):
                base_url = f"http://{BACKEND_API_HOST}:{BACKEND_API_PORT}"
            else:
                base_url = f"{BACKEND_API_HOST}:{BACKEND_API_PORT}"

            client = SyncHummingbotAPIClient(
                base_url=base_url,
                username=BACKEND_API_USERNAME,
                password=BACKEND_API_PASSWORD
            )
            client.__enter__()
            try:
                if not client.docker.is_running():
                    raise ConnectionError("Docker unavailable")
            except BaseException:
                client.__exit__(None, None, None)
                raise
            st.session_state.backend_api_client = client
        except Exception as exc:
            dev = private_dev()
            if getattr(exc, "status", None) == 401:
                st.warning("A API Hummingbot recusou a autenticação do painel." if dev else
                           "The Hummingbot API rejected the dashboard credentials.")
            else:
                st.warning(f"API Hummingbot indisponível em {base_url}." if dev else
                           "The Hummingbot API is unavailable.")
            if optional:
                return None
            st.info("Esta página requer a API Hummingbot e Docker." if dev else
                    "This page requires the Hummingbot API and Docker.")
            if st.button("Tentar novamente" if dev else "Try again"):
                st.rerun()
            st.stop()

    return st.session_state.backend_api_client


def close_backend_api_client():
    client = st.session_state.pop("backend_api_client", None)
    if client is not None:
        client.__exit__(None, None, None)


def backend_fragment(func):
    """A fragment can rerun independently of the main page's cleanup."""
    @wraps(func)
    def run(*args, **kwargs):
        owns_client = st.session_state.get("backend_api_client") is None
        try:
            return func(*args, **kwargs)
        finally:
            if owns_client:
                close_backend_api_client()

    return run


def auth_system():
    if not AUTH_SYSTEM_ENABLED:
        return {
            "Main": main_page(),
            **private_pages(),
            **public_pages(include_research=private_dev()),
        }
    else:
        with open('credentials.yml') as file:
            config = yaml.load(file, Loader=SafeLoader)
        if "authenticator" not in st.session_state or "authentication_status" not in st.session_state or not st.session_state.get(
                "authentication_status", False):
            st.session_state.authenticator = stauth.Authenticate(
                config['credentials'],
                config['cookie']['name'],
                config['cookie']['key'],
                config['cookie']['expiry_days'],
            )
            # Show only public pages for non-authenticated users
            st.session_state.authenticator.login()
            if st.session_state["authentication_status"] is False:
                st.error('Username/password is incorrect')
            elif st.session_state["authentication_status"] is None:
                st.warning('Please enter your username and password')
            return {
                "Main": main_page(),
                **public_pages()
            }
        else:
            st.session_state.authenticator.logout(location="sidebar")
            st.sidebar.write(f'Welcome *{st.session_state["name"]}*')
            # Show all pages for authenticated users
            return {
                "Main": main_page(),
                **private_pages(),
                **public_pages(include_research=private_dev()),
            }
