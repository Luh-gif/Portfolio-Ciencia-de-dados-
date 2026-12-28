"""Gráficos locais em DuckDB a partir do CSV do PaySim (legado corrigido).

Histórico honesto: foi este script, rodando localmente com DuckDB, que
gerou os PNGs antigos em reports/images/ — não o BigQuery. Sem a tabela
de resultado ao lado, aqueles gráficos não são evidência e não devem ser
citados. O caminho atual é analise_corrigida.py, que salva tabelas CSV e
figuras SVG. Este arquivo fica apenas como utilitário, sem caminhos
locais fixos e sem rebatizar valores da simulação em reais.

Uso:
    python generate_charts.py --csv caminho/paysim.csv --out figures
"""

import argparse
from pathlib import Path

import duckdb
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", type=Path, required=True,
                        help="CSV do PaySim")
    parser.add_argument("--out", type=Path, default=Path("figures"))
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)

    con = duckdb.connect()
    con.execute(
        "CREATE TABLE transactions AS SELECT * FROM read_csv_auto(?)",
        [str(args.csv)],
    )
    fraude_tipo = con.execute("""
        SELECT type,
               SUM(CASE WHEN isFraud = 1 THEN amount ELSE 0 END) AS valor
        FROM transactions GROUP BY type ORDER BY valor DESC
    """).df()
    hora = con.execute("""
        SELECT CAST(MOD(step - 1, 24) AS INTEGER) AS hora_do_dia,
               COUNT(*) AS qtd
        FROM transactions GROUP BY hora_do_dia ORDER BY hora_do_dia
    """).df()
    con.close()

    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(fraude_tipo.type, fraude_tipo.valor, color="#33546d")
    ax.set_ylabel("Valor de fraude rotulada (unidade da simulação)")
    ax.set_title("Fraude rotulada por tipo (DuckDB local, base informada)")
    fig.savefig(args.out / "fraude_por_tipo.svg", format="svg",
                bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(8, 4.2))
    ax.bar(hora.hora_do_dia, hora.qtd, color="#33546d")
    ax.set_xlabel("Hora do dia simulado")
    ax.set_ylabel("Transações")
    ax.set_title("Volume por hora do dia simulado (DuckDB local)")
    fig.savefig(args.out / "volume_por_hora.svg", format="svg",
                bbox_inches="tight")
    plt.close(fig)
    print(f"figuras SVG em {args.out}")


if __name__ == "__main__":
    main()
