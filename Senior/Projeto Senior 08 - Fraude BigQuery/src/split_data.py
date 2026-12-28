"""Divide um CSV grande em partes (ex.: upload em lotes).

Uso:
    python split_data.py --input paysim.csv --output-dir data/raw --splits 5
"""

import argparse
from pathlib import Path

import pandas as pd


def split_csv(input_file: Path, output_dir: Path, n_splits: int = 5) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    df = pd.read_csv(input_file)
    total = len(df)
    por_parte = (total + n_splits - 1) // n_splits
    print(f"Total de linhas: {total}; por arquivo: até {por_parte}")
    for i in range(n_splits):
        parte = df.iloc[i * por_parte:(i + 1) * por_parte]
        if parte.empty:
            break
        destino = output_dir / f"paysim_part_{i + 1}.csv"
        parte.to_csv(destino, index=False)
        print(f"Salvo: {destino} ({len(parte)} linhas)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--splits", type=int, default=5)
    args = parser.parse_args()
    split_csv(args.input, args.output_dir, args.splits)
