"""Análise corrigida — previsão de atraso severo (estudo de caso, base simulada).

Rode da raiz do repositório:
    python "Senior/Projeto Senior 06/analise_corrigida.py"

Correções em relação à versão original:
- alvo único e documentado: Delay_Category == 'Severe' (122–240 min na base);
- métricas de teste SALVAS em resultados/ (antes nenhuma ficava registrada);
- regressão logística como modelo-base de comparação;
- SHAP calculado sobre o modelo correto (antes a figura vinha de um modelo
  treinado sobre dados padronizados, com alvo sempre zero);
- receita por hub em US$ reais (antes somava receita padronizada/z-score);
- nenhuma promessa de economia: receita dos voos severos é exposição na
  simulação, com a conta mostrada.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

RAIZ = Path(__file__).resolve().parents[2]
PROJETO = Path(__file__).resolve().parent
RESULTADOS = PROJETO / "resultados"
FIGURAS = PROJETO / "figures"
SEED = 42

# Variáveis conhecidas antes do voo (planejamento) x conhecidas perto da partida.
FEATURES_PLANEJAMENTO = [
    "Month", "Day_of_Week", "Departure_City", "Arrival_City", "Route_Type",
    "Aircraft_Type", "Flight_Duration_Minutes", "Seat_Capacity",
    "Ticket_Price_USD",
]
FEATURES_TARDIAS = ["Passengers", "Load_Factor_%", "Weather_Condition"]


def montar_pipeline(modelo, features, df):
    categoricas = [c for c in features
                   if not pd.api.types.is_numeric_dtype(df[c])]
    numericas = [c for c in features if c not in categoricas]
    prep = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")),
                          ("sc", StandardScaler())]), numericas),
        ("cat", Pipeline([("imp", SimpleImputer(strategy="most_frequent")),
                          ("oh", OneHotEncoder(handle_unknown="ignore"))]),
         categoricas),
    ])
    return Pipeline([("prep", prep), ("modelo", modelo)])


def avaliar(nome, modelo, features, df, y):
    X = df[features]
    X_tr, X_te, y_tr, y_te = train_test_split(
        X, y, test_size=0.2, random_state=SEED, stratify=y)
    pipe = montar_pipeline(modelo, features, df)
    pipe.fit(X_tr, y_tr)
    proba = pipe.predict_proba(X_te)[:, 1]
    pred = (proba >= 0.5).astype(int)
    tn, fp, fn, tp = confusion_matrix(y_te, pred).ravel()
    metricas = {
        "modelo": nome,
        "features": features,
        "n_treino": int(len(X_tr)),
        "n_teste": int(len(X_te)),
        "acuracia": round(float(accuracy_score(y_te, pred)), 4),
        "precisao": round(float(precision_score(y_te, pred)), 4),
        "recall": round(float(recall_score(y_te, pred)), 4),
        "f1": round(float(f1_score(y_te, pred)), 4),
        "roc_auc": round(float(roc_auc_score(y_te, proba)), 4),
        "matriz_confusao": {"tn": int(tn), "fp": int(fp), "fn": int(fn), "tp": int(tp)},
    }
    return metricas, pipe, X_te, y_te


def main():
    RESULTADOS.mkdir(exist_ok=True)
    FIGURAS.mkdir(exist_ok=True)
    df = pd.read_csv(RAIZ / "data/raw/pia_2026_advanced.csv")
    y = (df["Delay_Category"] == "Severe").astype(int)

    resultados = []
    modelos = {}
    for rotulo, features in [
        ("planejamento (antes do voo)", FEATURES_PLANEJAMENTO),
        ("com variáveis tardias (perto da partida)",
         FEATURES_PLANEJAMENTO + FEATURES_TARDIAS),
    ]:
        for nome, modelo in [
            ("Random Forest", RandomForestClassifier(
                n_estimators=300, random_state=SEED, n_jobs=-1)),
            ("Regressão Logística (baseline)", LogisticRegression(
                max_iter=1000, random_state=SEED)),
        ]:
            m, pipe, X_te, y_te = avaliar(nome, modelo, features, df, y)
            m["conjunto_features"] = rotulo
            resultados.append(m)
            modelos[(rotulo, nome)] = (pipe, X_te, y_te)
            print(rotulo, "|", nome, "| AUC", m["roc_auc"], "F1", m["f1"],
                  "recall", m["recall"])

    pd.DataFrame(resultados).drop(columns=["features"]).to_csv(
        RESULTADOS / "metricas_modelos.csv", index=False)

    # SHAP do modelo correto (Random Forest, features de planejamento)
    import shap
    pipe, X_te, _ = modelos[("planejamento (antes do voo)", "Random Forest")]
    prep = pipe.named_steps["prep"]
    rf = pipe.named_steps["modelo"]
    X_te_t = prep.transform(X_te)
    if hasattr(X_te_t, "toarray"):
        X_te_t = X_te_t.toarray()
    X_te_t = np.asarray(X_te_t, dtype=float)
    nomes = list(prep.get_feature_names_out())
    explainer = shap.TreeExplainer(rf)
    shap_values = explainer.shap_values(X_te_t)
    if isinstance(shap_values, list):
        sv = shap_values[1]
    elif getattr(shap_values, "ndim", 2) == 3:
        sv = shap_values[:, :, 1]
    else:
        sv = shap_values
    importancia = (pd.DataFrame({"feature": nomes,
                                 "shap_medio_abs": np.abs(sv).mean(axis=0)})
                   .sort_values("shap_medio_abs", ascending=False))
    importancia.to_csv(RESULTADOS / "shap_importancia.csv", index=False)

    top = importancia.head(12).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.barh(top["feature"], top["shap_medio_abs"], color="#2c6fbb")
    ax.set_xlabel("Importância média |SHAP| (conjunto de teste)")
    ax.set_title("O que mais empurra a previsão de atraso severo\n"
                 "Random Forest, features de planejamento, base simulada")
    fig.tight_layout()
    fig.savefig(FIGURAS / "shap_importancia.svg")
    plt.close(fig)

    # Receita por cidade de partida, em US$ reais (sem padronização)
    receita_hub = (df.groupby("Departure_City")
                   .agg(voos=("Flight_ID", "count"),
                        receita_usd=("Revenue_USD", "sum"),
                        severos=("Delay_Category", lambda s: (s == "Severe").sum()))
                   .assign(taxa_severo=lambda d: (d["severos"] / d["voos"]).round(4))
                   .sort_values("receita_usd", ascending=False))
    receita_hub.to_csv(RESULTADOS / "receita_por_hub.csv")

    fig, ax = plt.subplots(figsize=(8, 4.5))
    dados = receita_hub.sort_values("receita_usd")
    ax.barh(dados.index, dados["receita_usd"] / 1e6, color="#2c6fbb")
    ax.set_xlabel("Receita total na base simulada (US$ milhões)")
    ax.set_title("Receita por cidade de partida — valores reais da base simulada")
    fig.tight_layout()
    fig.savefig(FIGURAS / "receita_por_hub.svg")
    plt.close(fig)

    # Taxa de atraso severo por aeronave (confere a afirmação antiga dos 40%)
    por_aeronave = (df.groupby("Aircraft_Type")
                    .agg(voos=("Flight_ID", "count"), severos=("Delay_Category",
                         lambda s: (s == "Severe").sum()))
                    .assign(taxa_severo=lambda d: (d["severos"] / d["voos"]).round(4)))
    por_aeronave.to_csv(RESULTADOS / "severo_por_aeronave.csv")

    metricas = {
        "projeto": "Previsão de atraso severo de voo (estudo de caso)",
        "base": "data/raw/pia_2026_advanced.csv — base SIMULADA de 800 voos de 2026; fonte exata não documentada no repositório",
        "voos": int(len(df)),
        "severos": int(y.sum()),
        "taxa_severo": round(float(y.mean()), 4),
        "definicao_severo": "Delay_Category == 'Severe' (122–240 min nesta base)",
        "receita_total_usd": int(df["Revenue_USD"].sum()),
        "receita_voos_severos_usd": int(df.loc[y == 1, "Revenue_USD"].sum()),
        "modelos": resultados,
        "shap_top5": importancia.head(5).to_dict("records"),
        "numeros_removidos": [
            "82% de atrasos identificados antes do check-in (sem métrica salva)",
            "R$ 4,8M/US$ 960k e US$ 1,5M+ de receita protegida (brigavam entre si, sem conta)",
            "redução de 15% em reacomodação/multas (sem cálculo)",
            "Boeing 737 com 40% mais propensão (taxas por aeronave são parecidas; ver severo_por_aeronave.csv)",
            "+12% disponibilidade de frota e −20 pontos de NPS (sem cálculo)",
        ],
        "limitacoes": [
            "Base simulada: quase metade dos voos com atraso severo não representa uma malha real.",
            "Passageiros, lotação e clima observado só são conhecidos perto da partida; por isso há um modelo só com features de planejamento.",
            "Nenhuma economia foi medida; receita de voos severos é exposição na simulação, não perda nem economia.",
        ],
    }
    (RESULTADOS / "metricas.json").write_text(
        json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    print("OK — resultados em", RESULTADOS)


if __name__ == "__main__":
    main()
