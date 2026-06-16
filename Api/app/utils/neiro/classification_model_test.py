import asyncio
import os
import pickle
import re
import sys
import types
from collections import defaultdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Sequence

import numpy as np
from gensim.models import KeyedVectors


os.environ.setdefault("LOKY_MAX_CPU_COUNT", "1")

MODEL_PATH = "models/lgbm_classifier.pkl"
FASTTEXT_DIM = 300
FASTTEXT_LIMIT = 100000
USE_FASTTEXT = True
USE_ABBREVIATIONS = False
USE_REPLACEMENTS = False


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[4]


def _candidate_fasttext_paths(model_path: Path) -> list[Path]:
    env_path = os.getenv("VOICE_FASTTEXT_PATH")
    candidates = []
    if env_path:
        candidates.append(Path(env_path))

    neiro_dir = Path(__file__).resolve().parent
    candidates.extend(
        [
            model_path.parent / "cc.ru.300.vec",
            neiro_dir / "utils" / "cc.ru.300.vec",
            neiro_dir.parent / "utils" / "cc.ru.300.vec",
            _repo_root() / "Project_Golos" / "utils" / "cc.ru.300.vec",
        ]
    )
    return candidates


def _resolve_fasttext_path(model_path: Path) -> Path:
    for candidate in _candidate_fasttext_paths(model_path):
        if candidate.exists():
            return candidate
    searched = "\n".join(str(path) for path in _candidate_fasttext_paths(model_path))
    raise FileNotFoundError(
        "FastText vectors were not found. Set VOICE_FASTTEXT_PATH or put "
        f"cc.ru.300.vec in one of these locations:\n{searched}"
    )


class TextPreprocessor:
    """Text preprocessor compatible with the LightGBM training pipeline."""

    def __init__(self):
        self.abbrev_vocab = (
            self._load_json("utils/abbreviations.json")
            if USE_ABBREVIATIONS
            else defaultdict(str)
        )
        self.replacements = (
            self._load_json("utils/replacements.json")
            if USE_REPLACEMENTS
            else defaultdict(str)
        )
        self.stop_words = {
            "сегодня",
            "вчера",
            "завтра",
            "дня",
            "вечера",
            "ночи",
            "часа",
            "часов",
            "минут",
            "утра",
            "в",
            "во",
            "на",
            "и",
            "с",
            "по",
            "к",
            "от",
            "до",
            "для",
            "при",
            "о",
            "об",
            "а",
            "но",
            "или",
            "что",
            "это",
            "так",
            "же",
            "не",
            "да",
            "произошло",
            "произошел",
            "произошёл",
            "был",
            "была",
            "было",
            "были",
        }
        self.time_pattern = re.compile(r"\b\d{1,2}[:.\-]\d{2}\b")

        self.plan_markers = [
            "планов",
            "график",
            "графиков",
            "выходн",
            "мойка",
            "моек",
            "то",
            "техобслуж",
            "ремонт план",
            "план ремонт",
            "плановая остановка",
            "отсутствие заказ",
            "нет заказ",
        ]
        self.org_markers = [
            "нет персон",
            "нет людей",
            "отсутствие персон",
            "отсутствие людей",
            "нет смены",
            "нет сырья",
            "нет материала",
            "отсутствие сырья",
            "отсутствие материала",
            "снижение скор",
            "уборка",
            "чистка",
            "оператор",
            "ошибк оператор",
            "брак",
            "качество",
            "проблемы с качеств",
            "ожидание персонала",
            "подготовка к запуску",
        ]
        self.tech_markers = [
            "ремонт",
            "сбой",
            "авар",
            "полом",
            "неисправ",
            "настройка",
            "регулиров",
            "замена",
            "ремкомплект",
            "течь",
            "замыкание",
            "ошибка датчик",
            "дефект",
            "подшипник",
            "двигател",
            "конвейер",
            "шнек",
            "насос",
            "залип",
            "застревание",
        ]
        self.peren_markers = [
            "переналадка",
            "перенастро",
            "смена продукта",
            "переформат",
            "смена формата",
            "переход на другой",
            "смена ассорт",
            "смена рецептуры",
        ]

    def _load_json(self, path: str) -> defaultdict[str, str]:
        import json

        try:
            with open(path, "r", encoding="utf-8-sig") as file:
                return defaultdict(
                    str, {key.lower(): value for key, value in json.load(file).items()}
                )
        except Exception:
            return defaultdict(str)

    def preprocess(self, text: Any) -> str:
        if not isinstance(text, str):
            if text is None or (isinstance(text, float) and np.isnan(text)):
                return ""
            text = str(text)

        raw_lower = text.lower()
        normalized = re.sub(self.time_pattern, " ", raw_lower)
        normalized = re.sub(r"\b\d+\b", " ", normalized)

        words = re.findall(r"\b[а-яёa-z-]+\b", normalized)
        processed = []
        for word in words:
            word = self.abbrev_vocab.get(word, word)
            word = self.replacements.get(word, word)
            if word and word not in self.stop_words and len(word) > 1:
                processed.append(word)

        return " ".join(self._add_class_hints(raw_lower, processed))

    def _has_marker(self, text: str, markers: Iterable[str], words: Sequence[str]) -> bool:
        return any(marker in text for marker in markers) or any(
            any(marker in word for marker in markers) for word in words
        )

    def detect_markers(
        self, raw_text: str, tokens: Sequence[str]
    ) -> tuple[bool, bool, bool, bool]:
        has_plan = self._has_marker(raw_text, self.plan_markers, tokens)
        has_org = self._has_marker(raw_text, self.org_markers, tokens)
        has_tech = self._has_marker(raw_text, self.tech_markers, tokens)
        has_peren = self._has_marker(raw_text, self.peren_markers, tokens)
        return has_plan, has_org, has_tech, has_peren

    def _add_class_hints(self, raw_text: str, tokens: list[str]) -> list[str]:
        hints = []
        has_plan, has_org, has_tech, has_peren = self.detect_markers(raw_text, tokens)
        if has_plan:
            hints.extend(["class_plan", "class_plan"])
        if has_org:
            hints.extend(["class_org", "class_org"])
        if has_tech:
            hints.append("class_tech")
        if has_peren:
            hints.append("class_peren")
        return tokens + hints


def _install_pickle_compat_shim() -> None:
    """Allow loading pickles saved with classification_model_train.TextPreprocessor."""

    module = sys.modules.get("classification_model_train")
    if module is None:
        module = types.ModuleType("classification_model_train")
        sys.modules["classification_model_train"] = module
    module.TextPreprocessor = TextPreprocessor


class FastTextEmbedder:
    def __init__(self, fasttext_path: Path, custom_vectors: dict[str, np.ndarray] | None = None):
        self.word_vectors = KeyedVectors.load_word2vec_format(
            str(fasttext_path),
            binary=False,
            encoding="utf-8",
            limit=FASTTEXT_LIMIT,
        )
        self.dim = FASTTEXT_DIM
        self.custom_vectors = custom_vectors or {}

    def get_vector(self, word: str) -> np.ndarray:
        if word in self.word_vectors:
            return self.word_vectors[word]
        if word in self.custom_vectors:
            return self.custom_vectors[word]
        return self._approximate_vector(word)

    def _approximate_vector(self, word: str) -> np.ndarray:
        for index in range(len(word) - 2, 2, -1):
            subword = word[:index]
            if subword in self.word_vectors:
                return self.word_vectors[subword]
        return np.zeros(self.dim)

    def get_text_embedding(self, text: str) -> np.ndarray:
        words = text.split()
        if not words:
            return np.zeros(self.dim)
        return np.mean([self.get_vector(word) for word in words], axis=0)


class LGBMInference:
    """Synchronous LightGBM inference engine from Project_Golos."""

    def __init__(self, model_path: str | Path = MODEL_PATH):
        self.model = None
        self.tfidf = None
        self.label_encoder = None
        self.class_names = None
        self.preprocessor = None
        self.fasttext = None
        self.feature_names = None
        self.model_path = Path(model_path)
        self.time_pattern = re.compile(r"\b(\d{1,2})[:.](\d{2})\b")
        self.noise_tokens = {
            "мусорная",
            "информация",
            "прочее",
            "другое",
            "лишнее",
            "etc",
        }
        self.load(self.model_path)

    def load(self, path: Path) -> None:
        if not path.exists():
            raise FileNotFoundError(f"LightGBM model was not found: {path}")

        _install_pickle_compat_shim()
        with path.open("rb") as file:
            model_data = pickle.load(file)

        self.model = model_data["model"]
        self.tfidf = model_data["tfidf"]
        self.label_encoder = model_data["label_encoder"]
        self.feature_names = model_data.get("feature_names", [])
        self.class_names = model_data.get(
            "class_names", list(self.label_encoder.classes_)
        )
        self.preprocessor = model_data.get("preprocessor") or TextPreprocessor()

        tfidf_features = len(self.tfidf.get_feature_names_out())
        model_features = getattr(self.model, "n_features_in_", tfidf_features)
        needs_fasttext = model_features > tfidf_features
        if USE_FASTTEXT and needs_fasttext:
            self.fasttext = FastTextEmbedder(
                _resolve_fasttext_path(path),
                custom_vectors=model_data.get("fasttext_custom_vectors", {}),
            )

    def predict(self, texts: str | Sequence[str]) -> np.ndarray:
        if isinstance(texts, str):
            texts = [texts]

        processed, raw_lower, _ = self._prepare_inputs(texts)
        proba = self.model.predict_proba(self._get_features(processed))
        proba = self._postprocess_proba(proba, raw_lower, processed)
        y_pred = np.argmax(proba, axis=1)
        return self.label_encoder.inverse_transform(y_pred)

    def predict_proba(self, texts: str | Sequence[str]) -> np.ndarray:
        if isinstance(texts, str):
            texts = [texts]

        processed, raw_lower, _ = self._prepare_inputs(texts)
        proba = self.model.predict_proba(self._get_features(processed))
        return self._postprocess_proba(proba, raw_lower, processed)

    def predict_with_meta(self, texts: str | Sequence[str]) -> list[dict[str, Any]]:
        if isinstance(texts, str):
            texts = [texts]

        processed, raw_lower, times = self._prepare_inputs(texts)
        proba = self.model.predict_proba(self._get_features(processed))
        proba = self._postprocess_proba(proba, raw_lower, processed)
        y_pred = np.argmax(proba, axis=1)
        reasons = self.label_encoder.inverse_transform(y_pred)

        results = []
        for raw, clean, reason, probabilities, extracted_times in zip(
            texts, processed, reasons, proba, times
        ):
            cleaned_no_hints = " ".join(
                token for token in clean.split() if not token.startswith("class_")
            )
            results.append(
                {
                    "original": raw,
                    "time": ", ".join(extracted_times) if extracted_times else "",
                    "cleaned": cleaned_no_hints,
                    "info": self._extract_info(raw),
                    "reason": reason,
                    "confidence": f"{max(probabilities) * 100:.1f}%",
                }
            )
        return results

    def _prepare_inputs(
        self, texts: Sequence[Any]
    ) -> tuple[list[str], list[str], list[list[str]]]:
        processed = []
        raw_lower = []
        times = []
        for item in texts:
            raw = item if isinstance(item, str) else ""
            raw_lower.append(raw.lower())
            times.append(self._extract_times(raw))
            processed.append(self.preprocessor.preprocess(raw))
        return processed, raw_lower, times

    def _extract_times(self, text: str) -> list[str]:
        norm_times = []
        for hour, minute in re.findall(self.time_pattern, text):
            norm_times.append(f"{int(hour) % 24:02d}:{int(minute) % 60:02d}")
        return norm_times

    def _get_features(self, processed_texts: list[str]) -> np.ndarray:
        tfidf_features = self.tfidf.transform(processed_texts).toarray()
        if not self.fasttext:
            return tfidf_features

        fasttext_features = np.array(
            [self.fasttext.get_text_embedding(text) for text in processed_texts]
        )
        return np.hstack([tfidf_features, fasttext_features])

    def _postprocess_proba(
        self,
        proba: np.ndarray,
        raw_lower_texts: list[str],
        processed_texts: list[str],
    ) -> np.ndarray:
        if not self.class_names:
            return proba

        idx = {name: index for index, name in enumerate(self.class_names)}
        tech_idx = idx.get("Технические простои")
        plan_idx = idx.get("Плановые простои")
        org_idx = idx.get("Организационные простои")
        peren_idx = idx.get("Переналадка")

        adjusted = proba.copy()
        margin = 0.20
        boost = 0.18

        for index, (raw_text, tokens) in enumerate(zip(raw_lower_texts, processed_texts)):
            has_plan, has_org, _has_tech, has_peren = self.preprocessor.detect_markers(
                raw_text, tokens.split()
            )
            top = np.argmax(adjusted[index])
            second = np.argsort(adjusted[index])[-2] if adjusted.shape[1] > 1 else top
            gap = adjusted[index, top] - adjusted[index, second]

            if tech_idx is not None and top == tech_idx and gap < margin:
                if has_plan and plan_idx is not None:
                    adjusted[index, plan_idx] += boost
                    adjusted[index, tech_idx] = max(
                        0.0, adjusted[index, tech_idx] - boost * 0.6
                    )
                if has_org and org_idx is not None:
                    adjusted[index, org_idx] += boost
                    adjusted[index, tech_idx] = max(
                        0.0, adjusted[index, tech_idx] - boost * 0.6
                    )
                if has_peren and peren_idx is not None:
                    adjusted[index, peren_idx] += boost
                    adjusted[index, tech_idx] = max(
                        0.0, adjusted[index, tech_idx] - boost * 0.6
                    )

            if has_plan and plan_idx is not None:
                adjusted[index, plan_idx] += boost * 0.4
            if has_org and org_idx is not None:
                adjusted[index, org_idx] += boost * 0.4
            if has_peren and peren_idx is not None:
                adjusted[index, peren_idx] += boost * 0.6

            total = adjusted[index].sum()
            if total > 0:
                adjusted[index] /= total
        return adjusted

    def _extract_info(self, text: Any) -> str:
        raw = text if isinstance(text, str) else ""
        no_time = re.sub(self.time_pattern, " ", raw.lower()).replace("+", " ")
        tokens = re.findall(r"\b[а-яёa-z-]+\b", no_time)
        stop_words = set(getattr(self.preprocessor, "stop_words", set()))
        filtered = [
            token
            for token in tokens
            if token not in self.noise_tokens and token not in (stop_words - {"нет"})
        ]
        return " ".join(filtered)


class ClassificationTester:
    """Async adapter that preserves the API contract used by utils.neiro.main."""

    def __init__(self, model_path: str):
        self.model_path = Path(model_path)
        self.model: LGBMInference | None = None
        self.initialized = False

    async def initialize(self) -> None:
        loop = asyncio.get_running_loop()
        self.model = await loop.run_in_executor(
            None, lambda: LGBMInference(self.model_path)
        )
        self.initialized = True

    async def predict(self, text: str) -> Dict[str, Any]:
        if not self.initialized or self.model is None:
            raise RuntimeError("Classifier is not initialized. Call await initialize().")

        loop = asyncio.get_running_loop()
        meta = await loop.run_in_executor(None, self.model.predict_with_meta, text)
        result = meta[0] if meta else {}
        time_value = result.get("time") or "не обнаружено"
        return {
            "time": time_value,
            "info": result.get("info") or result.get("cleaned") or "",
            "reason": result.get("reason") or "не определена",
            "confidence": result.get("confidence"),
        }
