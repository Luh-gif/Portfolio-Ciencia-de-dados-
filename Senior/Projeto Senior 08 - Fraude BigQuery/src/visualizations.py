"""Visualizações Plotly do diagnóstico PaySim.

Valores na unidade monetária da simulação — nunca rotular como R$.
Diagnóstico descritivo, não detecção em tempo real.
"""

import pandas as pd
import plotly.express as px


def plot_fluxo_financeiro(df: pd.DataFrame):
    """Fluxo por dia simulado e direção."""
    return px.area(
        df, x="dia_simulado", y="volume_unidade_simulacao",
        color="flow_direction",
        title="Fluxo por dia simulado (OUT/IN/INTERNAL)",
        labels={"volume_unidade_simulacao": "Volume (unidade da simulação)",
                "dia_simulado": "Dia simulado"},
        template="plotly_white",
    )


def plot_market_share(df: pd.DataFrame):
    """Participação de cada tipo no volume."""
    return px.pie(
        df, values="volume_unidade_simulacao", names="type", hole=0.4,
        title="Share de volume por tipo de transação",
        color_discrete_sequence=px.colors.qualitative.Pastel,
    )


def plot_sazonalidade(df: pd.DataFrame):
    """Volume por hora do dia simulado."""
    return px.bar(
        df, x="hora_do_dia", y="total_transacoes",
        title="Transações por hora do dia simulado",
        color="volume_unidade_simulacao", color_continuous_scale="Viridis",
        template="plotly_white",
    )
