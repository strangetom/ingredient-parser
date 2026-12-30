#!/usr/bin/env python3


import argparse
import csv
import gzip
import sqlite3
from dataclasses import dataclass
from pathlib import Path


@dataclass
class FDCIngredient:
    fdc_id: int
    data_type: str
    description: str
    fdc_category: str
    cluster_category: str


if __name__ == "__main__":
    parser = argparse.ArgumentParser(
        description="Generate CSV for foundation food matching."
    )
    parser.add_argument(
        "--database",
        help="Path to food.csv exporting from Food Data Central.",
        type=Path,
        required=True,
    )
    parser.add_argument(
        "--output",
        help="Path to save gzipped csv file to.",
        type=Path,
        default=Path("ingredient_parser/en/data/fdc_ingredients.csv.gz"),
    )
    args = parser.parse_args()

    with sqlite3.connect(args.database) as conn:
        c = conn.cursor()
        c.execute("""
            SELECT fdc_id, data_type, description, fdc_category, leaf
            FROM fdc_ingredients
            INNER JOIN leaf_categories
            ON fdc_ingredients.leaf_category = leaf_categories.category_id
        """)
        entries = [FDCIngredient(*row) for row in c.fetchall()]
    conn.close()

    with gzip.open(args.output, "wt") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "fdc_id",
                "data_type",
                "description",
                "fdc_category",
                "cluster",
            ],
        )
        writer.writeheader()
        for fdc in entries:
            writer.writerow(
                {
                    "fdc_id": fdc.fdc_id,
                    "data_type": fdc.data_type,
                    "description": fdc.description,
                    "fdc_category": fdc.fdc_category,
                    "cluster": fdc.cluster_category,
                }
            )
        print(f"Data written to {args.output}.")
