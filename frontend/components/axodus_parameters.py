"""Reusable parameter controls for Axodus research strategies."""
import streamlit as st


def parameter_inputs(strategy, preset, *, groups, labels, prefix, manual):
    """Render registry parameters and return the QuantsLab request fields."""
    parameters = {p["name"]: p for p in strategy["parameters"]}
    settings = preset.get("parameters", {})
    output = {}
    for title, names in groups.items():
        with st.expander(title, expanded=True):
            columns = st.columns(min(3, len(names))) if manual else None
            for index, name in enumerate(names):
                if name not in parameters:
                    continue
                param = parameters[name]
                saved = settings.get(name, {})
                label = labels.get(name, name)
                unit = {"bps": "pontos-base", "ms": "ms"}.get(param.get("unit"))
                if unit:
                    label = f"{label} ({unit})"
                key = f"{prefix}:{name}"
                fixed = saved.get("value", saved.get("max", param.get("default")))
                if manual:
                    with columns[index % len(columns)]:
                        output[name] = {"mode": "FIXED", "value": field(param, label, fixed, key)}
                    continue

                mode, values = st.columns([1, 3])
                with mode:
                    choice = st.selectbox(label, ["Fixo", "Intervalo"],
                                          index=int(saved.get("mode") == "RANGE"), key=key + ":mode")
                with values:
                    if choice == "Fixo":
                        output[name] = {"mode": "FIXED", "value": field(param, "Valor fixo", fixed, key)}
                    else:
                        limits = {}
                        for column, (item, caption) in zip(st.columns(3), (
                            ("min", "Mínimo"), ("max", "Máximo"), ("step", "Passo")
                        )):
                            with column:
                                limits[item] = field(param, caption, saved.get(item), f"{key}:{item}")
                        output[name] = {"mode": "RANGE", **limits}
    if set(output) != set(parameters):
        raise ValueError("A revisão contém parâmetros ainda sem grupo de configuração.")
    return output


def field(param, label, default, key):
    if param["kind"] == "integer":
        return st.number_input(label, value=default, step=1, key=key)
    # Keep the exact decimal representation required by QuantsLab.
    return st.text_input(label, value="" if default is None else str(default), key=key)
