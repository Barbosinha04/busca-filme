"""Busca inteligente: entende o que a pessoa quis dizer, nao so o titulo.

- Interpretacao: "filmes de terror", "comedia romantica", "melhores filmes de guerra"
  viram filtros de genero (e ordenacao por nota quando pedem "melhores").
- Significado: "brinquedos que andam e falam" -> Toy Story. Cada filme vira um vetor
  (embedding multilingue, roda local, sem chave de API) e a busca compara o vetor da
  frase com o de todos os filmes. Funciona em portugues e ingles.
- Parecidos: os vizinhos mais proximos de um filme.

Os vetores ficam na tabela movie_embeddings e em memoria (numpy). Na inicializacao
e depois de edicoes/sincronizacoes, so os filmes cujo texto mudou sao recalculados.
"""

import hashlib
import logging
import math
import re
import threading
import time
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from sqlalchemy import select

from .config import settings
from .database import SessionLocal
from .models import Movie, MovieEmbedding

log = logging.getLogger("busca_filme.semantic")

# ------------------------------------------------------------------ interpretacao da frase


def normalize(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", s)).strip()


# frase (ja normalizada) -> genero do TMDB. Frases mais longas sao testadas primeiro.
GENRE_WORDS: dict[str, str] = {
    "ficcao cientifica": "Science Fiction", "sci fi": "Science Fiction", "scifi": "Science Fiction",
    "science fiction": "Science Fiction", "ficcao": "Science Fiction",
    "velho oeste": "Western", "faroeste": "Western", "western": "Western", "westerns": "Western",
    "filme para tv": "TV Movie", "filmes para tv": "TV Movie", "tv movie": "TV Movie",
    "terror": "Horror", "horror": "Horror", "assustador": "Horror", "assustadores": "Horror",
    "comedia": "Comedy", "comedias": "Comedy", "comedy": "Comedy", "engracado": "Comedy", "engracados": "Comedy",
    "acao": "Action", "action": "Action",
    "aventura": "Adventure", "aventuras": "Adventure", "adventure": "Adventure",
    "animacao": "Animation", "animacoes": "Animation", "animation": "Animation", "animado": "Animation",
    "animados": "Animation", "desenho": "Animation", "desenhos": "Animation",
    "crime": "Crime", "crimes": "Crime", "policial": "Crime", "policiais": "Crime",
    "documentario": "Documentary", "documentarios": "Documentary", "documentary": "Documentary",
    "drama": "Drama", "dramas": "Drama",
    "familia": "Family", "family": "Family", "infantil": "Family", "infantis": "Family",
    "fantasia": "Fantasy", "fantasy": "Fantasy",
    "historia": "History", "historico": "History", "historicos": "History", "history": "History",
    "musical": "Music", "musicais": "Music", "music": "Music",
    "misterio": "Mystery", "misterios": "Mystery", "mystery": "Mystery",
    "romance": "Romance", "romances": "Romance", "romantico": "Romance", "romantica": "Romance",
    "romanticos": "Romance", "romanticas": "Romance",
    "suspense": "Thriller", "thriller": "Thriller", "thrillers": "Thriller",
    "guerra": "War", "war": "War",
}
_GENRE_PHRASES = sorted(GENRE_WORDS, key=len, reverse=True)

# palavras que nao dizem nada sobre o filme em si
FILLER = set(
    """filme filmes movie movies film films de do da dos das um uma uns umas com e o a os as sobre quero ver
    assistir me mostre mostra mostrar procuro procurando buscar busca bom bons boa boas tipo genero generos
    para pra algum alguns alguma algumas no na nos nas em of the a an with about que""".split()
)
BEST_WORDS = {"melhores", "melhor", "best", "top", "classicos", "classico", "aclamados", "premiados"}
BEST_PHRASES = ("bem avaliados", "bem avaliado", "mais bem avaliados", "nota alta", "notas altas")


# ---- periodo na frase: "antes de 2000", "entre 1990 e 1999", "anos 80", "filmes de 2012"
_YEAR = r"(?:18|19|20)\d\d"
_DECADE = r"(?:(?:19|20)\d0|\d0)"
# um ano solto ("2012", "blade runner 2049") NAO conta: pode ser o titulo do filme
_WHEN = (
    rf"(?:(?:d?os |d?as |the )?(?:anos|decadas?)(?: de| dos anos)? (?P<dec>{_DECADE})(?: e (?P<dec2>{_DECADE}))?"
    rf"|(?:the )?(?P<decs>{_DECADE})s"
    rf"|(?:d?o ano (?:de )?)?(?P<year>{_YEAR}))"
)
_PERIOD_PREFIX = r"(?:(?:lancad|feit)[oa]s? )?"
_RANGE_RE = re.compile(
    rf" {_PERIOD_PREFIX}(?:(?:entre|between|de|from) (?P<a>{_YEAR}) (?:e|a|ate|and|to) (?P<b>{_YEAR})) "
)
_BOUND_RE = re.compile(
    rf" {_PERIOD_PREFIX}(?P<op>antes|anterior(?:es)? a|before|depois|apos|after|posterior(?:es)? a|ate|until"
    rf"|a partir|desde|since)(?: de| do| da)? {_WHEN} "
)
_DECADE_RE = re.compile(rf" {_PERIOD_PREFIX}(?:de |do |da |dos |das |em |no |na |nos |nas |from )?{_WHEN} ")
_IN_YEAR_RE = re.compile(rf" {_PERIOD_PREFIX}(?:de|em|do ano|do ano de|from|in) (?P<year>{_YEAR}) ")


def _decade(d: str) -> int:
    n = int(d)
    return n if n >= 1000 else (2000 + n if n <= 20 else 1900 + n)


def _span(m: re.Match) -> tuple[int, int]:
    """Primeiro e ultimo ano do trecho: 2000 -> (2000, 2000); anos 80 -> (1980, 1989)."""
    if m["year"]:
        return int(m["year"]), int(m["year"])
    starts = [_decade(d) for d in (m["dec"] or m["decs"], m["dec2"]) if d]
    return min(starts), max(starts) + 9


def extract_period(text: str, about_movies: bool) -> tuple[str, int | None, int | None]:
    """Tira o periodo do texto (normalizado, com espaco nas pontas). Devolve (texto, ano inicial, ano final)."""
    lo: int | None = None
    hi: int | None = None
    if m := _RANGE_RE.search(text):
        lo, hi = sorted((int(m["a"]), int(m["b"])))
        return text[: m.start()] + " " + text[m.end() :], lo, hi
    while m := _BOUND_RE.search(text):  # pode haver dois: "depois de 1990 antes de 2000"
        first, last = _span(m)
        op = m["op"]
        if op.startswith(("antes", "anterior", "before")):
            hi = first - 1
        elif op in ("ate", "until"):
            hi = last
        elif op in ("a partir", "desde", "since"):
            lo = first
        else:
            lo = last + 1
        text = text[: m.start()] + " " + text[m.end() :]
    if lo is None and hi is None:
        m = _DECADE_RE.search(text)
        if m and m["year"]:
            m = None
        # "de 2012" so e periodo quando a frase fala de filmes ou de um genero
        if not m and about_movies:
            m = _IN_YEAR_RE.search(text)
            if m:
                lo = hi = int(m["year"])
        elif m:
            lo, hi = _span(m)
        if m:
            text = text[: m.start()] + " " + text[m.end() :]
    return text, lo, hi


@dataclass
class Intent:
    genres: list[str] = field(default_factory=list)
    best: bool = False
    year_from: int | None = None
    year_to: int | None = None
    text: str = ""  # a frase sem o periodo
    rest: str = ""  # o que sobrou depois de tirar genero, periodo e palavras vazias

    @property
    def only_filters(self) -> bool:
        return bool(self.genres or self.best or self.year_from or self.year_to) and not self.rest


def parse_intent(q: str) -> Intent:
    text = f" {normalize(q)} "
    it = Intent()
    about_movies = bool(re.search(r" (filmes?|movies?|films?) ", text)) or any(f" {p} " in text for p in _GENRE_PHRASES)
    text, it.year_from, it.year_to = extract_period(text, about_movies)
    it.text = text.strip() if it.year_from or it.year_to else q
    for ph in BEST_PHRASES:
        if f" {ph} " in text:
            it.best = True
            text = text.replace(f" {ph} ", " ")
    for ph in _GENRE_PHRASES:
        if f" {ph} " in text:
            g = GENRE_WORDS[ph]
            if g not in it.genres:
                it.genres.append(g)
            text = text.replace(f" {ph} ", " ")
    words = []
    for w in text.split():
        if w in BEST_WORDS:
            it.best = True
        elif w not in FILLER:
            words.append(w)
    it.rest = " ".join(words)
    return it


# ------------------------------------------------------------------ indice de vetores


def movie_text(m: Movie) -> str:
    """Texto que representa o filme. O modelo le ~128 tokens: o mais importante vem primeiro."""
    titles = [m.title_pt, m.title] + ([m.original_title] if m.original_title not in (m.title, m.title_pt) else [])
    parts = [" / ".join(t for t in titles if t)]
    if m.genres:
        parts.append(", ".join(m.genres))
    # palavras-chave antes da sinopse: sao curtas e muito descritivas ("iceberg", "time travel")
    if m.keywords:
        parts.append(", ".join(m.keywords[:12]))
    overview = m.overview_pt or m.overview
    if overview:
        parts.append(overview)
    return ". ".join(parts)


def _hash(text: str) -> str:
    return hashlib.sha1(f"{settings.semantic_model}|{text}".encode()).hexdigest()


class OnnxModel:
    """Mesma conta do fastembed (media dos tokens), so com onnxruntime + tokenizers: cabe no limite da Vercel."""

    def __init__(self, folder: str):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tok = Tokenizer.from_file(str(Path(folder) / "tokenizer.json"))
        self.tok.enable_truncation(max_length=128)
        self.tok.enable_padding(pad_id=self.tok.token_to_id("<pad>"), pad_token="<pad>")
        self.session = ort.InferenceSession(
            str(Path(folder) / "model_optimized.onnx"), providers=["CPUExecutionProvider"]
        )
        self.inputs = {i.name for i in self.session.get_inputs()}

    def embed(self, texts: list[str], batch_size: int = 32):
        for i in range(0, len(texts), batch_size):
            enc = self.tok.encode_batch(texts[i : i + batch_size])
            ids = np.array([e.ids for e in enc], dtype=np.int64)
            mask = np.array([e.attention_mask for e in enc], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            out = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
            m = mask[..., None]
            yield from (out * m).sum(axis=1) / np.maximum(m.sum(axis=1), 1)


class SemanticIndex:
    def __init__(self):
        self._model = None
        self._model_lock = threading.Lock()
        self.ids = np.zeros(0, dtype=np.int64)
        self.matrix = np.zeros((0, 0), dtype=np.float32)
        self.pos: dict[int, int] = {}
        self._build_lock = threading.Lock()
        self._dirty = threading.Event()
        self.status = {"enabled": settings.semantic_search, "ready": False, "building": False,
                       "indexed": 0, "total": 0, "message": "", "error": None}

    # -------- modelo
    def model(self):
        with self._model_lock:
            if self._model is None and settings.semantic_model_dir:
                self._model = OnnxModel(settings.semantic_model_dir)
            elif self._model is None:
                from fastembed import TextEmbedding  # import pesado: so quando precisa

                self.status["message"] = "Carregando modelo de linguagem (o primeiro uso baixa ~1 GB)..."
                self._model = TextEmbedding(settings.semantic_model, cache_dir=settings.semantic_cache_dir)
            return self._model

    def embed(self, texts: list[str]) -> np.ndarray:
        v = np.array(list(self.model().embed(texts, batch_size=32)), dtype=np.float32)
        v /= np.linalg.norm(v, axis=1, keepdims=True) + 1e-9
        return v

    @property
    def ready(self) -> bool:
        return len(self.ids) > 0

    # -------- construcao / atualizacao
    def schedule_refresh(self, movie_id: int | None = None):
        """Pede uma atualizacao em segundo plano (so recalcula filmes cujo texto mudou)."""
        if not settings.semantic_search:
            return
        if settings.serverless:  # nao ha segundo plano: recalcula so o filme editado, na hora
            try:
                self._refresh_serverless(movie_id)
                self.status["error"] = None
            except Exception as e:  # noqa: BLE001
                log.exception("Falha ao carregar o indice semantico")
                self.status.update(error=str(e), message="Erro ao montar o índice")
            return
        self._dirty.set()
        if not self._build_lock.locked():
            threading.Thread(target=self._refresh_loop, daemon=True, name="semantic-index").start()

    def _refresh_loop(self):
        with self._build_lock:
            while self._dirty.is_set():
                self._dirty.clear()
                try:
                    self._refresh()
                    self.status["error"] = None
                except Exception as e:  # noqa: BLE001
                    log.exception("Falha ao montar o indice semantico")
                    self.status["error"] = str(e)
                    self.status["message"] = "Erro ao montar o índice"
                finally:
                    self.status["building"] = False

    def _refresh(self):
        self.status["building"] = True
        db = SessionLocal()
        try:
            movies = db.scalars(select(Movie)).all()
            stored = {e.movie_id: e for e in db.scalars(select(MovieEmbedding))}
            texts = {m.id: movie_text(m) for m in movies}
            hashes = {mid: _hash(t) for mid, t in texts.items()}
            todo = [mid for mid in texts if mid not in stored or stored[mid].text_hash != hashes[mid]]
            self.status["total"] = len(movies)
            # vetores antigos continuam valendo ate serem recalculados
            vectors = {mid: np.frombuffer(e.vector, dtype=np.float32) for mid, e in stored.items() if mid in texts}
            self.status["indexed"] = len(vectors) - len([m for m in todo if m in vectors])
            if vectors:
                self._swap(vectors)

            if todo:
                log.info("Indice semantico: calculando %d filmes", len(todo))
                self.model()
                start = time.time()
                batch = 64
                for i in range(0, len(todo), batch):
                    chunk = todo[i : i + batch]
                    vecs = self.embed([texts[mid] for mid in chunk])
                    for mid, v in zip(chunk, vecs):
                        vectors[mid] = v
                        row = stored.get(mid)
                        if row is None:
                            row = MovieEmbedding(movie_id=mid)
                            db.add(row)
                            stored[mid] = row
                        row.model, row.text_hash, row.vector = settings.semantic_model, hashes[mid], v.tobytes()
                    db.commit()
                    done = i + len(chunk)
                    self.status["indexed"] = len(texts) - (len(todo) - done)
                    eta = (time.time() - start) / done * (len(todo) - done)
                    self.status["message"] = f"Indexando filmes: {done}/{len(todo)} (faltam ~{math.ceil(eta / 60)} min)"
                    if (i // batch) % 10 == 9:  # libera resultados parciais
                        self._swap(vectors)
            self._swap(vectors)
            self.status.update(ready=True, indexed=len(vectors))
            self.embed(["aquecimento"])  # carrega o modelo agora, para a 1a busca nao demorar
            self.status["message"] = "Pronto"
            log.info("Indice semantico pronto: %d filmes", len(vectors))
        finally:
            db.close()

    def _refresh_serverless(self, movie_id: int | None):
        with self._build_lock, SessionLocal() as db:
            if movie_id is not None and (m := db.get(Movie, movie_id)):
                text = movie_text(m)
                row = db.get(MovieEmbedding, movie_id)
                if row is None or row.text_hash != _hash(text):
                    if row is None:
                        row = MovieEmbedding(movie_id=movie_id)
                        db.add(row)
                    row.model, row.text_hash = settings.semantic_model, _hash(text)
                    row.vector = self.embed([text])[0].tobytes()
                    db.commit()
            # os vetores vem do arquivo publicado; do banco, so os que mudaram depois (economiza trafego)
            base: dict[int, tuple[str, np.ndarray]] = {}
            if settings.semantic_base_file:
                with np.load(settings.semantic_base_file) as z:
                    base = {int(i): (str(h), v) for i, h, v in zip(z["ids"], z["hashes"], z["vectors"])}
            current = dict(db.execute(select(MovieEmbedding.movie_id, MovieEmbedding.text_hash)).all())
            vectors = {i: base[i][1] for i, h in current.items() if i in base and base[i][0] == h}
            changed = [i for i in current if i not in vectors]
            if changed:
                q = select(MovieEmbedding.movie_id, MovieEmbedding.vector).where(MovieEmbedding.movie_id.in_(changed))
                vectors.update({i: np.frombuffer(v, dtype=np.float32) for i, v in db.execute(q)})
            self._swap(vectors)
            self.status.update(ready=True, indexed=len(vectors), total=len(vectors), message="Pronto")

    def _swap(self, vectors: dict[int, np.ndarray]):
        ids = np.fromiter(vectors.keys(), dtype=np.int64, count=len(vectors))
        matrix = np.vstack([vectors[i] for i in ids]) if len(ids) else np.zeros((0, 0), np.float32)
        self.ids, self.matrix, self.pos = ids, matrix, {int(m): k for k, m in enumerate(ids)}

    # -------- consultas
    def search(self, text: str, limit: int = 300) -> list[tuple[int, float]]:
        ids, matrix = self.ids, self.matrix
        if not len(ids):
            return []
        scores = matrix @ self.embed([text])[0]
        top = np.argpartition(-scores, min(limit, len(scores) - 1))[:limit]
        top = top[np.argsort(-scores[top])]
        return [(int(ids[k]), float(scores[k])) for k in top]

    def similar(self, movie_id: int, limit: int = 50) -> list[tuple[int, float]]:
        ids, matrix, pos = self.ids, self.matrix, self.pos
        k = pos.get(movie_id)
        if k is None:
            return []
        scores = matrix @ matrix[k]
        scores[k] = -1
        top = np.argpartition(-scores, min(limit, len(scores) - 1))[:limit]
        top = top[np.argsort(-scores[top])]
        return [(int(ids[j]), float(scores[j])) for j in top]


index = SemanticIndex()
