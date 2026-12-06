import psycopg2
import os
from psycopg2 import sql
from dotenv import load_dotenv



def validate_database(conn):

    tables = ['agencies', 'complaint_types', 'boroughs', 'requests']

    with conn.cursor() as cur:
        for table in tables:
            print(f"\nValidating {table}...")

            # Count total rows
            query = sql.SQL(
                "SELECT COUNT(*) FROM {}"
            ).format(sql.Identifier('public', table))
            cur.execute(query)
            total_rows = cur.fetchone()[0]

            print(f"Total rows: {total_rows}")

            # Retrieve column names
            cur.execute("""
                SELECT column_name
                FROM information_schema.columns
                WHERE table_schema = 'public'
                  AND table_name = %s;
            """, (table,))

            columns = [row[0] for row in cur.fetchall()]

            # Count NULLs in each column
            for column in columns:

                query = sql.SQL(
                    "SELECT COUNT(*) FROM {} WHERE {} IS NULL"
                ).format(
                    sql.Identifier('public', table),
                    sql.Identifier(column)
                )

                cur.execute(query)
                null_count = cur.fetchone()[0]

                print(f"{column}: {null_count} NULL values")

        # Check invalid request dates
        cur.execute("""
            SELECT COUNT(*)
            FROM public.requests
            WHERE closed_date < created_date;
        """)

        invalid_dates = cur.fetchone()[0]
        print(f"\nInvalid date sequences: {invalid_dates}")


def main():
    # load environment variables
    load_dotenv()

    # Connect to PostgreSQL
    conn = psycopg2.connect(
            host=os.getenv("PGHOST"),
            port=os.getenv("PGPORT"),
            database=os.getenv("PGDATABASE"),
            user=os.getenv("PGUSER"),
            password=os.getenv("PGPASSWORD")
        )
    # Run validate_database()
    validate_database(conn)
    # Close connection
    conn.close()
    pass

if __name__ == "__main__":
    main()