"""Análise corrigida — triagem de auditoria com Isolation Forest (estudo de caso).

Rode da raiz do repositório:
    python "Senior/Projeto Senior 05/analise_corrigida.py"

Correções em relação à versão original:
- moeda declarada: charges estão em US$ (dataset público de custo de seguro
  de saúde), sem rebatizar soma de sinalizados como "economia em R$";
- percentual de fumantes com IMC > 30 recalculado (era 85%, é ~64%);
- SHAP do MESMO modelo que gera as sinalizações (antes a figura vinha de um
  segundo modelo sem smoker/sex/region);
- anomalia tratada como triagem para auditoria humana, não fraude comprovada.
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import OneHotEncoder

RAIZ = Path(__file__).resolve().parents[2]
PROJETO = Path(__file__).resolve().parent
RESULTADOS = PROJETO / "resultados"
FIGURAS = PROJETO / "figures"
SEED = 42
CONTAMINACAO = 0.05


def carregar():
    # O arquivo bruto tem uma primeira linha lixo ("Coluna1.1;...") e o
    # cabeçalho real na segunda linha.
    df = pd.read_csv(RAIZ / "data/raw/contas_hospital.csv", sep=";", skiprows=1)
    df.columns = [c.strip() for c in df.columns]
    for col in ["age", "bmi", "children", "charges"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    return df.dropna().reset_index(drop=True)


def main():
    RESULTADOS.mkdir(exist_ok=True)
    FIGURAS.mkdir(exist_ok=True)
    df = carregar()

    numericas = ["age", "bmi", "children", "charges"]
    categoricas = ["sex", "smoker", "region"]
    encoder = OneHotEncoder(sparse_output=False, handle_unknown="ignore")
    X_cat = encoder.fit_transform(df[categoricas])
    nomes_cat = list(encoder.get_feature_names_out(categoricas))
    X = np.hstack([df[numericas].to_numpy(dtype=float), X_cat])
    nomes = numericas + nomes_cat

    modelo = IsolationForest(contamination=CONTAMINACAO, random_state=SEED)
    df["sinalizado"] = modelo.fit_predict(X) == -1
    df["score_anomalia"] = modelo.decision_function(X)

    sinalizados = df[df["sinalizado"]]
    nao = df[~df["sinalizado"]]
    fumante_imc_alto = (sinalizados["smoker"] == "yes") & (sinalizados["bmi"] > 30)

    sinalizados.sort_values("charges", ascending=False).to_csv(
        RESULTADOS / "registros_sinalizados.csv", index=False)

    perfil = pd.DataFrame({
        "sinalizados": [len(sinalizados), sinalizados["age"].median(),
                        sinalizados["bmi"].median(), sinalizados["charges"].median(),
                        (sinalizados["smoker"] == "yes").mean()],
        "nao_sinalizados": [len(nao), nao["age"].median(), nao["bmi"].median(),
                            nao["charges"].median(), (nao["smoker"] == "yes").mean()],
    }, index=["registros", "idade_mediana", "imc_mediano",
              "charges_mediano_usd", "pct_fumantes"]).round(4)
    perfil.to_csv(RESULTADOS / "perfil_sinalizados.csv")

    # SHAP do mesmo modelo
    import shap
    explainer = shap.TreeExplainer(modelo)
    sv = explainer.shap_values(X)
    importancia = (pd.DataFrame({"feature": nomes,
                                 "shap_medio_abs": np.abs(sv).mean(axis=0)})
                   .sort_values("shap_medio_abs", ascending=False))
    importancia.to_csv(RESULTADOS / "shap_importancia.csv", index=False)

    top = importancia.head(10).iloc[::-1]
    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.barh(top["feature"], top["shap_medio_abs"], color="#2c6fbb")
    ax.set_xlabel("Importância média |SHAP|")
    ax.set_title("O que mais empurra a sinalização de anomalia\n"
                 "Isolation Forest — mesmo modelo das sinalizações")
    fig.tight_layout()
    fig.savefig(FIGURAS / "shap_importancia.svg")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.5))
    ax.hist(nao["charges"], bins=30, alpha=0.7, label="Não sinalizados",
            color="#7aa7d9")
    ax.hist(sinalizados["charges"], bins=30, alpha=0.85,
            label="Sinalizados para auditoria", color="#c0392b")
    ax.set_xlabel("Valor cobrado (charges, US$)")
    ax.set_ylabel("Registros")
    ax.set_title("Distribuição do valor cobrado: sinalizados concentram valores altos")
    ax.legend()
    fig.tight_layout()
    fig.savefig(FIGURAS / "distribuicao_charges.svg")
    plt.close(fig)

    metricas = {
        "projeto": "Triagem de auditoria com Isolation Forest (estudo de caso)",
        "base": "Medical Cost Personal Dataset (Kaggle), custo de seguro de saúde; NÃO são contas hospitalares nem glosas reais",
        "moeda": "US$ (charges na unidade original da base, sem conversão)",
        "registros": int(len(df)),
        "contaminacao_definida": CONTAMINACAO,
        "sinalizados": int(len(sinalizados)),
        "soma_charges_sinalizados_usd": round(float(sinalizados["charges"].sum()), 2),
        "mediana_charges_sinalizados_usd": round(float(sinalizados["charges"].median()), 2),
        "mediana_charges_nao_sinalizados_usd": round(float(nao["charges"].median()), 2),
        "fumantes_imc_acima_30_entre_sinalizados": int(fumante_imc_alto.sum()),
        "pct_fumantes_imc_acima_30_entre_sinalizados": round(
            float(fumante_imc_alto.mean()), 4),
        "shap_top5": importancia.head(5).to_dict("records"),
        "numeros_removidos": [
            "'R$ 2,4M de economia/exposição' (era a soma dos sinalizados em US$, sem conversão nem prova de recuperação)",
            "'85% fumantes com IMC > 30' (recalculado: ver pct acima)",
            "redução de 12% nas perdas, R$ 450 mil/ano preventiva, R$ 380 mil em glosas, −40% custo do time, 22x probabilidade de erro (sem cálculo)",
        ],
        "limitacoes": [
            "Anomalia estatística não é fraude nem erro comprovado; é prioridade de revisão humana.",
            "A taxa de 5% é parâmetro escolhido (contamination), não descoberta do modelo.",
            "Fumante com IMC alto custa mais de verdade: parte das sinalizações é custo alto legítimo.",
            "Base de seguro de saúde adaptada; operação real usaria itens de fatura, prestador e histórico de glosas.",
        ],
    }
    (RESULTADOS / "metricas.json").write_text(
        json.dumps(metricas, ensure_ascii=False, indent=2), encoding="utf-8")
    print("sinalizados:", len(sinalizados),
          "| soma US$", metricas["soma_charges_sinalizados_usd"],
          "| fumantes IMC>30:", metricas["pct_fumantes_imc_acima_30_entre_sinalizados"])
    print("OK — resultados em", RESULTADOS)


if __name__ == "__main__":
    main()
