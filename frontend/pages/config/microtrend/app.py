"""Página de configuração do MicroTrend v3 no QuantsLab."""
import getpass
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from CONFIG import AUTH_SYSTEM_ENABLED
from frontend.components.axodus_parameters import parameter_inputs
from frontend.st_utils import initialize_st_page

STRATEGY = "trend.microtrend.scalper"
REVISION = "microtrend-v3"


PARAMETER_LABELS = {
    "ma_flat_epsilon_bps": "Limiar de estabilidade das médias",
    "ema9_entry_proximity_bps": "Proximidade da EMA9 para entrada",
    "ema21_entry_proximity_bps": "Proximidade da EMA21 para entrada",
    "ema21_pullback_proximity_bps": "Proximidade da EMA21 no recuo",
    "wma50_pullback_proximity_bps": "Proximidade da WMA50 no recuo",
    "holding_period_ms": "Tempo de permanência na posição",
    "jev_observation_window_ms": "Janela de observação JEV",
    "jev_min_observations": "Mínimo de observações JEV",
    "jev_min_persistence_ratio": "Proporção mínima de persistência JEV",
    "jev_aggression_threshold": "Limiar de agressão JEV",
    "jev_ofi_threshold": "Limiar de desequilíbrio do fluxo de ordens JEV",
}
PROVENANCE = {"SYNTHETIC_CERTIFICATION": "Dados sintéticos de teste", "KNOWN_HISTORICAL": "Dados históricos"}
ORIGINS = {"HUMAN": "Operador", "AGENT": "Agente"}
STATES = {
    "CREATED": "Criado", "RUNNING": "Em execução", "COMPLETED": "Concluído",
    "COMPLETE": "Concluído", "PAUSED": "Pausado", "FAILED": "Falhou",
    "INVALID": "Inválido", "INVALID_FOR_SELECTION": "Fora dos critérios de seleção",
    "PRUNED": "Interrompido pelo otimizador", "WAITING": "Aguardando",
    "INTERRUPTED": "Interrompido", "QUEUED": "Na fila", "PENDING": "Pendente",
}
OBJECTIVES = {
    "NET_PNL": "Resultado líquido", "NET_EXPECTANCY": "Expectativa líquida por operação",
    "MAX_DRAWDOWN": "Queda máxima do patrimônio", "PROFIT_FACTOR": "Fator de lucro",
    "SHARPE": "Índice de Sharpe", "RETURN_OVER_DRAWDOWN": "Retorno sobre a queda máxima",
}
ERRORS = {
    "validation cannot be recycled": (
        "Já existe uma reserva para esta janela de validação. "
        "Consulte o estudo original ou escolha outra janela autorizada."
    ),
    "reserved validation": "Uma janela reservada para validação não pode ser usada para busca.",
    "observed validation": "Uma janela já usada para validação não pode ser usada para busca.",
    "insufficient MicroTrend": "A janela não tem o aquecimento ou as evidências JEV exigidas pelo MicroTrend.",
    "requires explicit closed 1m candles": "O MicroTrend exige velas explicitamente fechadas de um minuto.",
    "requires exact causal state identity": "As velas precisam preservar a identidade e o instante causal da observação.",
    "dataset hash mismatch": "O hash do conjunto de dados diverge do índice.",
    "historical symbol/time identity mismatch": "O par ou a identidade temporal dos registros diverge do índice.",
    "missing/duplicate/out-of-order candle": "Há velas ausentes, duplicadas ou fora de ordem.",
    "invalid OHLC": "Há preços inválidos nas velas.",
    "insufficient complete causal candle coverage": "O conjunto de dados não cobre toda a janela solicitada.",
    "invalid decimal": "Confira os valores decimais e os intervalos dos parâmetros.",
    "invalid integer range": "Confira os limites e o passo dos parâmetros inteiros.",
    "overlapping or out-of-order": "As janelas devem estar em ordem cronológica e sem sobreposição.",
    "Invalid isoformat": "Informe datas no formato ISO 8601 com fuso horário.",
    "UTC-aware window required": "Informe o fuso horário nos limites da janela.",
    "drawdown must be minimized": "Selecione Minimizar para a queda máxima do patrimônio.",
    "study name must have": "O nome do experimento deve ter entre 1 e 120 caracteres.",
    "already queued or running": "O estudo já está na fila ou em execução.",
    "frozen specification changed": "A especificação congelada do estudo foi alterada.",
}


def engine_error(detail):
    for key, message in ERRORS.items():
        if key in str(detail):
            return message
    return "O QuantsLab recusou a operação. Confira a configuração e o registro do experimento."


def requester_identity():
    if AUTH_SYSTEM_ENABLED:
        return st.session_state.get("username") or st.session_state.get("name") or "operador autenticado"
    return f"operador DEV ({getpass.getuser()})"


def loopback_url(variable, default_port):
    port = int(os.getenv(variable, str(default_port)))
    if not 0 < port < 65536:
        raise ValueError(f"Porta inválida em {variable}.")
    return f"http://127.0.0.1:{port}"


def research(operation, **args):
    origin = loopback_url("AXODUS_QUANT_STUDIO_PORT", 8765)
    request = Request(
        origin + "/research",
        data=json.dumps(dict(operation=operation, args=args)).encode(),
        headers={"Content-Type": "application/json", "Origin": origin},
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.load(response)
    except HTTPError as exc:
        with exc:
            try:
                detail = json.load(exc).get("error")
            except (ValueError, AttributeError):
                detail = None
        raise ValueError(f"{engine_error(detail)} HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise ValueError(f"QuantsLab indisponível em {origin}.") from exc


PARAMETER_GROUPS = {
    "Médias móveis e entradas": (
        "ma_flat_epsilon_bps", "ema9_entry_proximity_bps", "ema21_entry_proximity_bps",
        "ema21_pullback_proximity_bps", "wma50_pullback_proximity_bps",
    ),
    "Permanência na posição": ("holding_period_ms",),
    "Confirmação JEV": (
        "jev_observation_window_ms", "jev_min_observations", "jev_min_persistence_ratio",
        "jev_aggression_threshold", "jev_ofi_threshold",
    ),
}


def configure(strategy, datasets):
    choices = {data["ref"]["dataset_id"]: data for data in datasets}
    selected = st.selectbox("Conjunto de dados do QuantsLab", choices, format_func=lambda key: (
        f'{choices[key]["ref"]["symbol"]} · {key} · '
        f'{PROVENANCE.get(choices[key]["ref"]["provenance"], "Origem não identificada")}'
    ))
    if selected is None:
        st.info("Cadastre um conjunto de dados de pesquisa no índice do QuantsLab.")
        return
    data = choices[selected]
    preset = data.get("fixture_request", {}) if data["ref"]["provenance"] == "SYNTHETIC_CERTIFICATION" else {}
    coverage = data.get("coverage", [])
    with st.expander("Proveniência e cobertura", expanded=True):
        ref = data["ref"]
        st.write("**Origem**", PROVENANCE.get(ref["provenance"], "Indisponível"))
        st.write("**Par e revisão**", f'{ref["symbol"]} · {ref["revision"]}')
        st.write("**Intervalo**", data.get("timeframe", "Indisponível"))
        st.write("**Cobertura UTC**", " a ".join(coverage) if coverage else "Indisponível")
        st.write("**SHA-256**", ref["sha256"])
    mode = st.radio("Modo de pesquisa", ["Simulação com parâmetros fixos", "Otimização"], horizontal=True)
    manual = mode == "Simulação com parâmetros fixos"
    prefix = f"microtrend:{selected}:{data['ref']['sha256']}:{mode}"
    defaults = {window["role"]: window for window in preset.get("windows", [])}
    default_search = defaults.get("SEARCH", {})
    default_validation = defaults.get("VALIDATION", {})
    with st.expander("Configuração geral", expanded=True):
        name = st.text_input("Nome do experimento", value=f"MicroTrend v3 · {mode}")
        c1, c2 = st.columns(2)
        search_start = c1.text_input("Início da busca (UTC)", value=default_search.get("start", coverage[0] if coverage else ""))
        search_end = c2.text_input("Fim da busca (UTC)", value=default_search.get("end", coverage[-1] if coverage else ""))
        if not manual:
            opt1, opt2 = st.columns(2)
            val_start = opt1.text_input("Início da validação (UTC)", value=default_validation.get("start", ""))
            val_end = opt2.text_input("Fim da validação (UTC)", value=default_validation.get("end", ""))
    params = parameter_inputs(strategy, preset, groups=PARAMETER_GROUPS,
                              labels=PARAMETER_LABELS, prefix=prefix, manual=manual)
    with st.expander("Premissas econômicas", expanded=True):
        c1, c2, c3 = st.columns(3)
        capital = c1.text_input("Capital inicial simulado", value=preset.get("initial_capital", "1000"))
        notional = c2.text_input("Quantidade / valor nominal simulado", value=preset.get("notional", "1"))
        slippage = c3.text_input("Deslizamento de preço (pontos-base)", value=preset.get("slippage_bps", "1"))
        st.caption(
            "O motor aplica 5 pontos-base de taxa por execução que consome liquidez. "
            "A execução ocorre no próximo fechamento."
        )
    with st.expander("Simulação" if manual else "Otimização e seleção", expanded=True):
        minimum = next((c["minimum"] for c in preset.get("constraints", []) if c["metric"] == "trade_count"), "1")
        c1, c2, c3 = st.columns(3)
        n_trials = 1 if manual else c1.number_input("Tentativas", 1, 200, preset.get("n_trials", 20))
        sampler = "GRID" if manual else c2.selectbox(
            "Método de amostragem", ["GRID", "TPE", "RANDOM"],
            format_func={"GRID": "Grade", "TPE": "TPE", "RANDOM": "Aleatório"}.get,
        )
        seed = c3.number_input("Semente aleatória", min_value=0, value=preset.get("seed", 42))
        if manual:
            objective, direction, minimum = "NET_PNL", "MAXIMIZE", ""
        else:
            c1, c2, c3 = st.columns(3)
            objective = c1.selectbox("Objetivo", list(OBJECTIVES), format_func=OBJECTIVES.get)
            direction = c2.selectbox("Direção", ["MAXIMIZE", "MINIMIZE"],
                                     format_func={"MAXIMIZE": "Maximizar", "MINIMIZE": "Minimizar"}.get)
            minimum = c3.text_input("Mínimo de operações encerradas para seleção", value=minimum)

    left, right = st.columns(2)
    validate = left.button("Validar configuração", width="stretch")
    launch = right.button("Executar simulação histórica" if manual else "Criar e iniciar estudo", type="primary")

    if not (validate or launch):
        return
    try:
        for key, fields in params.items():
            if any(v is None or (isinstance(v, str) and not v.strip()) for v in fields.values()):
                raise ValueError(f"Preencha os valores de {PARAMETER_LABELS.get(key, key)}.")
        windows = [dict(name="search", role="SEARCH", start=search_start, end=search_end)]
        if not manual and (val_start or val_end):
            if not (val_start and val_end):
                raise ValueError("Preencha os dois limites da janela de validação.")
            windows.append(dict(name="validation", role="VALIDATION", start=val_start, end=val_end))
        request = dict(
            name=name, dataset_id=selected, strategy_id=STRATEGY, base_revision=REVISION, windows=windows,
            parameters=params,
            objective=dict(name=objective, direction=direction), sampler=sampler, seed=seed, n_trials=n_trials,
            initial_capital=capital, notional=notional, slippage_bps=slippage,
            constraints=[dict(metric="trade_count", minimum=minimum)] if minimum.strip() else [],
        )
        if validate:
            result = research("validate_experiment", request=request, manual=manual)
            st.success(f'{result["cardinality"]} combinações válidas. Especificação {result["hash"]}.')
            st.download_button("Baixar especificação técnica", json.dumps(result["spec"], indent=2),
                               file_name="especificacao-microtrend.json", mime="application/json")
            return
        requester = requester_identity()
        if manual:
            record = research("run_backtest", request=request, requester=requester)
            st.session_state["microtrend_experiment"] = record["id"]
        else:
            record = research("create_study", request=request, requester=requester)
            st.session_state["microtrend_experiment"] = record["id"]
            research("start_study", id=record["id"])
        st.success(f'Experimento {record["id"]} registrado.')
    except ValueError as exc:
        st.error(str(exc))


def show_trial(selection):
    record = research("get_trial_results", **selection, candles=True)
    if not record["evaluations"]:
        st.info("Esta tentativa ainda não tem evidência de simulação.")
    for outcome in record["evaluations"]:
        with st.expander("Validação" if outcome.get("role") == "VALIDATION" else "Busca", expanded=True):
            metrics = outcome["trial"]["metrics"]
            columns = st.columns(4)
            for col, label, key in zip(
                columns, ["Operações encerradas", "Resultado líquido", "Taxas", "Queda máxima (pontos-base)"],
                ["trade_count", "net_pnl", "fees", "max_drawdown_bps"],
            ):
                col.metric(label, str(metrics[key]) if metrics.get(key) is not None else "Indisponível")
            simulation = outcome["simulation"]
            candles = pd.DataFrame(outcome["candles"])
            if not candles.empty:
                chart = go.Figure()
                chart.add_scatter(x=candles["marketTime"], y=candles["marketPrice"].astype(float),
                                  name="Fechamento")
                for side, symbol in [("BUY", "triangle-up"), ("SELL", "triangle-down")]:
                    fills = [fill for fill in simulation["fills"] if fill["side"] == side]
                    chart.add_scatter(x=[f["eventTime"] for f in fills], y=[float(f["price"]) for f in fills],
                                      mode="markers", marker=dict(symbol=symbol, size=9),
                                      name="Compra" if side == "BUY" else "Venda")
                chart.update_layout(xaxis_title="Horário UTC", yaxis_title="Preço")
                st.plotly_chart(chart, width="stretch", config={"displayModeBar": False})
            equity = pd.DataFrame(simulation["equitySeries"])
            if not equity.empty:
                st.line_chart(pd.DataFrame({"Horário UTC": equity["time"],
                                            "Patrimônio simulado": equity["equity"].astype(float)}),
                              x="Horário UTC", y="Patrimônio simulado")
            trades = pd.DataFrame(simulation["closedTrades"])
            if trades.empty:
                st.info("Nenhuma operação encerrada nesta janela.")
            else:
                trades["side"] = trades["side"].map({"BUY": "Compra", "SELL": "Venda"})
                st.dataframe(trades.rename(columns={
                    "tradeId": "Identificador", "side": "Lado", "quantity": "Quantidade",
                    "entryTimestamp": "Entrada (UTC)", "exitTimestamp": "Saída (UTC)",
                    "entryPrice": "Preço de entrada", "exitPrice": "Preço de saída",
                    "grossPnl": "Resultado bruto", "fees": "Taxas",
                    "slippageCost": "Custo de deslizamento", "netPnl": "Resultado líquido",
                }).drop(columns=["slippageSemantics"], errors="ignore"), hide_index=True, width="stretch")
            st.caption(f'Evidência {outcome["evidence_ref"]}')


def inspect():
    st.subheader("Experimentos e tentativas")
    st.button("Atualizar experimentos")
    records = {}
    for record in research("list_experiments"):
        spec = record.get("study")
        if spec and (spec.get("strategy_id"), spec.get("base_revision")) != (STRATEGY, REVISION):
            continue
        # A especificação identifica a estratégia antes da criação do estudo no Optuna.
        if not spec:
            result = research("get_study_results", id=record["id"])["spec"]
            if (result["strategy_id"], result["base_revision"]) != (STRATEGY, REVISION):
                continue
        records[record["id"]] = record
    if not records:
        st.info("Nenhum experimento MicroTrend v3 neste registro.")
        return
    ids = list(reversed(records))
    current = st.session_state.get("microtrend_experiment")
    identity = st.selectbox("Experimento", ids, index=ids.index(current) if current in ids else 0,
                            format_func=lambda key: (
                                f'{records[key]["name"]} · '
                                f'{ORIGINS.get(records[key]["origin"], "Origem desconhecida")} · {key[:8]}'
                            ))
    result = research("get_study_status", id=identity)
    state = result["experiment"]
    status = STATES.get(state["status"], "Estado desconhecido")
    origin = ORIGINS.get(state["origin"], "Origem desconhecida")
    st.write(f"{status} · {origin} · {identity}")
    if state.get("error"):
        st.error(engine_error(state["error"]))
    if state["kind"] == "BACKTEST":
        if state["status"] == "COMPLETED":
            show_trial(dict(id=identity))
        return
    if state["status"] in ("CREATED", "PAUSED", "FAILED") and st.button("Iniciar / retomar"):
        research("resume_study", id=identity)
        st.rerun()
    trials = result["trials"]
    if not trials:
        return
    st.dataframe([{"Tentativa": r["number"], "Estado": STATES.get(r["status"], "Estado desconhecido"),
                   "Pontuação": r.get("score"), "Operações encerradas": r.get("metrics", {}).get("trade_count")}
                  for r in trials],
                 hide_index=True, width="stretch")
    number = research("dashboard_study", id=identity)["number"]
    optuna = loopback_url("AXODUS_OPTUNA_PORT", 8080)
    st.link_button("Abrir estudo e tentativas no Optuna", f"{optuna}/dashboard/studies/{int(number)}")
    selected = st.selectbox("Inspecionar tentativa", [None, *(r["number"] for r in trials)],
                            format_func=lambda n: "Selecione uma tentativa" if n is None else str(n))
    if selected is not None:
        show_trial(dict(id=identity, number=selected))


def main():
    initialize_st_page(title="MicroTrend v3", icon=":material/science:", show_readme=False)
    if AUTH_SYSTEM_ENABLED:
        allowed = st.session_state.get("authentication_status") is True
    else:
        allowed = st.get_option("server.address") == "127.0.0.1"
    if not allowed:
        st.warning("Acesse pelo dashboard DEV local ou por uma sessão autenticada.")
        return
    try:
        strategy = research("describe_strategy", strategy_id=STRATEGY, base_revision=REVISION)
        st.caption(f'{strategy["strategy_id"]} · {strategy["base_revision"]} · {strategy["implementation_hash"][:12]}')
        st.write("Dados exigidos: velas fechadas, microestrutura causal e evidências JEV registradas.")
        config, results = st.tabs(["Configuração", "Resultados"])
        with config:
            configure(strategy, research("list_datasets"))
        with results:
            inspect()
    except ValueError as exc:
        st.error(str(exc))


main()
