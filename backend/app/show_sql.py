"""Fixed, read-only SQL for the local teaching demo."""
from app.bootstrap import statements
from app.core.config import ROOT
from app.core.db import read_connection

if __name__ == "__main__":
    with read_connection() as db, db.cursor() as cursor:
        for query in statements(ROOT / "sql/004_queries.sql"):
            print("\n" + "=" * 62 + "\n" + query + "\n")
            cursor.execute(query)
            print(" | ".join(column[0] for column in cursor.description))
            for row in cursor.fetchall():
                print(" | ".join(str(cell) for cell in row.values()))
