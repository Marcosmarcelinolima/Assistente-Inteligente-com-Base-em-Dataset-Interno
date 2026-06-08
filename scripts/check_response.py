import requests
import json
import os
from pathlib import Path

try:
    print("Enviando requisição para a API local...")
    token = os.environ.get("APP_SESSION_TOKEN", "").strip()
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    response = requests.post(
        "http://127.0.0.1:5000/api/search",
        headers=headers,
        json={"query": "Caixa travado na filial 11", "perfil": "suporte"}
    )
    print("Status Code:", response.status_code)
    if response.status_code == 200:
        data = response.json()
        output_path = Path(__file__).resolve().parents[1] / "data" / "api_response.json"
        output_path.parent.mkdir(exist_ok=True)
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=4)
        print(f"Resposta salva com sucesso em {output_path}!")
    else:
        print("Erro:", response.text)
except Exception as e:
    print("Erro no script de teste:", e)
