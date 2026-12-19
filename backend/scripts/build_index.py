"""Monta/atualiza o indice da busca inteligente (vetores de significado dos filmes).

Uso (dentro de backend/):  python -m scripts.build_index
O servidor tambem faz isso sozinho ao iniciar; este script e util para fazer antes, fora do ar.
Primeira vez: baixa o modelo (~1 GB) e leva alguns minutos para ~4.800 filmes.
"""

import time

from app.database import Base, engine
from app.semantic import index


def main():
    Base.metadata.create_all(engine)
    index._dirty.set()
    last = ""
    import threading

    t = threading.Thread(target=index._refresh_loop)
    t.start()
    while t.is_alive():
        msg = index.status["message"]
        if msg != last:
            print(msg, flush=True)
            last = msg
        time.sleep(2)
    if index.status["error"]:
        raise SystemExit(f"ERRO: {index.status['error']}")
    print(f"Pronto: {index.status['indexed']} filmes indexados.")


if __name__ == "__main__":
    main()
