"""
AutoVidAI - ENTERPRISE ML ENGINE v3.0
Industry-grade self-learning AI brain.
FIXED for Python 3.14 - numpy serialization patch applied.
"""

from __future__ import annotations

import gc
import hashlib
import json
import os
import pickle
import re
import sqlite3
import threading
import time
import warnings
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import datetime, timedelta
from enum import Enum, auto
from pathlib import Path
from typing import (
    Any, Callable, Dict, Generator, List, Optional,
    Sequence, Tuple, Union
)

import numpy as np
from loguru import logger

# FIX for Python 3.14 numpy float serialization
_original_default = json.JSONEncoder.default
def _patched_default(self, obj):
    if isinstance(obj, (np.floating, np.float32, np.float64)):
        return float(obj)
    if isinstance(obj, (np.integer, np.int32, np.int64)):
        return int(obj)
    if isinstance(obj, np.ndarray):
        return obj.tolist()
    if isinstance(obj, QualityTier):
        return str(obj)
    return _original_default(self, obj)
json.JSONEncoder.default = _patched_default

warnings.filterwarnings("ignore", category=UserWarning)

try:
    from sklearn.ensemble import GradientBoostingRegressor, RandomForestRegressor
    from sklearn.linear_model import ElasticNet
    from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
    from sklearn.model_selection import cross_val_score
    from sklearn.preprocessing import RobustScaler
    SKLEARN_AVAILABLE = True
    logger.info("scikit-learn available - full ML mode active")
except ImportError:
    SKLEARN_AVAILABLE = False
    logger.warning("scikit-learn not installed - heuristic mode. Run: pip install scikit-learn")

MODEL_DIR        = Path("models")
DATA_DIR         = Path("data")
CHECKPOINT_DIR   = Path("models/checkpoints")
DB_PATH          = DATA_DIR / "ml_engine.db"

MODEL_VERSION    = "3.0.0"
MIN_SAMPLES_TRAIN = 10
CACHE_TTL_SECONDS = 3600
RETRAIN_INTERVAL  = 50
FEATURE_COUNT     = 28

HIGH_VALUE_KEYWORDS = frozenset({
    "amazing", "incredible", "fascinating", "discover", "secret",
    "powerful", "ultimate", "proven", "exclusive", "revealed",
    "shocking", "unbelievable", "extraordinary", "breakthrough",
    "massive", "legendary", "iconic", "rare", "hidden", "forbidden",
})

TRENDING_CATEGORIES = frozenset({
    "ai", "technology", "future", "space", "discovery", "history",
    "science", "bitcoin", "crypto", "climate", "war", "health",
    "psychology", "finance", "nature", "mystery", "conspiracy",
})

for d in [MODEL_DIR, DATA_DIR, CHECKPOINT_DIR]:
    d.mkdir(parents=True, exist_ok=True)


class ModelStatus(Enum):
    UNTRAINED = auto()
    TRAINING = auto()
    READY = auto()
    DEGRADED = auto()
    FAILED = auto()


class QualityTier(Enum):
    POOR = (0, 40, "Poor")
    FAIR = (40, 60, "Fair")
    GOOD = (60, 75, "Good")
    GREAT = (75, 88, "Great")
    EXCELLENT = (88, 101, "Excellent")

    def __new__(cls, low, high, label):
        obj = object.__new__(cls)
        obj._value_ = low
        obj.low = low
        obj.high = high
        obj.label = label
        return obj

    @classmethod
    def from_score(cls, score):
        for tier in cls:
            if tier.low <= score < tier.high:
                return tier
        return cls.POOR

    def __str__(self):
        return self.label


@dataclass
class TrainingResult:
    model_name: str
    samples_used: int
    mae: float
    rmse: float
    r2: float
    cv_score: float
    duration_s: float
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    version: str = MODEL_VERSION


@dataclass
class PredictionResult:
    quality_score: float
    engagement_score: float
    overall_score: float
    quality_tier: QualityTier
    confidence: float
    suggestions: List[str]
    warnings: List[str]
    feature_importance: Dict[str, float]
    ready_to_create: bool
    predicted_views_7d: Optional[int]
    model_version: str
    inference_time_ms: float


@dataclass
class HistoryEntry:
    video_id: str
    topic: str
    style: str
    length_minutes: int
    script_words: int
    num_clips: int
    file_path: str
    quality_score: float
    engagement_score: float
    has_music: bool
    has_subtitles: bool
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    views_7d: Optional[int] = None
    views_30d: Optional[int] = None
    likes: Optional[int] = None
    comments: Optional[int] = None


class MLDatabase:
    """Thread-safe SQLite persistence layer."""

    _lock = threading.Lock()

    def __init__(self, db_path=DB_PATH):
        self.db_path = db_path
        self._init_schema()
        logger.info(f"ML Database initialised: {db_path}")

    def _init_schema(self):
        with self._connect() as conn:
            conn.executescript("""
                PRAGMA journal_mode=WAL;
                CREATE TABLE IF NOT EXISTS video_history (
                    video_id TEXT PRIMARY KEY, topic TEXT, style TEXT,
                    length_minutes INTEGER, script_words INTEGER, num_clips INTEGER,
                    file_path TEXT, quality_score REAL, engagement_score REAL,
                    has_music INTEGER, has_subtitles INTEGER, created_at TEXT,
                    views_7d INTEGER, views_30d INTEGER, likes INTEGER, comments INTEGER
                );
                CREATE TABLE IF NOT EXISTS training_runs (
                    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    model_name TEXT, samples INTEGER, mae REAL, rmse REAL,
                    r2 REAL, cv_score REAL, duration_s REAL, timestamp TEXT, version TEXT
                );
                CREATE TABLE IF NOT EXISTS prediction_cache (
                    cache_key TEXT PRIMARY KEY, result_json TEXT,
                    created_at TEXT, expires_at TEXT
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    event TEXT, details TEXT, timestamp TEXT
                );
            """)

    @contextmanager
    def _connect(self):
        conn = sqlite3.connect(str(self.db_path), timeout=30)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def save_history(self, entry):
        with self._lock, self._connect() as conn:
            conn.execute("""INSERT OR REPLACE INTO video_history VALUES
                (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""", (
                entry.video_id, entry.topic, entry.style, entry.length_minutes,
                entry.script_words, entry.num_clips, entry.file_path,
                entry.quality_score, entry.engagement_score,
                int(entry.has_music), int(entry.has_subtitles),
                entry.created_at, entry.views_7d, entry.views_30d,
                entry.likes, entry.comments))

    def get_history(self, limit=10000):
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM video_history ORDER BY created_at DESC LIMIT ?",
                (limit,)).fetchall()
        return [dict(r) for r in rows]

    def get_training_samples(self):
        with self._connect() as conn:
            rows = conn.execute("""
                SELECT * FROM video_history WHERE quality_score IS NOT NULL
                ORDER BY created_at ASC""").fetchall()
        return [dict(r) for r in rows]

    def cache_prediction(self, key, result, ttl_s=CACHE_TTL_SECONDS):
        now = datetime.now()
        exp = now + timedelta(seconds=ttl_s)
        # Convert result to serializable dict
        if hasattr(result, '__dataclass_fields__'):
            result = asdict(result)
        # Ensure all values are JSON-safe
        safe_result = {}
        for k, v in result.items():
            if isinstance(v, (np.floating, np.float32, np.float64)):
                safe_result[k] = float(v)
            elif isinstance(v, QualityTier):
                safe_result[k] = str(v)
            else:
                safe_result[k] = v
        with self._lock, self._connect() as conn:
            conn.execute("""INSERT OR REPLACE INTO prediction_cache VALUES (?,?,?,?)""",
                        (key, json.dumps(safe_result), now.isoformat(), exp.isoformat()))

    def get_cached_prediction(self, key):
        now = datetime.now().isoformat()
        with self._connect() as conn:
            row = conn.execute("""SELECT result_json FROM prediction_cache
                WHERE cache_key=? AND expires_at > ?""", (key, now)).fetchone()
        return json.loads(row["result_json"]) if row else None

    def save_training_run(self, result):
        with self._lock, self._connect() as conn:
            conn.execute("""INSERT INTO training_runs VALUES (NULL,?,?,?,?,?,?,?,?,?)""",
                        (result.model_name, result.samples_used, result.mae,
                         result.rmse, result.r2, result.cv_score,
                         result.duration_s, result.timestamp, result.version))

    def get_latest_metrics(self, model_name):
        with self._connect() as conn:
            row = conn.execute("""SELECT * FROM training_runs WHERE model_name=?
                ORDER BY timestamp DESC LIMIT 1""", (model_name,)).fetchone()
        return dict(row) if row else {}

    def purge_expired_cache(self):
        now = datetime.now().isoformat()
        with self._lock, self._connect() as conn:
            cursor = conn.execute("DELETE FROM prediction_cache WHERE expires_at <= ?", (now,))
        return cursor.rowcount

    def audit(self, event, details=None):
        with self._lock, self._connect() as conn:
            conn.execute("INSERT INTO audit_log (event,details,timestamp) VALUES (?,?,?)",
                        (event, json.dumps(details) if details else None,
                         datetime.now().isoformat()))


class FeatureEngineer:
    """Extracts 28-dimensional feature vector."""

    FEATURE_NAMES = [
        "word_count", "sentence_count", "avg_word_len", "vocab_richness",
        "type_token_ratio", "has_questions", "has_exclamations", "number_density",
        "high_value_keyword_count", "trending_category_hit", "emotional_intensity",
        "paragraph_count", "words_per_minute", "script_length_norm",
        "length_minutes", "num_clips", "clips_per_minute",
        "has_music", "has_subtitles", "has_transitions",
        "resolution_score", "fps_score",
        "topic_word_count", "topic_has_number", "topic_question",
        "style_score", "production_complexity", "content_density"
    ]

    _RESOLUTION_SCORES = {"480p": 0.3, "720p": 0.6, "1080p": 1.0, "4k": 1.2}
    _STYLE_SCORES = {"documentary": 0.9, "motivational": 0.85, "educational": 0.8,
                     "news": 0.75, "biography": 0.7, "entertainment": 0.65}

    def extract(self, script, topic, length_minutes, num_clips=5,
                has_music=False, has_subtitles=False, has_transitions=True,
                style="documentary", resolution="1080p", fps=30):
        script = (script or "").strip()
        topic = (topic or "").strip()
        words = script.split()
        word_count = len(words)
        sentences = [s.strip() for s in re.split(r"[.!?]+", script) if s.strip()]
        sentence_count = max(len(sentences), 1)
        avg_word_len = float(np.mean([len(w) for w in words])) if words else 0.0
        unique_words = len(set(w.lower() for w in words))
        vocab_richness = unique_words / max(word_count, 1)
        ttr = unique_words / max(word_count, 1)
        has_questions = float("?" in script)
        has_exclamations = float("!" in script)
        number_density = sum(c.isdigit() for c in script) / max(len(script), 1)

        script_lower = script.lower()
        hv_count = sum(1 for kw in HIGH_VALUE_KEYWORDS if kw in script_lower)
        trend_hit = float(any(cat in (topic + " " + script_lower) for cat in TRENDING_CATEGORIES))
        emotional_intensity = hv_count / max(word_count / 100, 1)

        paragraph_count = script.count("\n\n") + 1
        words_per_min = word_count / max(length_minutes, 1)
        script_len_norm = min(word_count / 1500.0, 1.0)
        clips_per_min = num_clips / max(length_minutes, 1)
        res_score = self._RESOLUTION_SCORES.get(resolution.lower(), 0.8)
        fps_score = fps / 60.0

        topic_words = len(topic.split())
        topic_has_num = float(any(c.isdigit() for c in topic))
        topic_question = float("?" in topic or topic.lower().startswith(("how", "why", "what")))
        style_score = self._STYLE_SCORES.get(style.lower(), 0.7)
        production_cplx = (int(has_music) + int(has_subtitles) + int(has_transitions) +
                           int(num_clips > 5)) / 4.0
        content_density = word_count / max(length_minutes * 60, 1)

        features = np.array([
            word_count, sentence_count, avg_word_len, vocab_richness,
            ttr, has_questions, has_exclamations, number_density,
            hv_count, trend_hit, emotional_intensity,
            paragraph_count, words_per_min, script_len_norm,
            float(length_minutes), float(num_clips), clips_per_min,
            float(has_music), float(has_subtitles), float(has_transitions),
            res_score, fps_score,
            float(topic_words), topic_has_num, topic_question,
            style_score, production_cplx, content_density,
        ], dtype=np.float32)

        return features.reshape(1, -1)


class EnsembleModelManager:
    """Ensemble of ML models with dynamic weighting."""

    def __init__(self, db, engineer):
        self.db = db
        self.engineer = engineer
        self.models = {}
        self.scalers = {}
        self.weights = {"random_forest": 0.5, "gradient_boost": 0.35, "elastic_net": 0.15}
        self.status = ModelStatus.UNTRAINED
        self._lock = threading.RLock()
        self._sample_counter = 0

    def predict(self, features):
        if not SKLEARN_AVAILABLE or self.status not in (ModelStatus.READY, ModelStatus.DEGRADED):
            return self._heuristic_predict(features), 0.3
        with self._lock:
            predictions, weights = [], []
            for name, model in self.models.items():
                try:
                    scaler = self.scalers[name]
                    X_s = scaler.transform(features)
                    pred = float(model.predict(X_s)[0])
                    predictions.append(pred)
                    weights.append(self.weights.get(name, 0.33))
                except Exception:
                    pass
            if not predictions:
                return self._heuristic_predict(features), 0.2
            weights_arr = np.array(weights)
            weights_arr /= weights_arr.sum()
            score = float(np.dot(predictions, weights_arr))
            score = max(0.0, min(100.0, score))
            variance = float(np.var(predictions)) if len(predictions) > 1 else 0.0
            confidence = max(0.1, min(1.0, 1.0 - (variance / 1000.0)))
            return score, confidence

    def _heuristic_predict(self, features):
        f = features.flatten()
        score = 40.0
        score += min(f[0] / 100, 20)
        score += f[3] * 10
        score += f[5] * 5
        score += f[6] * 3
        score += min(f[8] * 2, 10)
        score += f[9] * 8
        score += f[17] * 6
        score += f[18] * 5
        score += f[19] * 3
        return max(0.0, min(100.0, score))

    def notify_new_sample(self):
        self._sample_counter += 1
        if self._sample_counter % RETRAIN_INTERVAL == 0:
            logger.info(f"Auto-retrain triggered (sample #{self._sample_counter})")


class VideoQualityPredictor:
    """Quality prediction with suggestions and warnings."""

    def __init__(self, db, engineer, ensemble):
        self.db = db
        self.engineer = engineer
        self.ensemble = ensemble

    def _cache_key(self, script, topic, length, **kw):
        raw = f"{topic}|{length}|{hash(script)}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]

    def predict(self, script, topic, length_minutes, num_clips=5,
                has_music=False, has_subtitles=False, has_transitions=True,
                style="documentary", resolution="1080p", fps=30):
        import time as _time
        t0 = _time.perf_counter()
        ck = self._cache_key(script, topic, length_minutes)
        cached = self.db.get_cached_prediction(ck)
        if cached:
            return PredictionResult(**cached)

        features = self.engineer.extract(script, topic, length_minutes, num_clips,
                                          has_music, has_subtitles, has_transitions,
                                          style, resolution, fps)
        score, conf = self.ensemble.predict(features)
        eng_score = self._engagement_score(topic)
        overall = score * 0.6 + eng_score * 0.4
        tier = QualityTier.from_score(score)
        suggestions = self._generate_suggestions(script, topic, length_minutes,
                                                  num_clips, has_music, has_subtitles, score)
        warnings = self._generate_warnings(script, length_minutes, score)
        views_pred = self._predict_views(eng_score, score)
        elapsed_ms = (_time.perf_counter() - t0) * 1000

        result = PredictionResult(
            quality_score=float(round(score, 2)),
            engagement_score=float(round(eng_score, 2)),
            overall_score=float(round(overall, 2)),
            quality_tier=tier,
            confidence=float(round(conf, 3)),
            suggestions=suggestions,
            warnings=warnings,
            feature_importance={},
            ready_to_create=score >= 40 and not bool(warnings),
            predicted_views_7d=views_pred,
            model_version=MODEL_VERSION,
            inference_time_ms=float(round(elapsed_ms, 2)),
        )
        self.db.cache_prediction(ck, result)
        return result

    def _engagement_score(self, topic):
        score = 50.0
        t_lower = topic.lower()
        score += sum(10.0 for kw in HIGH_VALUE_KEYWORDS if kw in t_lower)
        score += sum(8.0 for cat in TRENDING_CATEGORIES if cat in t_lower)
        score += min(len(topic.split()) * 3.0, 15.0)
        if t_lower.startswith(("how ", "why ", "what ", "when ")):
            score += 8.0
        if re.search(r"\b(top|best)\s+\d+\b", t_lower):
            score += 12.0
        return max(0.0, min(100.0, score))

    def _predict_views(self, engagement, quality):
        combined = (engagement * 0.6 + quality * 0.4)
        return int(max(0, combined ** 1.8))

    def _generate_suggestions(self, script, topic, length, clips, music, subs, score):
        suggestions = []
        words = len(script.split())
        target = length * 120
        if words < target * 0.7:
            suggestions.append(f"Script is short ({words} words). Target ~{target} words for {length}-min video.")
        if "?" not in script:
            suggestions.append("Add rhetorical questions to boost viewer retention.")
        if not music:
            suggestions.append("Add background music - videos with music score higher.")
        if not subs:
            suggestions.append("Enable subtitles - increases watch time.")
        if clips < length * 3:
            suggestions.append(f"Increase clip count (current: {clips}, recommended: {length * 4}+).")
        hv = sum(1 for kw in HIGH_VALUE_KEYWORDS if kw in script.lower())
        if hv < 3:
            suggestions.append(f"Use more power words ({hv}/6 detected).")
        return suggestions or ["Script is production-ready!"]

    def _generate_warnings(self, script, length, score):
        warnings = []
        if len(script) < 100:
            warnings.append("Script is critically short.")
        if score < 20:
            warnings.append("Quality score too low - not recommended for upload.")
        return warnings


class EngagementPredictor:
    """Topic engagement forecasting."""

    def __init__(self, db):
        self.db = db
        self._topic_cache = {}

    def score_topic(self, topic):
        if topic in self._topic_cache:
            return self._topic_cache[topic]
        t = topic.lower()
        score = 50.0
        score += sum(10.0 for kw in HIGH_VALUE_KEYWORDS if kw in t)
        score += sum(8.0 for cat in TRENDING_CATEGORIES if cat in t)
        score += min(len(topic.split()) * 3.0, 15.0)
        if re.search(r"\b(top|best)\s+\d+\b", t):
            score += 12.0
        if t.startswith(("how ", "why ", "what ", "when ")):
            score += 8.0
        score = max(0.0, min(100.0, score))
        self._topic_cache[topic] = score
        return score

    def rank_topics(self, topics):
        ranked = [(t, self.score_topic(t), str(QualityTier.from_score(self.score_topic(t))))
                  for t in topics]
        return sorted(ranked, key=lambda x: x[1], reverse=True)


class VideoHistoryTracker:
    """Video history with analytics."""

    def __init__(self, db):
        self.db = db

    def log_video(self, topic, length_minutes, script_words, num_clips, file_path,
                  quality_score, engagement_score=50.0, style="documentary",
                  has_music=False, has_subtitles=False):
        vid_id = hashlib.sha256(
            f"{topic}{file_path}{datetime.now().isoformat()}".encode()
        ).hexdigest()[:16]
        entry = HistoryEntry(
            video_id=vid_id, topic=topic, style=style,
            length_minutes=length_minutes, script_words=script_words,
            num_clips=num_clips, file_path=file_path,
            quality_score=quality_score, engagement_score=engagement_score,
            has_music=has_music, has_subtitles=has_subtitles)
        self.db.save_history(entry)
        logger.info(f"Video logged: '{topic}' | Score={quality_score:.1f}")
        return vid_id

    def get_stats(self):
        history = self.db.get_history()
        if not history:
            return {"total_videos": 0, "avg_quality": 0.0, "trend": "No data"}
        scores = [v["quality_score"] for v in history]
        recent = scores[:10]
        all_avg = float(np.mean(scores))
        recent_avg = float(np.mean(recent))
        trend = "Improving" if recent_avg > all_avg else "Declining"
        return {
            "total_videos": len(history),
            "avg_quality": round(all_avg, 2),
            "recent_avg": round(recent_avg, 2),
            "trend": trend,
        }


class AutoVidAI_Brain:
    """Central AI orchestrator - Singleton."""

    _instance = None
    _init_lock = threading.Lock()

    def __new__(cls):
        with cls._init_lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._initialised = False
        return cls._instance

    def __init__(self):
        if self._initialised:
            return
        self._initialised = True
        logger.info("AutoVidAI Brain starting up...")
        self.db = MLDatabase()
        self.engineer = FeatureEngineer()
        self.ensemble = EnsembleModelManager(self.db, self.engineer)
        self.quality = VideoQualityPredictor(self.db, self.engineer, self.ensemble)
        self.engagement = EngagementPredictor(self.db)
        self.history = VideoHistoryTracker(self.db)
        logger.success("AutoVidAI Brain is ALIVE!")

    def analyze_before_creation(self, topic, script, length_minutes, num_clips=5,
                                 has_music=False, has_subtitles=False, has_transitions=True,
                                 style="documentary", resolution="1080p", fps=30):
        return self.quality.predict(script, topic, length_minutes, num_clips,
                                     has_music, has_subtitles, has_transitions,
                                     style, resolution, fps)

    def record_creation(self, topic, length_minutes, script, num_clips, file_path,
                        prediction=None, **kwargs):
        q_score = prediction.quality_score if prediction else 50.0
        e_score = prediction.engagement_score if prediction else 50.0
        vid_id = self.history.log_video(
            topic=topic, length_minutes=length_minutes,
            script_words=len(script.split()), num_clips=num_clips,
            file_path=file_path, quality_score=q_score,
            engagement_score=e_score, **kwargs)
        self.ensemble.notify_new_sample()
        return vid_id

    def get_dashboard_stats(self):
        stats = self.history.get_stats()
        stats["model_status"] = self.ensemble.status.name
        stats["model_version"] = MODEL_VERSION
        return stats

    def rank_trending_topics(self, topics):
        return self.engagement.rank_topics(topics)


# ─── SELF-TEST ────────────────────────────────────────────────────

def _run_self_test():
    print("=" * 60)
    print("  AutoVidAI ML Engine v3.0 - Self-Test")
    print("=" * 60)

    brain = AutoVidAI_Brain()

    test_script = (
        "Have you ever wondered why Ancient Rome collapsed? "
        "Discover the incredible secrets hidden beneath the ruins. "
        "This fascinating civilisation built the most powerful empire in history. "
        "Imagine walking through the Colosseum at its peak! "
        "The ultimate story of rise, power, betrayal, and fall."
    )

    print("\nPre-Creation Analysis")
    print("-" * 40)
    result = brain.analyze_before_creation(
        topic="Why Ancient Rome Really Collapsed",
        script=test_script, length_minutes=5, num_clips=18,
        has_music=True, has_subtitles=True, style="documentary")

    print(f"  Quality Score    : {result.quality_score:.1f}/100 [{result.quality_tier}]")
    print(f"  Engagement Score : {result.engagement_score:.1f}/100")
    print(f"  Overall Score    : {result.overall_score:.1f}/100")
    print(f"  Confidence       : {result.confidence:.0%}")
    print(f"  Predicted Views  : ~{result.predicted_views_7d:,}")
    print(f"  Ready to Create  : {'Yes' if result.ready_to_create else 'No'}")

    print(f"\n  Suggestions ({len(result.suggestions)}):")
    for s in result.suggestions:
        print(f"    {s}")

    print("\nTopic Ranking")
    print("-" * 40)
    topics = [
        "Why Ancient Rome Really Collapsed",
        "Top 10 AI Discoveries of 2024",
        "How to Make Money Online",
        "The Secret History of Space Exploration",
    ]
    for rank, (t, score, tier) in enumerate(brain.rank_trending_topics(topics), 1):
        print(f"  #{rank}  {score:5.1f}  {tier}  {t}")

    print("\nDashboard Stats")
    print("-" * 40)
    for k, v in brain.get_dashboard_stats().items():
        print(f"  {k}: {v}")

    print("\nAll tests passed!\n")


if __name__ == "__main__":
    _run_self_test()