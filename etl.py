import numpy
import pandas as pd
from dotenv import load_dotenv
import os
import psycopg2
from pathlib import Path
from psycopg2.extras import execute_values
import time
import numpy as np


def extract_lookup_tables(df):
    # Extract unique agencies
    df_agency = (
    df[['agency', 'agency_name']]
    .dropna()
    .drop_duplicates()
    .rename(columns={'agency': 'agency_code'})
    .reset_index(drop=True)
)
    # Extract unique complaint types
    df_complaint_type = (
        df[['complaint_type']]
        .dropna()
        .drop_duplicates()
        .reset_index(drop=True)
    )
    # Extract unique boroughs
    df_borough = (
        df[['borough']]
        .dropna()
        .drop_duplicates()
        .rename(columns={'borough': 'borough_name'})
        .reset_index(drop=True)
    )
    # Return all three DataFrames
    return df_agency, df_complaint_type, df_borough


def load_lookup_tables(conn, agencies, complaint_types, boroughs):
    # Insert records into PostgreSQL
    with conn.cursor() as cur:
        # Insert agencies
        for _, row in agencies.iterrows():
            cur.execute("""
                INSERT INTO public.agencies (agency_code, agency_name)
                VALUES (%s, %s)
                ON CONFLICT (agency_code) DO NOTHING;
            """, (row['agency_code'], row['agency_name']))

        # Insert complaint types
        for _, row in complaint_types.iterrows():
            cur.execute("""
                INSERT INTO public.complaint_types (complaint_type)
                VALUES (%s)
                ON CONFLICT (complaint_type) DO NOTHING;
            """, (row['complaint_type'],))

        # Insert boroughs
        for _, row in boroughs.iterrows():
            cur.execute("""
                INSERT INTO public.boroughs (borough_name)
                VALUES (%s)
                ON CONFLICT (borough_name) DO NOTHING;
            """, (row['borough_name'],))
    # Handle duplicate values
    # Commit changes
    conn.commit()

def transform_requests(df, conn):
    requests_df = df.copy()

    optional_columns = [
        "descriptor",
        "closed_date",
        "status",
        "incident_zip",
        "latitude",
        "longitude",
        "resolution_description"
    ]

    for col in optional_columns:
        if col not in requests_df.columns:
            requests_df[col] = None
    # 2. Retrieve lookup tables from PostgreSQL
    with conn.cursor() as cur:

        # Retrieve complaint types
        cur.execute("""
            SELECT complaint_type_id, complaint_type
            FROM public.complaint_types;
        """)

        complaint_lookup = pd.DataFrame(cur.fetchall(), columns=['complaint_type_id', 'complaint_type'])

        #retrieve boroughs
        cur.execute('''
            SELECT borough_id, borough_name
            FROM public.boroughs;''')

        borough_lookup = pd.DataFrame(cur.fetchall(), columns=['borough_id', 'borough_name'])


    # Merge df_requests with complaint_lookup
    requests_df = requests_df.merge(complaint_lookup, how='left', on='complaint_type', validate='m:1')

    #Merge df_requests with borough_lookup
    requests_df = requests_df.merge(borough_lookup, how='left', left_on='borough', right_on='borough_name', validate='m:1')

    # Rename agency to agency_code
    requests_df = requests_df.rename(columns={'agency': 'agency_code'})

    print(requests_df.shape)
    print(requests_df['complaint_type_id'].isna().sum())
    print(requests_df['borough_id'].isna().sum())
    print(requests_df['unique_key'].duplicated().sum())

    # Convert identifiers
    requests_df['unique_key'] = requests_df['unique_key'].astype(int)
    requests_df['complaint_type_id'] = requests_df['complaint_type_id'].astype('Int64')  # Nullable integer type
    requests_df['borough_id'] = requests_df['borough_id'].astype('Int64')  # Nullable integer type

    #Convert dates
    requests_df['created_date'] = pd.to_datetime(requests_df['created_date'], errors='raise')
    requests_df['closed_date'] = pd.to_datetime(requests_df['closed_date'], errors='coerce')

    # Convert geographical coordinates
    requests_df['latitude'] = pd.to_numeric(requests_df['latitude'], errors='coerce')
    requests_df['longitude'] = pd.to_numeric(requests_df['longitude'], errors='coerce')

    requests_df = requests_df[['unique_key', 
                   'agency_code',
                   'complaint_type_id',
                   'borough_id',
                   'descriptor',
                   'created_date',
                   'closed_date',
                   'status',
                   'incident_zip',
                   'latitude',
                   'longitude',
                   'resolution_description',]]

    # Validate transformed DataFrame
    print("\n--- Data Validation ---")

    # Check row counts
    print("Original rows:", len(df))
    print("Transformed rows:", len(requests_df))
    print("Row counts match:", len(df) == len(requests_df))

    # Check for duplicate primary keys
    print("Duplicate request IDs:", requests_df['unique_key'].duplicated().sum())

    # Check for missing foreign keys
    print("Missing complaint type IDs:",requests_df['complaint_type_id'].isna().sum())

    print("Missing borough IDs:",requests_df['borough_id'].isna().sum())

    print("Missing agency codes:",requests_df['agency_code'].isna().sum())
    return requests_df

def load_requests(conn, requests_df):
    start = time.perf_counter()
    with conn.cursor() as cur:
        # Prepare the insert query
        insert_query = """
            INSERT INTO public.requests (
                unique_key, agency_code, complaint_type_id, borough_id,
                descriptor, created_date, closed_date, status,
                incident_zip, latitude, longitude, resolution_description
            ) VALUES %s
            ON CONFLICT (unique_key) DO NOTHING;
        """

        # Convert DataFrame into SQL-compatible records
        values = []

        for row in requests_df.itertuples(index=False, name=None):
            cleaned_row = []

            for value in row:
                if pd.isna(value):
                    cleaned_row.append(None)

                elif isinstance(value, pd.Timestamp):
                    cleaned_row.append(value.to_pydatetime())

                elif isinstance(value, np.generic):
                    cleaned_row.append(value.item())

                else:
                    cleaned_row.append(value)

            values.append(tuple(cleaned_row))
    

        # Use execute_values for efficient bulk insert
        execute_values(cur, insert_query, values)
    conn.commit()
    end = time.perf_counter()
    print(f"Time taken to load requests: {end - start:.2f} seconds")


def main():
    load_dotenv()

    data_dir = Path("data/raw/daily")

    # Only load records from 2025
    files = sorted(data_dir.glob("batch_2025-*.json"))

    if not files:
        raise FileNotFoundError("No 2025 JSON batches found.")

    print(f"Found {len(files)} JSON files.")

    conn = psycopg2.connect(
        host=os.getenv("PGHOST"),
        port=os.getenv("PGPORT"),
        database=os.getenv("PGDATABASE"),
        user=os.getenv("PGUSER"),
        password=os.getenv("PGPASSWORD")
    )

    try:
        for i, file in enumerate(files, start=1):
            print(f"\nProcessing {file.name}")

            df = pd.read_json(
                file,
                dtype={
                    "unique_key": str,
                    "incident_zip": str
                }
            )

            # Extract lookup values
            agencies, complaint_types, boroughs = extract_lookup_tables(df)

            # Insert lookup records
            load_lookup_tables(conn, agencies, complaint_types, boroughs)

            # Transform requests
            requests_df = transform_requests(df, conn)

            # Insert requests
            load_requests(conn, requests_df)

            if i % 100 == 0 or i == len(files):
                print(f"Progress: {i}/{len(files)} files processed")

    finally:
        conn.close()

    print("\nETL completed.")




if __name__ == "__main__":
    main()