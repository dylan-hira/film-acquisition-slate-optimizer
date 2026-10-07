"""
Film Acquisition Database Preparation Script

Purpose:
    Converts the project's original movie, revenue, Sundance, and Netflix
    datasets into standardized CSV files that can be imported into the
    Supabase PostgreSQL database.

Inputs:
    Reads seven source files from data/incoming:
        - OMDb/TMDb enriched movie data
        - Engineered movie features
        - Film-level revenue estimates
        - Revenue component estimates
        - Excluded-film records
        - Sundance acquisition workbook
        - Netflix engagement data

Processing:
    - Extracts the Films worksheet from the Sundance Excel workbook.
    - Converts column names to lowercase snake_case.
    - Removes completely empty columns and surrounding whitespace.
    - Replaces infinite values with missing values.
    - Converts whole-number floats such as 12.0 to integers such as 12.
    - Adds a unique row ID to the Netflix dataset.
    - Checks expected row counts.
    - Checks important identifiers for duplicates.
    - Confirms that revenue estimates, exclusions, and components reconcile.

Outputs:
    Writes seven database-ready CSV files to data/database_ready:
        - movies_source_v1.csv
        - movie_features_v1.csv
        - revenue_estimates_v1.csv
        - revenue_components_v1.csv
        - revenue_exclusions_v1.csv
        - sundance_films_v1.csv
        - netflix_engagement_v1.csv

Notes:
    The script does not modify the original files in data/incoming.
    Re-running it replaces the generated database-ready CSV files.
"""

from pathlib import Path
import re
import unicodedata

import numpy as np
import pandas as pd


# ---------------------------------------------------------
# Folder configuration
# ---------------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[1]
INCOMING_DIR = PROJECT_ROOT / "data" / "incoming"
OUTPUT_DIR = PROJECT_ROOT / "data" / "database_ready"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------
# Column and dataframe cleaning functions
# ---------------------------------------------------------

def normalize_column_name(column_name):
    """
    Convert a column name into PostgreSQL-friendly snake_case.

    Examples:
        Movie ID       -> movie_id
        Runtime (mins) -> runtime_mins
        2023 Hours     -> year_2023_hours
    """
    name = str(column_name)

    # Remove accents and other unsupported characters.
    name = unicodedata.normalize("NFKD", name)
    name = name.encode("ascii", "ignore").decode("ascii")

    name = name.lower().strip()
    name = name.replace("&", " and ")
    name = name.replace("%", " pct ")

    # Replace spaces, punctuation, and brackets with underscores.
    name = re.sub(r"[^a-z0-9]+", "_", name)
    name = name.strip("_")

    if not name:
        name = "unnamed_column"

    # PostgreSQL column names should not start with a number.
    if name[0].isdigit():
        name = f"year_{name}"

    # PostgreSQL identifiers have a 63-character limit.
    if len(name) > 63:
        name = name[:63].rstrip("_")

    return name


def clean_dataframe(dataframe):
    """Perform limited cleaning needed for dependable CSV imports."""
    dataframe = dataframe.copy()

    # Remove columns that contain no data.
    dataframe = dataframe.dropna(axis=1, how="all")

    # Normalize the column names.
    normalized_columns = [
        normalize_column_name(column)
        for column in dataframe.columns
    ]

    # Stop if two original columns produce the same normalized name.
    duplicate_columns = pd.Series(normalized_columns)
    duplicate_columns = duplicate_columns[
        duplicate_columns.duplicated(keep=False)
    ].tolist()

    if duplicate_columns:
        raise ValueError(
            "Duplicate column names were created during normalization: "
            f"{duplicate_columns}"
        )

    dataframe.columns = normalized_columns

    # Remove leading and trailing whitespace from text.
    for column in dataframe.select_dtypes(include=["object"]).columns:
        dataframe[column] = dataframe[column].map(
            lambda value: value.strip()
            if isinstance(value, str)
            else value
        )

        # Convert empty strings to missing values.
        dataframe[column] = dataframe[column].replace("", pd.NA)

    # PostgreSQL CSV imports cannot reliably interpret infinity.
    dataframe = dataframe.replace([np.inf, -np.inf], pd.NA)

    # Convert float columns containing only whole numbers.
    # This prevents values such as 12.0 from being rejected by
    # PostgreSQL columns inferred as bigint.
    for column in dataframe.select_dtypes(include=["float"]).columns:
        non_missing_values = dataframe[column].dropna()

        if (
            not non_missing_values.empty
            and np.isclose(
                non_missing_values % 1,
                0
            ).all()
        ):
            dataframe[column] = dataframe[column].astype("Int64")

    # Convert actual datetime columns to ISO date strings.
    for column in dataframe.select_dtypes(
        include=["datetime64[ns]", "datetimetz"]
    ).columns:
        dataframe[column] = dataframe[column].dt.strftime(
            "%Y-%m-%d"
        )

    return dataframe


# ---------------------------------------------------------
# File reading and export functions
# ---------------------------------------------------------

def read_csv(filename):
    """Read a CSV file from data/incoming."""
    path = INCOMING_DIR / filename

    if not path.exists():
        raise FileNotFoundError(
            f"Could not find the required input file:\n{path}"
        )

    return pd.read_csv(
        path,
        encoding="utf-8-sig",
        low_memory=False
    )


def require_row_count(dataframe, expected_rows, table_name):
    """Verify that a dataset contains the expected number of rows."""
    actual_rows = len(dataframe)

    if actual_rows != expected_rows:
        raise ValueError(
            f"{table_name}: expected {expected_rows:,} rows, "
            f"but found {actual_rows:,}."
        )


def require_unique(dataframe, columns, table_name):
    """Verify that the proposed key columns contain no duplicates."""
    duplicate_count = dataframe.duplicated(
        subset=columns,
        keep=False
    ).sum()

    if duplicate_count:
        raise ValueError(
            f"{table_name}: found {duplicate_count:,} rows with "
            f"duplicate values in the proposed key columns {columns}."
        )


def export_csv(dataframe, filename):
    """Write a database-ready CSV to data/database_ready."""
    output_path = OUTPUT_DIR / filename

    dataframe.to_csv(
        output_path,
        index=False,
        encoding="utf-8",
        na_rep="",
        lineterminator="\n"
    )

    print(
        f"Created {filename}: "
        f"{len(dataframe):,} rows and "
        f"{len(dataframe.columns):,} columns"
    )


# ---------------------------------------------------------
# Confirm that the input and output folders exist
# ---------------------------------------------------------

if not INCOMING_DIR.exists():
    raise FileNotFoundError(
        f"The incoming data folder does not exist:\n{INCOMING_DIR}"
    )


# ---------------------------------------------------------
# Read the six source CSV files
# ---------------------------------------------------------

movies_source = read_csv(
    "omdb_enriched_data_lessbias.csv"
)

movie_features = read_csv(
    "df-2.csv"
)

revenue_estimates = read_csv(
    "film_summary.csv"
)

revenue_components = read_csv(
    "film_components.csv"
)

revenue_exclusions = read_csv(
    "excluded_films.csv"
)

netflix_engagement = read_csv(
    "netflix_data_2023_2026_h1.csv"
)


# ---------------------------------------------------------
# Read the Sundance Excel workbook
# ---------------------------------------------------------

sundance_path = (
    INCOMING_DIR
    / "sundance_2021_2025_acquisitions_20260928.xlsx"
)

if not sundance_path.exists():
    raise FileNotFoundError(
        f"Could not find the Sundance workbook:\n{sundance_path}"
    )

sundance_films = pd.read_excel(
    sundance_path,
    sheet_name="Films",
    engine="openpyxl"
)

# Remove blank formatted rows below the actual records.
sundance_films = sundance_films[
    sundance_films["film_id"].notna()
].copy()


# ---------------------------------------------------------
# Normalize all seven datasets
# ---------------------------------------------------------

movies_source = clean_dataframe(movies_source)
movie_features = clean_dataframe(movie_features)
revenue_estimates = clean_dataframe(revenue_estimates)
revenue_components = clean_dataframe(revenue_components)
revenue_exclusions = clean_dataframe(revenue_exclusions)
sundance_films = clean_dataframe(sundance_films)
netflix_engagement = clean_dataframe(netflix_engagement)


# Netflix does not have a durable source identifier,
# so create a stable ID based on its current row order.
netflix_engagement.insert(
    0,
    "netflix_row_id",
    range(1, len(netflix_engagement) + 1)
)


# ---------------------------------------------------------
# Validate expected row counts
# ---------------------------------------------------------

require_row_count(
    movies_source,
    1848,
    "movies_source_v1"
)

require_row_count(
    movie_features,
    1848,
    "movie_features_v1"
)

require_row_count(
    revenue_estimates,
    1234,
    "revenue_estimates_v1"
)

require_row_count(
    revenue_components,
    14808,
    "revenue_components_v1"
)

require_row_count(
    revenue_exclusions,
    614,
    "revenue_exclusions_v1"
)

require_row_count(
    sundance_films,
    532,
    "sundance_films_v1"
)

require_row_count(
    netflix_engagement,
    32576,
    "netflix_engagement_v1"
)


# ---------------------------------------------------------
# Validate proposed primary keys
# ---------------------------------------------------------

require_unique(
    movies_source,
    ["movie_id"],
    "movies_source_v1"
)

require_unique(
    movie_features,
    ["movie_id"],
    "movie_features_v1"
)

require_unique(
    revenue_estimates,
    ["imdb_id"],
    "revenue_estimates_v1"
)

require_unique(
    revenue_components,
    ["imdb_id", "component"],
    "revenue_components_v1"
)

require_unique(
    revenue_exclusions,
    ["imdb_id"],
    "revenue_exclusions_v1"
)

require_unique(
    sundance_films,
    ["film_id"],
    "sundance_films_v1"
)

require_unique(
    netflix_engagement,
    ["netflix_row_id"],
    "netflix_engagement_v1"
)


# ---------------------------------------------------------
# Validate relationships between datasets
# ---------------------------------------------------------

source_movie_ids = set(
    movies_source["movie_id"]
    .dropna()
    .astype(str)
)

feature_movie_ids = set(
    movie_features["movie_id"]
    .dropna()
    .astype(str)
)

if source_movie_ids != feature_movie_ids:
    raise ValueError(
        "The source movie dataset and feature dataset do not "
        "contain the same set of movie IDs."
    )


# Included revenue estimates plus excluded films should
# reconcile to all 1,848 films.
if (
    len(revenue_estimates)
    + len(revenue_exclusions)
    != len(movie_features)
):
    raise ValueError(
        "Revenue estimates plus revenue exclusions do not "
        "equal the number of movie-feature records."
    )


# Every included film should have exactly 12 estimated
# waterfall components.
components_per_film = (
    revenue_components
    .groupby("imdb_id")["component"]
    .nunique()
)

if not components_per_film.eq(12).all():
    raise ValueError(
        "Every included film should have exactly "
        "12 revenue components."
    )


# ---------------------------------------------------------
# Export the seven database-ready CSV files
# ---------------------------------------------------------

export_csv(
    movies_source,
    "movies_source_v1.csv"
)

export_csv(
    movie_features,
    "movie_features_v1.csv"
)

export_csv(
    revenue_estimates,
    "revenue_estimates_v1.csv"
)

export_csv(
    revenue_components,
    "revenue_components_v1.csv"
)

export_csv(
    revenue_exclusions,
    "revenue_exclusions_v1.csv"
)

export_csv(
    sundance_films,
    "sundance_films_v1.csv"
)

export_csv(
    netflix_engagement,
    "netflix_engagement_v1.csv"
)


# ---------------------------------------------------------
# Completion message
# ---------------------------------------------------------

print()
print("All database-ready files were created successfully.")
print(f"Output folder: {OUTPUT_DIR}")