# MicroTrend v3

Open **Gerador de Configurações → MicroTrend v3** in the private DEV dashboard.
The form loads strategy parameters from the QuantsLab registry. For a single
simulation, enter fixed values in the expandable parameter groups. For
optimization, choose **Intervalo**
and enter a minimum, maximum and step for each variable parameter. Select
**Validar configuração** to check the specification and the number of
combinations. The dashboard records the session identity or local DEV user.

Under **Resultados**, refresh the list, select an experiment and inspect a
trial. The Optuna link opens the corresponding study in the research service's
SQLite database. A reserved validation window belongs to the original study.
For another experiment, choose an authorized window or use only the search
window where applicable.

The dashboard reads `AXODUS_QUANT_STUDIO_PORT` and `AXODUS_OPTUNA_PORT`,
which default to 8765 and 8080. Run Streamlit in the `dashboard` Conda
environment and point Optuna at the research service's SQLite database.
The synthetic example uses ports 8503 for the dashboard, 8768 for research
and 8082 for Optuna. The selected instance stores artifacts under
`research_store`. QuantsLab handles deduplication and window reservations.
