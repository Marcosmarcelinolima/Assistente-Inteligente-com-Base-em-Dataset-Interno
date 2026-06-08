import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import connect_db

conn = connect_db()
cur = conn.cursor()
cur.execute(
    """
    SELECT id, id_caso, assunto, status, tipo, resumo_executivo,
           problema_relatado, solucao_aplicada, tags, historico_completo
    FROM public.tickets
    WHERE assunto ILIKE '%titular%'
       OR resumo_executivo ILIKE '%titular%'
       OR problema_relatado ILIKE '%titular%'
       OR solucao_aplicada ILIKE '%titular%'
       OR historico_completo ILIKE '%titular%'
    LIMIT 12
    """
)
rows = cur.fetchall()
print("rows", len(rows))
for row in rows:
    print("---")
    for value in row:
        print(str(value or "")[:700].replace("\n", " "))
cur.close()
conn.close()
