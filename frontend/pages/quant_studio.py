"""Axodus Labs research page for the local DEV dashboard."""
import json
from urllib.error import URLError
from urllib.request import Request, urlopen

import streamlit as st

from frontend.st_utils import initialize_st_page, private_dev

STUDIO = "http://127.0.0.1:8765"


def experiments():
    request = Request(
        STUDIO + "/research",
        data=b'{"operation":"list_experiments"}',
        headers={"Content-Type": "application/json", "Origin": STUDIO},
    )
    with urlopen(request, timeout=3) as response:
        return json.load(response)


def main():
    initialize_st_page(title="Axodus Labs · Quant Lab Studio", icon=":material/science:", show_readme=False)
    dev = private_dev()
    st.caption("Pesquisa offline · MicroTrend v3 e EMA · Registro compartilhado entre operadores e agentes"
               if dev else "Offline research · MicroTrend v3 and EMA · Shared experiment registry")
    try:
        records = experiments()
    except (URLError, TimeoutError, ValueError):
        st.warning("Studio indisponível. Inicie o serviço local no ambiente quants-lab e atualize esta página."
                   if dev else "Start the local service in the quants-lab environment and refresh this page.")
        st.link_button("Verificar serviço local" if dev else "Check local service", STUDIO)
        return

    with st.expander("Experimentos registrados" if dev else "Registered experiments", expanded=True):
        if records:
            origins = {"HUMAN": "Operador", "AGENT": "Agente"}
            states = {"CREATED": "Criado", "COMPLETED": "Concluído", "RUNNING": "Em execução",
                      "FAILED": "Falhou", "PAUSED": "Pausado", "INTERRUPTED": "Interrompido"}
            st.dataframe([
                {"Nome" if dev else "Name": record["name"],
                 "Origem" if dev else "Origin": origins.get(record["origin"], "Desconhecida") if dev else record["origin"],
                 "Estado" if dev else "Status": states.get(record["status"], "Desconhecido") if dev else record["status"],
                 "Tentativas" if dev else "Trials": record.get("study", {}).get("n_trials_completed"),
                 "ID": record["id"]}
                for record in sorted(records, key=lambda item: item["created_at"], reverse=True)
            ], hide_index=True, width="stretch")
        else:
            st.info("O registro está vazio. Crie um experimento no Studio abaixo." if dev else "Create an experiment below.")
        st.button("Atualizar registro" if dev else "Refresh registry")
    st.info("Para comparar outro estudo sobre os mesmos dados, use somente a janela de busca. "
            "Para consultar a janela de validação reservada, abra o estudo original e reproduza a tentativa."
            if dev else "Use the search window for a second study. "
                        "Replay the original trial to inspect reserved validation data.")
    st.link_button("Abrir Studio em outra aba" if dev else "Open Studio in a new tab", STUDIO)
    st.iframe(STUDIO, height=1250)


main()
