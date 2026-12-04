"""OCR helpers for reading text (and winrates specifically) from screenshots.

Strategy
--------
Tesseract is sensitive to text size, contrast, and noise. Wild Rift's
leaderboard text is small and rendered over textured/blurred backgrounds, so
we preprocess each crop before handing it to Tesseract:

    1. convert to grayscale
    2. upscale (Tesseract prefers x-heights >= 20 px)
    3. binarize via Otsu — try both polarities and keep the one that produces
       more confident output
    4. run Tesseract with a single-line PSM and a tight character whitelist

`read_winrate()` is the convenience wrapper used by the scraper: it returns a
float in [0, 100] or None if nothing parseable was found.

Run as a CLI to tune against a saved screenshot:

    python -m src.ocr data/leaderboard_ahri.png --crop 980,310,140,40
    python -m src.ocr data/leaderboard_ahri.png --crop 980,310,140,40 --debug
"""
from __future__ import annotations

import argparse
import functools
import json
import os
import re
import shlex
import shutil
import socket
import struct
import sys
import threading
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
import pytesseract

from . import rank_digits


# Tesseract binary discovery on Windows: pytesseract defaults to PATH, but the
# winget install lands at "C:\Program Files\Tesseract-OCR\tesseract.exe" and
# is not always added to PATH. We probe a few common locations.
def _configure_tesseract() -> None:
    env_path = os.environ.get("TESSERACT_CMD")
    if env_path and Path(env_path).exists():
        pytesseract.pytesseract.tesseract_cmd = env_path
        return
    if shutil.which("tesseract"):
        return  # already on PATH
    for candidate in (
        r"C:\Program Files\Tesseract-OCR\tesseract.exe",
        r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
    ):
        if Path(candidate).exists():
            pytesseract.pytesseract.tesseract_cmd = candidate
            return
    # Leave default; pytesseract will raise a clear error on first call.


_configure_tesseract()

# PaddleOCR is optional at import time: the scraper still needs to run on
# machines that have only the lightweight Tesseract requirements installed.
# Set OCR_ENGINE=paddle (or pass --engine paddle to extract_frames) to use it.
# ``auto`` is the collection-friendly hybrid: Tesseract handles the fast path
# and PaddleOCR is only tried when the result is empty or low confidence. The
# default remains tesseract so existing one-off extraction commands stay fast.
OCR_ENGINE = os.environ.get("OCR_ENGINE", "tesseract").strip().lower()
#: One built engine per language. PaddleOCR loads a recognition model per
#: SCRIPT FAMILY, so these cannot be collapsed into one.
_PADDLE_ENGINES: dict[str, object] = {}
_PADDLE_LOCK = threading.Lock()
#: Set once the optional backend is known to be absent. A missing package does
#: not appear mid-process, so re-importing it per OCR call only costs time and
#: reprints the same line: one extraction run emitted the identical "PaddleOCR
#: unavailable" warning 50+ times, burying the output that mattered.
_PADDLE_MISSING: str | None = None
#: Warnings already printed, so an optional backend reports each distinct
#: problem once rather than once per crop.
_PADDLE_WARNED: set[str] = set()


def _warn_once(message: str) -> None:
    if message in _PADDLE_WARNED:
        return
    _PADDLE_WARNED.add(message)
    print(message, file=sys.stderr)

# Which scripts the optional backend can read, in the order they are tried.
#
# PaddleOCR chooses a recognition model per SCRIPT FAMILY, not per language,
# and a leaderboard does not hold one script: the NA board carries Korean
# ("내가 더 잘해"), Chinese ("优雅永不过时") and accented Latin ("Därtâñän")
# alongside the ASCII majority. Pinning one model, which this used to do with
# en_PP-OCRv5_mobile_rec, makes the backend useless for everything else.
#
# Measured on those exact captures:
#
#   "en"      ASCII 1.000, Chinese 1.000, "Därtâñän" 0.978; Korean EMPTY.
#             ("ch" resolves to the same PP-OCRv6 pair and scored identically
#             on every case, so it earns nothing as a third entry.)
#   "korean"  both Korean names 0.99/0.93, ASCII still 0.997; Chinese EMPTY.
#
# Two engines therefore cover the whole board, and the failures are clean
# (empty, not confidently wrong), which is what makes picking by score safe.
# "latin" is NOT a valid value: it is a family PaddleOCR derives from a real
# language code, and passing it raises "No models are available".
PADDLE_LANGS: tuple[str, ...] = tuple(
    part.strip() for part in
    os.environ.get("PADDLE_LANGS", "en,korean").split(",") if part.strip()
) or ("en",)
#: Stop at the first language scoring this well rather than running the rest.
#: The common case is an ASCII name, which the first engine answers at ~1.0,
#: so the extra languages cost nothing until something actually needs them.
PADDLE_GOOD_SCORE = 0.90
AUTO_PADDLE_CONFIDENCE_THRESHOLD = 55.0


def ocr_engine() -> str:
    """Return the selected backend, normalised to ``tesseract``/``paddle``/``auto``."""
    value = os.environ.get("OCR_ENGINE", OCR_ENGINE).strip().lower()
    return value if value in {"tesseract", "paddle", "auto"} else "tesseract"


#: Pin the LIGHT model pair for the Latin/Chinese script.
#:
#: Letting PaddleOCR choose by language lands "en" on the PP-OCRv6 medium
#: pair. Measured back to back in one process, against the mobile v5 pair, on
#: CN leaderboard names and loadout percentages:
#:
#:     PP-OCRv6_medium   43.5s to load   4728 ms/crop   chinese 3/3  numbers 11/11
#:     PP-OCRv5_mobile   10.8s to load    604 ms/crop   chinese 3/3  numbers 11/11
#:
#: Same answers, 7.8x the speed. (The absolute figures ran high under disk
#: pressure; the ratio is the trustworthy part.)
#:
#: ONLY for the Latin/Chinese script. PP-OCRv5_mobile_rec does not cover
#: Korean, and the NA board carries Korean player names, so "korean" must
#: still resolve to its own recogniser -- which is the reason this file
#: selects by language rather than pinning in the first place. Detection is
#: script-independent, but it is pinned alongside so the pair stays matched.
PADDLE_MOBILE = os.environ.get("PADDLE_MOBILE", "1").strip().lower() not in {
    "0", "false", "no", "off"}
_MOBILE_SCRIPTS = {"en", "ch", "chinese_cht", ""}
_MOBILE_MODELS = {
    "text_detection_model_name": "PP-OCRv5_mobile_det",
    "text_recognition_model_name": "PP-OCRv5_mobile_rec",
}


def _mobile_models(lang: str) -> dict:
    if PADDLE_MOBILE and lang.strip().lower() in _MOBILE_SCRIPTS:
        return dict(_MOBILE_MODELS)
    return {}


#: Run the PP-OCRv4 models under onnxruntime (via RapidOCR) instead of
#: PaddlePaddle. SAME MODELS -- rapidocr bundles ch_PP-OCRv4_det_infer.onnx
#: and ch_PP-OCRv4_rec_infer.onnx -- just a different runtime.
#:
#: Benchmarked on 36 CN leaderboard strips across 6 champions, scored as an
#: exact match on (win rate, score, games) for the target champion:
#:
#:     PP-OCRv5_mobile   PaddlePaddle   12.50 s/strip   100%
#:     PP-OCRv4_mobile   PaddlePaddle   12.29 s/strip   100%
#:     PP-OCRv4          onnxruntime     4.51 s/strip   100%
#:     PP-OCRv4 side=384 onnxruntime     2.42 s/strip   100%
#:
#: The model version is irrelevant (v4 and v5 are within 2% under Paddle);
#: the runtime is everything. 384 rather than the 192 where accuracy still
#: held, to keep margin on frames harder than the 36 measured.
#:
#: CHINESE AND LATIN ONLY. These models do not cover Korean, and the NA board
#: carries Korean player names, so "korean" still goes to PaddleOCR -- which
#: is why this replaces one entry in the language chain rather than the chain.
RAPIDOCR_ENABLED = os.environ.get("WRTM_RAPIDOCR", "1").strip().lower() not in {
    "0", "false", "no", "off"}
RAPIDOCR_DET_SIDE = int(os.environ.get("WRTM_RAPIDOCR_SIDE", "384"))
_RAPIDOCR = None
_RAPIDOCR_MISSING: str | None = None


def _get_rapidocr():
    """One process-wide RapidOCR, or None when it is not installed."""
    global _RAPIDOCR, _RAPIDOCR_MISSING
    if not RAPIDOCR_ENABLED or _RAPIDOCR_MISSING is not None:
        return None
    if _RAPIDOCR is not None:
        return _RAPIDOCR
    with _PADDLE_LOCK:
        if _RAPIDOCR is not None:
            return _RAPIDOCR
        try:
            from rapidocr_onnxruntime import RapidOCR
        except Exception as exc:  # noqa: BLE001 -- optional dependency
            _RAPIDOCR_MISSING = str(exc)
            _warn_once("[ocr] rapidocr-onnxruntime not installed; using "
                       "PaddleOCR (about 5x slower on these crops)")
            return None
        _RAPIDOCR = RapidOCR(det_limit_side_len=RAPIDOCR_DET_SIDE)
        return _RAPIDOCR


def _run_rapidocr(img: np.ndarray) -> tuple[str, float, list[OCRWord]]:
    engine = _get_rapidocr()
    if engine is None:
        return ("", -1.0, [])
    result, _elapsed = engine(img)
    words: list[OCRWord] = []
    for box, text, score in (result or []):
        xs = [pt[0] for pt in box]
        ys = [pt[1] for pt in box]
        words.append(OCRWord(
            text=text or "",
            x=int(sum(xs) / len(xs)), y=int(sum(ys) / len(ys)),
            w=int(max(xs) - min(xs)), h=int(max(ys) - min(ys)),
            confidence=float(score),
        ))
    confs = [w.confidence for w in words if w.confidence >= 0]
    text = " ".join(w.text for w in words if w.text)
    return text, (sum(confs) / len(confs) if confs else -1.0), words


def _rapidocr_line(img: np.ndarray) -> tuple[str, float]:
    """Recognise a crop that is ALREADY one line of text. ("", -1) on failure.

    Detection is skipped because there is nothing to find: the caller cut
    this crop out itself. That is not just a saving, it is the only thing
    that works on a one-glyph name -- the DB detector returns no box at all
    for a lone 烬 (Jhin), at 1x, 2x, 3x, 5x, 8x or padded, while the
    recognizer handed the same crop reads it immediately.
    """
    engine = _get_rapidocr()
    if engine is None:
        return ("", -1.0)
    try:
        result, _elapsed = engine(img, use_det=False, use_cls=False, use_rec=True)
    except Exception:  # noqa: BLE001 -- an older rapidocr without the flags
        return ("", -1.0)
    best_text, best_score = "", -1.0
    for row in (result or []):
        # (text, score) with detection off; (box, text, score) with it on.
        text, score = (row[0], row[1]) if len(row) == 2 else (row[1], row[2])
        if float(score) > best_score:
            best_text, best_score = (text or "").strip(), float(score)
    return best_text, best_score


def _get_paddle_engine(lang: str = ""):
    """One process-wide PaddleOCR instance PER LANGUAGE, across all threads."""
    global _PADDLE_MISSING
    lang = lang or PADDLE_LANGS[0]
    engine = _PADDLE_ENGINES.get(lang)
    if engine is not None:
        return engine
    # Already established that the package is not here. Re-importing it per
    # crop cannot change that, so fail straight away.
    if _PADDLE_MISSING is not None:
        raise RuntimeError(_PADDLE_MISSING)
    with _PADDLE_LOCK:
        engine = _PADDLE_ENGINES.get(lang)
        if engine is not None:
            return engine
        try:
            from paddleocr import PaddleOCR  # type: ignore
        except Exception as exc:  # noqa: BLE001 -- optional dependency
            _PADDLE_MISSING = (
                "PaddleOCR is not installed; install requirements-scrape.txt "
                "or use OCR_ENGINE=tesseract"
            )
            raise RuntimeError(_PADDLE_MISSING) from exc
        attempts = (
            # PaddleOCR 3.x: disable document tasks; leaderboard crops are
            # already rectified and only need text-line recognition.
            #
            # The models are selected by LANGUAGE rather than pinned by name.
            # Pinning was the old behaviour and it is what limited the backend
            # to English; it also cannot survive here, because the right model
            # differs per language AND per OCR version (en resolves to the
            # PP-OCRv6 pair, korean to PP-OCRv5). The cost of delegating is
            # that a PaddleOCR upgrade may move a language onto a new model.
            {**({} if _mobile_models(lang) else {"lang": lang}),
             "use_doc_orientation_classify": False,
             "use_doc_unwarping": False, "use_textline_orientation": False,
             # PaddlePaddle 3.3's Windows oneDNN path cannot execute these
             # OCR graphs. Plain CPU inference is stable and is what the
             # benchmark used.
             "device": "cpu", "enable_mkldnn": False,
             # Pinned models make `lang` meaningless -- PaddleOCR warns that
             # it is ignored -- so drop it rather than pass a value that does
             # nothing. `lang` still keys the engine cache either way.
             **({k: v for k, v in _mobile_models(lang).items()}
                if _mobile_models(lang) else {})},
            # PaddleOCR 2.x compatibility.
            {"lang": lang, "use_angle_cls": False, "show_log": False},
            {"lang": lang},
        )
        last = None
        for kwargs in attempts:
            try:
                engine = PaddleOCR(**kwargs)
                _PADDLE_ENGINES[lang] = engine
                return engine
            except Exception as exc:  # noqa: BLE001 -- try the next API
                last = exc
        raise RuntimeError(f"Could not initialise PaddleOCR for {lang!r}: {last}")


def _numeric(value) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _sequence(value):
    """Turn Paddle's numpy/list arrays into a small Python sequence."""
    if hasattr(value, "tolist"):
        try:
            value = value.tolist()
        except Exception:  # noqa: BLE001 -- leave unusual result objects alone
            pass
    return value


def _first_value(mapping: dict, *keys):
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def _paddle_words(result) -> list[OCRWord]:
    """Normalise PaddleOCR 2.x and 3.x result shapes to our OCRWord contract."""
    found: list[OCRWord] = []

    def add(text, score, box=None) -> None:
        text = str(text or "").strip()
        conf = _numeric(score)
        if not text:
            return
        points = []
        box = _sequence(box)
        if isinstance(box, (list, tuple)):
            for point in box:
                if isinstance(point, (list, tuple)) and len(point) >= 2:
                    x, y = _numeric(point[0]), _numeric(point[1])
                    if x is not None and y is not None:
                        points.append((x, y))
        if points:
            xs = [p[0] for p in points]
            ys = [p[1] for p in points]
            left, top, right, bottom = min(xs), min(ys), max(xs), max(ys)
            found.append(OCRWord(text, round((left + right) / 2),
                                 round((top + bottom) / 2),
                                 max(1, round(right - left)),
                                 max(1, round(bottom - top)),
                                 conf if conf is not None else -1.0))
        else:
            found.append(OCRWord(text, 0, 0, 0, 0,
                                 conf if conf is not None else -1.0))

    def walk(value) -> None:
        # PaddleOCR 3.x exposes a Result object with a JSON serialisation.
        if hasattr(value, "json"):
            try:
                payload = value.json
                payload = payload() if callable(payload) else payload
                if isinstance(payload, str):
                    payload = json.loads(payload)
                walk(payload)
                return
            except Exception:  # noqa: BLE001 -- inspect other representations
                pass
        if isinstance(value, dict):
            # New API: one dict carries parallel recognition arrays.
            texts = _sequence(_first_value(value, "rec_texts", "texts"))
            scores = _sequence(_first_value(value, "rec_scores", "scores"))
            boxes = _sequence(_first_value(
                value, "rec_polys", "dt_polys", "boxes", "rec_boxes"))
            boxes = _sequence(boxes)
            if isinstance(texts, (list, tuple)):
                for i, text in enumerate(texts):
                    score = scores[i] if isinstance(scores, (list, tuple)) and i < len(scores) else -1
                    box = boxes[i] if isinstance(boxes, (list, tuple)) and i < len(boxes) else None
                    add(text, score, box)
                return
            for item in value.values():
                walk(item)
            return
        if isinstance(value, (list, tuple)):
            # Old API: [box, (text, score)]
            if len(value) == 2 and isinstance(value[0], (list, tuple)) \
                    and isinstance(value[1], (list, tuple)) and len(value[1]) >= 2 \
                    and isinstance(value[1][0], str):
                add(value[1][0], value[1][1], value[0])
                return
            for item in value:
                walk(item)

    walk(result)
    return found


def _run_one_paddle(engine, source: np.ndarray) -> tuple[str, float, list[OCRWord]]:
    with _PADDLE_LOCK:
        if hasattr(engine, "predict"):
            result = engine.predict(source)
        else:
            result = engine.ocr(source, cls=False)
    words = _paddle_words(result)
    # A malformed/new-API result can carry no coordinates but still expose
    # text. It remains useful for read_text, while coordinate consumers fall
    # back to Tesseract rather than guessing positions.
    text = " ".join(word.text for word in words if word.text)
    confs = [word.confidence for word in words if word.confidence >= 0]
    return text, (sum(confs) / len(confs) if confs else -1.0), words


#: "host:port" of a scripts/ocr_server.py holding the models in memory.
#:
#: Loading PaddleOCR costs ~45-75s: ~30s of imports (paddlex drags in
#: modelscope, which imports torch) plus model construction and a graph
#: warm-up. That is paid per PROCESS, so a one-champion extraction spends
#: longer starting up than reading. Pointing this at a resident server moves
#: the whole cost to the server's startup, once.
#:
#: Unset, or unreachable, and everything behaves exactly as before: the
#: models load in-process. A dead server degrades to local rather than
#: failing the run.
OCR_SERVER = os.environ.get("WRTM_OCR_SERVER", "").strip()
_SERVER_GIVEN_UP = False


def _recv_exactly(sock: socket.socket, n: int) -> bytes:
    chunks = []
    while n > 0:
        part = sock.recv(min(n, 1 << 20))
        if not part:
            raise ConnectionError("OCR server closed the connection")
        chunks.append(part)
        n -= len(part)
    return b"".join(chunks)


def _ask_ocr_server(img: np.ndarray):
    """Hand one crop to the resident server. None means 'do it locally'."""
    global _SERVER_GIVEN_UP
    if not OCR_SERVER or _SERVER_GIVEN_UP:
        return None
    try:
        host, _, port = OCR_SERVER.partition(":")
        source = img if img.ndim == 3 else cv2.cvtColor(img, cv2.COLOR_GRAY2BGR)
        ok, buf = cv2.imencode(".png", source)
        if not ok:
            return None
        payload = buf.tobytes()
        with socket.create_connection((host or "127.0.0.1", int(port or 8765)),
                                      timeout=180) as sock:
            sock.sendall(struct.pack("!Q", len(payload)) + payload)
            size = struct.unpack("!Q", _recv_exactly(sock, 8))[0]
            data = json.loads(_recv_exactly(sock, size).decode("utf-8"))
        if data.get("error"):
            raise RuntimeError(data["error"])
        words = [OCRWord(**w) for w in data.get("words", [])]
        return data.get("text", ""), float(data.get("score", -1.0)), words
    except Exception as exc:  # noqa: BLE001 -- any failure falls back to local
        _SERVER_GIVEN_UP = True
        _warn_once(f"[ocr] OCR server {OCR_SERVER} unusable ({exc}); "
                   "loading models in-process for the rest of this run")
        return None


def _run_paddle(img: np.ndarray) -> tuple[str, float, list[OCRWord]]:
    """Read one crop, via the resident server when one is configured."""
    served = _ask_ocr_server(img)
    if served is not None:
        return served
    return _run_paddle_local(img)


def _run_paddle_local(img: np.ndarray) -> tuple[str, float, list[OCRWord]]:
    """Read one crop, trying each configured script until one is confident.

    Picking the best SCORE across languages is only safe because the wrong
    model fails cleanly here: on the captured names the English model returns
    an empty string for Korean and the Korean model returns an empty string
    for Chinese, rather than a confident transliteration. A model that
    guessed loudly in the wrong script would need a different arbitration.
    """
    source = img
    if source.ndim == 2:
        source = cv2.cvtColor(source, cv2.COLOR_GRAY2BGR)
    best: tuple[str, float, list[OCRWord]] = ("", -1.0, [])

    # onnxruntime first for the Latin/Chinese script. When it answers
    # confidently the Paddle engines are never built, which is where the 5x
    # comes from; a low score still falls through to them, and to Korean.
    langs = list(PADDLE_LANGS)
    if _get_rapidocr() is not None:
        try:
            text, score, words = _run_rapidocr(source)
            if score > best[1]:
                best = (text, score, words)
            if text and score >= PADDLE_GOOD_SCORE:
                return best
        except Exception as exc:  # noqa: BLE001 -- fall back to Paddle
            _warn_once(f"[ocr] rapidocr failed ({exc}); using PaddleOCR")
        else:
            langs = [l for l in langs if l.strip().lower() not in _MOBILE_SCRIPTS]

    for index, lang in enumerate(langs):
        try:
            engine = _get_paddle_engine(lang)
        except Exception:
            # The FIRST language failing means the backend itself is missing
            # or broken, which the caller handles. A later one failing is just
            # that script being unavailable (an un-downloadable model, say),
            # so carry on with whatever the others can read.
            if index == 0:
                raise
            _warn_once(f"[ocr] PaddleOCR has no usable model for {lang!r}; "
                       "continuing without that script")
            continue
        text, score, words = _run_one_paddle(engine, source)
        if score > best[1]:
            best = (text, score, words)
        if text and score >= PADDLE_GOOD_SCORE:
            break
    return best


# A whitelist scoped to numbers + dot + percent gives Tesseract a strong prior
# for winrate-style text like "53.7%" or "100%".
WINRATE_TESSERACT_CONFIG = (
    "--oem 3 --psm 7 "
    "-c tessedit_char_whitelist=0123456789.% "
)

# General-purpose config for reading mixed text in a region (champion names,
# labels, numbers). PSM 6 = "uniform block of text". No whitelist.
GENERAL_TESSERACT_CONFIG = "--oem 3 --psm 6"

WINRATE_PATTERN = re.compile(r"(\d{1,3})(?:[.,](\d{1,2}))?\s*%?")
# Matches "57.8%" or "100%" anywhere in OCR output, with optional spaces.
PERCENT_PATTERN = re.compile(r"(\d{1,3}(?:[.,]\d{1,2})?)\s*%")


@dataclass
class OCRResult:
    text: str
    confidence: float  # mean Tesseract confidence in [0, 100], or -1 if unknown
    image: np.ndarray  # the preprocessed image actually fed to Tesseract


@dataclass
class OCRWord:
    text: str
    x: int       # center x in preprocessed-image coords
    y: int       # center y in preprocessed-image coords
    w: int
    h: int
    confidence: float


def preprocess(img: np.ndarray, scale: float = 3.0, invert: bool = False) -> np.ndarray:
    """Grayscale + upscale + Otsu threshold. Returns a uint8 binary image."""
    if img.ndim == 3:
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    else:
        gray = img
    if scale != 1.0:
        gray = cv2.resize(
            gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC
        )
    # Light denoise before threshold helps on textured backgrounds.
    gray = cv2.bilateralFilter(gray, d=5, sigmaColor=50, sigmaSpace=50)
    flag = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
    _, binary = cv2.threshold(gray, 0, 255, flag | cv2.THRESH_OTSU)
    return binary


def _run_tesseract(img: np.ndarray, config: str) -> tuple[str, float]:
    """Return (joined_text, mean_confidence). Confidence is -1 if Tesseract
    returned no per-word data."""
    data = pytesseract.image_to_data(
        img, config=config, output_type=pytesseract.Output.DICT
    )
    words: list[str] = []
    confs: list[float] = []
    for text, conf in zip(data.get("text", []), data.get("conf", [])):
        if not text or not text.strip():
            continue
        words.append(text.strip())
        try:
            c = float(conf)
        except (TypeError, ValueError):
            c = -1.0
        if c >= 0:
            confs.append(c)
    return " ".join(words), (sum(confs) / len(confs) if confs else -1.0)


def read_text(img: np.ndarray, config: str = WINRATE_TESSERACT_CONFIG) -> OCRResult:
    """Try both polarities of Otsu threshold; return the higher-confidence
    result. Falls back to the non-inverted version if confidences are equal
    (or both missing)."""
    mode = ocr_engine()
    if mode == "paddle":
        try:
            text, conf, _words = _run_paddle(img)
            if text.strip():
                return OCRResult(text=text, confidence=conf, image=img)
        except Exception as exc:  # noqa: BLE001 -- optional backend fallback
            raise

    best: OCRResult | None = None
    for invert in (False, True):
        pre = preprocess(img, invert=invert)
        text, conf = _run_tesseract(pre, config)
        candidate = OCRResult(text=text, confidence=conf, image=pre)
        if best is None or candidate.confidence > best.confidence:
            best = candidate
    assert best is not None

    # Hybrid mode pays for Paddle only when the cheap OCR result is not
    # trustworthy. This is the path used by batch data collection to avoid a
    # Gemini call for ordinary names and numeric fields.
    if mode == "auto" and (
        not best.text.strip()
        or best.confidence < AUTO_PADDLE_CONFIDENCE_THRESHOLD
    ):
        try:
            text, conf, _words = _run_paddle(img)
            if text.strip():
                return OCRResult(text=text, confidence=conf, image=img)
        except Exception as exc:  # noqa: BLE001 -- optional backend fallback
            _warn_once(f"[ocr] PaddleOCR unavailable ({exc}); "
                       "keeping Tesseract results for this run")
    return best


def parse_winrate(text: str) -> float | None:
    """Extract a percentage from raw OCR text. Returns float in [0, 100] or None."""
    if not text:
        return None
    cleaned = text.replace(" ", "").replace(",", ".")
    match = WINRATE_PATTERN.search(cleaned)
    if not match:
        return None
    whole = int(match.group(1))
    frac = match.group(2)
    value = float(f"{whole}.{frac}") if frac else float(whole)
    if value < 0 or value > 100:
        return None
    return value


def read_winrate(img: np.ndarray) -> tuple[float | None, OCRResult]:
    """Convenience: OCR + parse. Returns (winrate, raw_result)."""
    result = read_text(img, WINRATE_TESSERACT_CONFIG)
    return parse_winrate(result.text), result


# Pattern for the mastery SCORE on screen 5 — either a comma-grouped integer
# like "19,076" or a 3+ digit run like "638". 1-2 digit numbers are excluded
# as noise (score values are always big).
_SCORE_PATTERN = re.compile(r"^(\d{1,3}(?:,\d{3})+|\d{3,})$")

# Pattern for the GAMES count — any 1-5 digit integer or comma-grouped one.
# On the RECENT tab games counts are often single/double digits (the player
# played 12 games this period), so this is intentionally looser than
# _SCORE_PATTERN. The 5-digit cap avoids grabbing chunks of the score.
_GAMES_PATTERN = re.compile(r"^(\d{1,3}(?:,\d{3})?|\d{1,5})$")


#: A near-match is only attempted for names at least this long. Tesseract
#: corrupts a single character often enough to lose a whole tile -- "ZYRA"
#: reads as "LYRA", "HWEI" as "HWEIl" -- and those strings canonicalise to
#: nothing, so the tile is skipped and the row goes out blank. Allowing one
#: edit recovers them. The length floor exists because token-level matching
#: breaks the roster's own separation: no two CANONICAL names are within one
#: edit of each other, but "Master Yi" contributes the token "YI", which is
#: one edit from the champion "Vi". Four characters puts every such pair out
#: of reach; the eight shorter names (Vi, Jax, Lux, Mel, Vex, Zac, Zed, Zoe)
#: keep exact matching, which is what they have today.
_NEAR_MATCH_MIN_LEN = 4


def _within_one_edit(a: str, b: str) -> bool:
    """True when `a` and `b` differ by at most one insert, delete or substitute."""
    a, b = a.casefold(), b.casefold()
    if a == b:
        return True
    la, lb = len(a), len(b)
    if abs(la - lb) > 1:
        return False
    if la > lb:
        a, b, la, lb = b, a, lb, la
    i = 0
    while i < la and a[i] == b[i]:
        i += 1
    if la == lb:                       # substitution: rest must match
        return a[i + 1:] == b[i + 1:]
    return a[i:] == b[i + 1:]          # insertion into the longer string


def resolve_champion(tokens: list[str], target: str | None = None) -> str | None:
    """Canonical champion for `tokens`, with a narrow target-aware fallback.

    Exact canonicalisation is tried first and is unchanged. Only when it fails
    AND the caller already knows which champion it is looking for does a span
    within one edit of that name resolve to it.

    The fallback can only ever return `target`, so it cannot relabel one
    champion as another -- the failure it is capable of is anchoring on the
    wrong TILE, which `_NEAR_MATCH_MIN_LEN` is sized to prevent.
    """
    from . import champions as champ_module

    canonical = champ_module.match(tokens)
    if canonical is not None:
        return canonical
    if target and len(target) >= _NEAR_MATCH_MIN_LEN:
        if _within_one_edit(" ".join(tokens), target):
            return target
    return None


def find_target_data(
    image: np.ndarray,
    region: tuple[int, int, int, int],
    target: str,
    tile_half_width_px: int | None = None,
) -> tuple[float | None, int | None, int | None]:
    """OCR screen 5's champion-tile strip and return (winrate, score, games)
    for the `target` champion's tile, and ONLY that tile. The returned score
    and games belong to `target`, never to a neighboring tile.

    Within a tile the vertical order is (CHAMPION AND LANE tab):
        NAME -> "Highest Achieved" -> <score> -> "Games" -> <games> -> "Win Rate" -> <pct>

    On the RECENT tab the label changes to "Season highest" (and a few text
    positions shift because of character count) but the vertical ordering is
    still score-above-games-above-winrate, so the anchoring logic is the same.

    Strategy: anchor on the target champion-name word's position, then take
    only integers that are (a) below that y-position and (b) within
    tile_half_width_px of its x-position. The first such integer (smallest y)
    is the mastery score, the second is the games count.

    `tile_half_width_px` is in *preprocessed* (upscaled, scale=3.0)
    coordinates. When None (default), it is auto-derived from the OCR region
    width assuming 4 visible tiles: a tile is region_w/4 in original / ~3x
    upscaled, and we use ~80% of half-tile to stay comfortably inside our
    tile while excluding neighbors. Concrete defaults:
        emulator (region_w=909):  ~273   (was hardcoded 180)
        phone CHAMPION_LANE (1367): ~410
        phone RECENT (1561):       ~468
    """
    from . import champions as champ_module

    x, y, w, h = region
    crop = image[y:y + h, x:x + w]
    if crop.size == 0:
        return (None, None, None)

    # Auto-derive tile-half-width if caller didn't specify one. Formula:
    #     tile_w_original  = region_w / 4   (4 visible tiles)
    #     half_tile_upscaled = tile_w_original * scale / 2  (scale = 3.0)
    #     allowance        = 80% of half-tile, then capped at the tile center
    # The result scales correctly with whichever phone/emulator layout we hit.
    if tile_half_width_px is None:
        tile_half_width_px = int((w / 4) * 3.0 * 0.5 * 0.8)

    words = read_words(crop, GENERAL_TESSERACT_CONFIG)
    if not words:
        return (None, None, None)

    target_lower = target.lower()
    max_word_count = champ_module.MAX_WORD_COUNT

    # Find the target champion's name position (could be multi-word like
    # "Master Yi"). Pick the FIRST occurrence reading left-to-right.
    name_x: int | None = None
    name_y: int | None = None
    i = 0
    while i < len(words) and name_x is None:
        matched = False
        for span in range(min(max_word_count, len(words) - i), 0, -1):
            tokens = [words[i + k].text for k in range(span)]
            canonical = resolve_champion(tokens, target)
            if canonical is not None and canonical.lower() == target_lower:
                xs = [words[i + k].x for k in range(span)]
                ys = [words[i + k].y for k in range(span)]
                name_x = sum(xs) // span
                name_y = sum(ys) // span
                matched = True
                break
            elif canonical is not None:
                i += span
                matched = True
                break
        if not matched:
            i += 1

    if name_x is None or name_y is None:
        return (None, None, None)

    # Winrate: closest percentage (any y) to name_x. Also remember the y
    # of the in-tile percent so we can clip the games search above it.
    winrate: float | None = None
    pct_y_in_tile: int | None = None
    best_pct_dist = float("inf")
    for word in words:
        m = PERCENT_PATTERN.fullmatch(word.text)
        if not m:
            continue
        try:
            value = float(m.group(1).replace(",", "."))
        except ValueError:
            continue
        if not (0 <= value <= 100):
            continue
        dist = abs(word.x - name_x)
        if dist < best_pct_dist:
            best_pct_dist = dist
            winrate = value
        # In-tile percent: any percent within tile_half_width of the name
        # x, below the name. Track the topmost such percent.
        if (
            word.y > name_y
            and abs(word.x - name_x) <= tile_half_width_px
            and (pct_y_in_tile is None or word.y < pct_y_in_tile)
        ):
            pct_y_in_tile = word.y

    # SCORE pass: tight pattern + high lower bound. Mastery scores are
    # always large numbers, so this comfortably excludes stray digits and
    # mis-OCR'd percents.
    score: int | None = None
    score_y: int | None = None
    score_candidates: list[tuple[int, int]] = []  # (y, value)
    for word in words:
        if not _SCORE_PATTERN.match(word.text):
            continue
        try:
            value = int(word.text.replace(",", ""))
        except ValueError:
            continue
        if not (500 <= value <= 10_000_000):
            continue
        if word.y <= name_y:
            continue
        if abs(word.x - name_x) > tile_half_width_px:
            continue
        score_candidates.append((word.y, value))
    score_candidates.sort()
    if score_candidates:
        score_y, score = score_candidates[0]

    # GAMES pass: looser pattern (1+ digit) bounded between the score's y
    # and the percent's y, so we don't grab the winrate digits if Tesseract
    # dropped the % sign. This fixes the RECENT-tab case where a player
    # has fewer than 100 games and the old single-pass logic excluded
    # them as "noise".
    games: int | None = None
    if score_y is not None:
        games_candidates: list[tuple[int, int]] = []
        for word in words:
            if not _GAMES_PATTERN.match(word.text):
                continue
            try:
                value = int(word.text.replace(",", ""))
            except ValueError:
                continue
            if not (1 <= value <= 100_000):
                continue
            if word.y <= score_y:
                continue
            if pct_y_in_tile is not None and word.y >= pct_y_in_tile:
                continue
            if abs(word.x - name_x) > tile_half_width_px:
                continue
            # Defence in depth: skip values that *look* like a winrate
            # whose '%' was dropped by OCR. Anything <= 100 sitting close
            # to the in-tile percent's y (when we couldn't find one) is
            # suspicious, but we can't tell reliably without an anchor;
            # the score_y / pct_y_in_tile sandwich is the real guard here.
            games_candidates.append((word.y, value))
        games_candidates.sort()
        if games_candidates:
            games = games_candidates[0][1]

    return (winrate, score, games)


def read_words(img: np.ndarray, config: str = GENERAL_TESSERACT_CONFIG) -> list[OCRWord]:
    """Run OCR and return per-word data with bounding boxes.

    Tries both threshold polarities (like read_text) and returns whichever set
    of words had higher mean confidence.
    """
    mode = ocr_engine()
    if mode == "paddle":
        try:
            _text, _conf, words = _run_paddle(img)
            if words and any(word.x or word.y for word in words):
                return words
        except Exception:
            raise

    best: tuple[float, list[OCRWord]] | None = None
    for invert in (False, True):
        pre = preprocess(img, invert=invert)
        data = pytesseract.image_to_data(
            pre, config=config, output_type=pytesseract.Output.DICT
        )
        words: list[OCRWord] = []
        confs: list[float] = []
        n = len(data.get("text", []))
        for i in range(n):
            text = (data["text"][i] or "").strip()
            if not text:
                continue
            try:
                conf = float(data["conf"][i])
            except (TypeError, ValueError):
                conf = -1.0
            x, y = data["left"][i], data["top"][i]
            w, h = data["width"][i], data["height"][i]
            words.append(OCRWord(
                text=text,
                x=x + w // 2,
                y=y + h // 2,
                w=w,
                h=h,
                confidence=conf,
            ))
            if conf >= 0:
                confs.append(conf)
        mean = sum(confs) / len(confs) if confs else -1.0
        if best is None or mean > best[0]:
            best = (mean, words)
    assert best is not None

    if mode == "auto" and (
        not best[1]
        or best[0] < AUTO_PADDLE_CONFIDENCE_THRESHOLD
    ):
        try:
            _text, _conf, words = _run_paddle(img)
            if words and any(word.x or word.y for word in words):
                return words
        except Exception as exc:  # noqa: BLE001 -- optional backend fallback
            _warn_once(f"[ocr] PaddleOCR unavailable ({exc}); "
                       "keeping Tesseract results for this run")
    return best[1]


_RANK_BADGE_CONFIGS = (
    "--oem 3 --psm 7 -c tessedit_char_whitelist=0123456789",
    "--oem 3 --psm 8 -c tessedit_char_whitelist=0123456789",
    "--oem 3 --psm 10 -c tessedit_char_whitelist=0123456789",
    "--oem 3 --psm 13 -c tessedit_char_whitelist=0123456789",
)


def read_rank_badge(
    image: np.ndarray,
    slot_idx: int,
    rank_1_y: int,
    row_pitch: float,
    badge_x_range: tuple[int, int],
    band_half_height: int = 45,
) -> tuple[int, int, int] | None:
    """OCR the rank-number badge at the given slot.

    Returns (rank, y_top, y_bottom) of the detected digit in original image
    coordinates, or None if nothing parseable was found. y_top/y_bottom give
    the actual bounding box of the digit on screen — used by the scroll
    safety check to detect partial visibility.

    Tries multiple PSMs and both threshold polarities since banner styles
    vary by rank. Rank 1 has a stylized gold trophy that does not OCR.
    """
    cy = int(round(rank_1_y + slot_idx * row_pitch))
    x0, x1 = badge_x_range
    y_start = max(0, cy - band_half_height)
    crop = image[y_start: cy + band_half_height, x0:x1]
    if crop.size == 0:
        return None

    if ocr_engine() in {"paddle", "auto"}:
        try:
            for word in read_words(crop, GENERAL_TESSERACT_CONFIG):
                if not word.text.isdigit():
                    continue
                rank = int(word.text)
                if not (1 <= rank <= 999):
                    continue
                return (rank, y_start + word.y - word.h // 2,
                        y_start + word.y + word.h // 2)
        except Exception:
            if ocr_engine() == "paddle":
                raise

    for invert in (False, True):
        pre = preprocess(crop, invert=invert)
        # preprocess() upscales the image; recover the y scale factor so we
        # can map detected bounding boxes back to original image coords.
        scale_y = pre.shape[0] / max(1, crop.shape[0])
        for cfg in _RANK_BADGE_CONFIGS:
            data = pytesseract.image_to_data(
                pre, config=cfg, output_type=pytesseract.Output.DICT
            )
            n = len(data.get("text", []))
            for i in range(n):
                text = (data["text"][i] or "").strip()
                if not text or not text.isdigit():
                    continue
                try:
                    rank = int(text)
                except ValueError:
                    continue
                y_top_us = data["top"][i]
                y_bot_us = y_top_us + data["height"][i]
                y_top = y_start + int(round(y_top_us / scale_y))
                y_bot = y_start + int(round(y_bot_us / scale_y))
                return (rank, y_top, y_bot)
    return None


def read_all_visible_ranks(
    image: np.ndarray,
    rank_1_y: int,
    row_pitch: float,
    badge_x_range: tuple[int, int],
    num_slots: int = 5,
) -> dict[int, tuple[int, int, int]]:
    """Return {slot_idx: (rank, y_top, y_bottom)} for every slot whose badge
    OCR'd successfully. y values are in original image coordinates."""
    out: dict[int, tuple[int, int, int]] = {}
    for slot in range(num_slots):
        r = read_rank_badge(image, slot, rank_1_y, row_pitch, badge_x_range)
        if r is not None:
            out[slot] = r
    return out


def scan_visible_ranks(
    image: np.ndarray,
    badge_x_range: tuple[int, int],
    y_range: tuple[int, int] | None = None,
    max_rank: int = 250,
    hint: float | None = None,
    expected_pitch: float | None = None,
) -> tuple[dict[int, int], float | None]:
    """Locate every rank badge visible in the leaderboard's badge column.

    One screenshot, one OCR pass over the badge-column strip: returns
    ({rank: row_center_y_in_original_coords}, measured_row_pitch_px).
    Pitch is None when fewer than two consecutive ranks were read.

    This is what makes tap-by-detection work: instead of assuming rows sit at
    calibrated positions, we read where they actually are after any scroll and
    tap those coordinates. Rank 1's stylized trophy badge does not OCR — when
    rank 2 and a pitch are known, rank 1 is extrapolated one pitch above.

    Robustness: OCR misreads are filtered by keeping the longest chain of
    top-to-bottom ranks that increase by exactly +1 (leaderboard rows are
    always consecutive). A lone garbage token cannot survive that filter.
    """
    x0, x1 = badge_x_range
    h = image.shape[0]
    # Full height by default. This primitive is shared by the legacy layout,
    # by cropped frames in the tests, and by the column auto-locator, so it
    # cannot assume where the list sits; callers that DO know pass y_range.
    # On the 2026-09 layout that matters: scanning full height reads the
    # header's "Server" dropdown and the pinned "Top N%" row as ranks. See
    # config.SCREEN_LIST_Y_RANGE, which the live scanner passes.
    y0, y1 = y_range if y_range is not None else (0, h)
    y0, y1 = max(0, y0), min(h, y1)
    crop = image[y0:y1, x0:x1]
    if crop.size == 0:
        return {}, None

    scale = 3.0
    candidates: list[tuple[int, int]] = []  # (y_orig_center, ocr_rank)

    def _collect(pre: np.ndarray) -> None:
        data = pytesseract.image_to_data(
            pre,
            config="--oem 3 --psm 6 -c tessedit_char_whitelist=0123456789",
            output_type=pytesseract.Output.DICT,
        )
        n = len(data.get("text", []))
        for i in range(n):
            text = (data["text"][i] or "").strip()
            if not text.isdigit():
                continue
            rank = int(text)
            if not (1 <= rank <= max_rank):
                continue
            cy_pre = data["top"][i] + data["height"][i] // 2
            cy = y0 + int(round(cy_pre / scale))
            # Merge only IDENTICAL detections (same row, same digits). Passes
            # are allowed to DISAGREE about a row: a first-wins merge once let
            # the flatten pass's misreads mask the classic pass's correct
            # digits at the same y, leaving no correct chain to find. The
            # chain builder's pitch constraint keeps one chain from using two
            # same-row hypotheses, and grid-snap infers ranks from position,
            # so competing hypotheses are safe everywhere downstream.
            if any(abs(cy - c) < 12 and rank == r for c, r in candidates):
                continue
            candidates.append((cy, rank))

    # TEMPLATE PASS, ahead of every OCR pass. The badges are one font at one
    # size, so they can be compared against the game's own glyphs instead of
    # interpreted -- which is both exact where tesseract is not (it reads this
    # "3" as a "5") and ~25x faster (65ms a frame against 1.5-3s). It declines
    # rather than guesses, so a clipped edge row simply does not appear and
    # the grid inference below places it. Falls through to OCR untouched when
    # no bank has been built.
    for _rank, _cy in rank_digits.read_column(image, badge_x_range, (y0, y1)).items():
        if 1 <= _rank <= max_rank:
            candidates.append((_cy, _rank))

    # OCR only when the templates came up short. This used to run FIRST and
    # unconditionally, so the expensive engine was paid even on the frames the
    # bank answered on its own. Measured over 120 CN leaderboard frames, the
    # templates reach four badges on 75.8% of them at ~13ms, against seconds
    # for a Paddle pass -- and on a live run Paddle loads its models mid-scrape
    # the first time it is reached. The later fallbacks below already carried
    # this exact guard; this one simply did not.
    if len(candidates) < 4 and ocr_engine() in {"paddle", "auto"}:
        try:
            for word in read_words(crop, GENERAL_TESSERACT_CONFIG):
                if not word.text.isdigit():
                    continue
                rank = int(word.text)
                if 1 <= rank <= max_rank and word.y:
                    candidates.append((y0 + word.y, rank))
        except Exception:
            if ocr_engine() == "paddle":
                raise

    if len(candidates) < 4:
        # Illumination flattening before Otsu: the panel's vertical luminance
        # gradient made a GLOBAL threshold binarize lower rows thicker, which
        # deterministically closed the open top of "3" into "5" (and "2" into
        # "4") -- a real frame read rank 31 as 51 at 86 confidence, twice in a
        # row. Dividing out the low-frequency background removes the gradient;
        # the glyphs keep their local contrast.
        gray0 = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        g = gray0.astype(np.float32)
        bg = cv2.GaussianBlur(g, (0, 0), sigmaX=25)
        flat = np.clip((g / np.maximum(bg, 1.0)) * 128.0, 0, 255).astype(np.uint8)
        flat = cv2.resize(flat, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        flat = cv2.bilateralFilter(flat, d=5, sigmaColor=50, sigmaSpace=50)
        # PSM 6 is the only mode that reads these ornate banner badges
        # (verified against saved screenshots; sparse-text PSMs return
        # nothing).
        for invert in (False, True):
            flag = cv2.THRESH_BINARY_INV if invert else cv2.THRESH_BINARY
            _, pre = cv2.threshold(flat, 0, 255, flag | cv2.THRESH_OTSU)
            _collect(pre)

    if len(candidates) < 4:
        # Ornate badge styles (the emulator's gold/silver/bronze banners)
        # lose contrast under flattening; the classic global-Otsu path reads
        # those. Only runs when the flattened pass came up short.
        for invert in (False, True):
            _collect(preprocess(crop, scale=scale, invert=invert))

    if len(candidates) < 4:
        # Last resort: adaptive thresholding, per-neighborhood and immune to
        # anything global illumination can do.
        gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY) if crop.ndim == 3 else crop
        gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
        for thresh_type in (cv2.THRESH_BINARY, cv2.THRESH_BINARY_INV):
            pre = cv2.adaptiveThreshold(
                gray, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, thresh_type, 61, 6)
            _collect(pre)

    if not candidates:
        return {}, None
    candidates.sort()

    # Anchor: runs of consecutive (+1) ranks going down the screen.
    # Leaderboard rows are always consecutive, so chains are built from
    # plausibly-correct badges -- but misreads can BE consecutive too: a real
    # frame read "29,30,51,52,53" ("31-33" misread as "51-53"), and pure
    # longest-chain picked the majority-wrong run, then grid-snapped the two
    # CORRECT reads to match it. The caller's predicted position (`hint`)
    # therefore outweighs one extra chain link: a chain near the prediction
    # beats a slightly longer chain claiming a physically impossible teleport.
    # Once the right chain anchors, grid-snap rewrites the misread badges by
    # position, so the same OCR output yields a fully correct window.
    def chain_mean(ch: list[tuple[int, int]]) -> float:
        return sum(r for _, r in ch) / len(ch)

    def chain_score(ch: list[tuple[int, int]]) -> float:
        score = float(len(ch))
        # Chain LENGTH is not only a confidence proxy, it is what produces the
        # row pitch: a one-link chain has no spacing to measure, so grid
        # inference cannot extrapolate a window from it. Weighting a trusted
        # template read above a longer tesseract chain is therefore a trap --
        # tried, and measured WORSE (6 of 9 captured frames against 8 of 9),
        # because the trusted link won and then had nothing to extrapolate
        # with. Leave length as the primary term.
        if hint is not None and abs(chain_mean(ch) - hint) <= 6:
            score += 2.5
        return score

    def gap_ok(chain: list[tuple[int, int]], y_new: int) -> bool:
        """Consecutive ranks must sit ONE row pitch apart vertically. Without
        this, two misread badges 3 rows apart once chained as 'ranks 2,3'
        (455px gap) and outvoted the real rows. Chains self-establish their
        pitch from the first link; later links must agree with it."""
        gap = y_new - chain[-1][0]
        if not (40 <= gap <= 250):
            return False
        if len(chain) >= 2:
            prev_gap = chain[-1][0] - chain[-2][0]
            if abs(gap - prev_gap) > 0.3 * prev_gap:
                return False
        if expected_pitch is not None and abs(gap - expected_pitch) > 0.35 * expected_pitch:
            return False
        return True

    def readings(ch: list[tuple[int, int]]) -> list[list[tuple[int, int]]]:
        """A chain's plausible interpretations: as read, plus the tens-digit
        rescue below.

        In this font a "3" and a "5" (and a "2" and a "4") differ only by
        whether the glyph's top stroke reads as closed, and the illumination
        flattening biases the LEADING digit hardest: the tens digit sits
        against ~90px of dark gutter, so its local background estimate comes
        out low, the glyph binarizes thicker, and the open top of a 3 closes
        into a 5. The units digit, flanked by the other glyph, is almost
        never wrong -- on one frame "33" read as "53", the same glyph right
        twice over in one row.

        The whole visible window shares one binarization, so it misreads
        TOGETHER, by exactly one tens digit: a saved frame showing 31-35
        scanned as 51-55, one showing 29-33 scanned as 49-53. Being
        internally consecutive, the wrong window is invisible to the chain
        filter -- 51,52,53 looks as legitimate as 31,32,33 -- and the hint
        then rejects it, leaving the one badge that happened to read
        correctly and a lost position.

        The correction is only ever DOWNWARD. Thickening closes an open top,
        so 3 reads as 5 and 2 reads as 4; nothing thins a 5 back into a 3.
        Every frame with known ground truth reads HIGH, so a chain is only
        ever offered a reading 20 lower, never 20 higher. Three guards then
        keep this from rewriting a correct scan whose HINT has gone stale
        (the prediction is an estimate, and a fling can overshoot 10+ rows):
          * digit-plausible: every tens digit must be a 4 or a 5, the only
            two that this misread can produce;
          * the raw reading must be implausible against the prediction and
            the shifted one squarely on it;
          * corroboration: some OTHER read must sit on the shifted grid AND
            already report the rank that grid gives it. A real misread is
            always partial -- the passes disagree per row -- so the badges
            that came out right vouch for the correction. That includes a
            rival reading of a row the chain already uses: one frame had
            y=740 read as both "54" (which the chain took) and "34" (which
            the flattened pass got right), and the second reading is
            independent evidence, not the row vouching for itself. When
            every read agrees on the same wrong answer there is nothing to
            vouch, and refusing leaves us where we are today.
        """
        out = [ch]
        if hint is None or chain_mean(ch) - hint <= 15:
            return out
        pitch_ch = ((ch[-1][0] - ch[0][0]) / (len(ch) - 1)) if len(ch) >= 2 else expected_pitch
        if not pitch_ch or pitch_ch <= 0:
            return out
        shifted = [(y, r - 20) for y, r in ch]
        if shifted[0][1] < 1:
            return out
        if any((r // 10) % 10 not in (4, 5) for _, r in ch):
            return out
        if abs(chain_mean(shifted) - hint) > 6:
            return out
        own = set(ch)
        anchor_y, anchor_rank = shifted[0]
        if any(
            (cy, cr) not in own
            and abs((cy - anchor_y) / pitch_ch - round((cy - anchor_y) / pitch_ch)) <= 0.35
            and anchor_rank + round((cy - anchor_y) / pitch_ch) == cr
            for cy, cr in candidates
        ):
            out.append(shifted)
        return out

    best_chain: list[tuple[int, int]] = []
    for start in range(len(candidates)):
        raw = [candidates[start]]
        for j in range(start + 1, len(candidates)):
            if candidates[j][1] == raw[-1][1] + 1 and gap_ok(raw, candidates[j][0]):
                raw.append(candidates[j])
        for chain in readings(raw):
            if not best_chain or chain_score(chain) > chain_score(best_chain):
                best_chain = chain
            elif (
                chain_score(chain) == chain_score(best_chain) and hint is not None
                and abs(chain_mean(chain) - hint) < abs(chain_mean(best_chain) - hint)
            ):
                best_chain = chain
    if not best_chain:
        return {}, None

    ranks = {rank: y for y, rank in best_chain}
    pitch: float | None = None
    if len(best_chain) >= 2:
        (y_first, r_first), (y_last, r_last) = best_chain[0], best_chain[-1]
        pitch = (y_last - y_first) / (r_last - r_first)

    # Row pitch is a DEVICE CONSTANT (~0.135x screen height on every layout
    # measured). A chain whose pitch disagrees with the known value is built
    # from garbage tokens (avatar digits, name text), not badges -- and
    # top-fill would then inflate it into a convincing fake window ("ranks
    # 1-17"). Reject it outright.
    if (
        expected_pitch is not None and pitch is not None
        and abs(pitch - expected_pitch) / expected_pitch > 0.30
    ):
        return {}, None

    if pitch is not None and pitch > 0:
        # Grid-snap correction: rows are evenly spaced, so any detection whose
        # y sits on a grid slot IS that slot's rank, whatever digit OCR read.
        # (Observed: the bronze "3" banner misreads as "2"; its position still
        # identifies it unambiguously.)
        anchor_y, anchor_rank = best_chain[0]
        for cy, _ocr_rank in candidates:
            slots_away = (cy - anchor_y) / pitch
            slot = round(slots_away)
            if abs(slots_away - slot) > 0.35:
                continue  # not on the grid: genuine garbage, drop it
            inferred = anchor_rank + slot
            if inferred < 1 or inferred > max_rank or inferred in ranks:
                continue
            ranks[inferred] = cy
        # The TOP badges (gold/silver trophies, ranks 1-2) OCR worst, but
        # their rows sit on the same grid: fill every missing rank above the
        # topmost read badge, as long as its extrapolated y still lands
        # plausibly inside the list area -- a genuinely scrolled-off rank
        # would extrapolate above the list top and is never invented.
        min_y = y0 + 0.09 * (y1 - y0)
        r = min(ranks)
        y_up = float(ranks[r])
        while r > 1 and y_up - pitch >= min_y:
            r -= 1
            y_up -= pitch
            ranks.setdefault(r, int(round(y_up)))
    return ranks, pitch


def scan_champion_rows(
    image: np.ndarray,
    name_x_range: tuple[int, int],
    y_range: tuple[int, int] = (150, 1020),
) -> list[tuple[int, str | None]]:
    """Locate champion rows on the CHAMPION tab of the leaderboard.

    Unlike player rows there are no number badges -- rows are identified by
    the champion NAME text. Returns [(row_center_y, canonical_name_or_None)]
    top to bottom. Rows whose name failed OCR are still returned as grid
    slots (name None): rows sit on the same ~146px pitch as player rows, so
    a gap of ~2 pitches between named rows means one unread row between them.
    The caller confirms identity from the screen-2 champion label anyway.
    """
    # 2026-09-25 leaderboard relayout: the CHAMPION tab no longer renders the
    # champion name as text anywhere. Rows carry a PORTRAIT plus that
    # champion's rank-1 player and score, and the bottom-left name label on
    # screen 2 was removed outright. Both callers pass None now, so fail here
    # with the reason rather than deeper in numpy with a TypeError, or worse,
    # silently returning "no rows" and letting the recovery loop spin.
    if name_x_range is None:
        raise NotImplementedError(
            "scan_champion_rows needs the champion NAME text, which the 2026-09-25 "
            "leaderboard relayout removed. Champion identity now has to come "
            "from portrait matching (src/icon_match.py against "
            "web-next/public/champions) or from the build popup, which still "
            "prints the name. See coords/screen_1.json and data/new leaderboard/.")

    from . import champions as champ_module

    x0, x1 = name_x_range
    y0, y1 = y_range
    crop = image[y0:y1, x0:x1]
    if crop.size == 0:
        return []
    scale = 3.0
    words = read_words(crop, GENERAL_TESSERACT_CONFIG)
    # group words into rows by (downscaled) y proximity
    groups: list[list[OCRWord]] = []
    for w in sorted(words, key=lambda w: w.y):
        if groups and abs(w.y - groups[-1][-1].y) < 60:  # preprocessed coords
            groups[-1].append(w)
        else:
            groups.append([w])
    named: list[tuple[int, str]] = []
    for g in groups:
        toks = [w.text for w in sorted(g, key=lambda w: w.x)]
        hit = None
        for span in range(min(champ_module.MAX_WORD_COUNT, len(toks)), 0, -1):
            for start in range(len(toks) - span + 1):
                hit = champ_module.match(toks[start:start + span])
                if hit:
                    break
            if hit:
                break
        if hit:
            cy = y0 + int(round(sum(w.y for w in g) / len(g) / scale))
            named.append((cy, hit))
    if not named:
        return []
    named.sort()
    # pitch from consecutive named rows (fallback to the device constant)
    diffs = [b[0] - a[0] for a, b in zip(named, named[1:]) if 100 <= b[0] - a[0] <= 200]
    pitch = (sum(diffs) / len(diffs)) if diffs else 146.0
    # grid-fill unread slots between and around the named rows
    slots: list[tuple[int, str | None]] = list(named)
    for (ya, _na), (yb, _nb) in zip(named, named[1:]):
        gap = round((yb - ya) / pitch)
        for k in range(1, gap):
            slots.append((int(round(ya + k * pitch)), None))
    # extend one slot above/below when there is room inside the list area
    top_y, bot_y = named[0][0], named[-1][0]
    if top_y - pitch > y0 + 40:
        slots.append((int(round(top_y - pitch)), None))
    if bot_y + pitch < y1 - 40:
        slots.append((int(round(bot_y + pitch)), None))
    slots.sort(key=lambda t: t[0])
    return slots


def locate_badge_column(
    image: np.ndarray,
    window_w: int = 170,
    step: int = 50,
) -> tuple[tuple[int, int] | None, dict[int, int], float | None]:
    """Find the rank-badge column automatically by sliding an OCR window
    across the left half of the screen and keeping whichever x-window yields
    the most rank badges. Returns (x_range, ranks, pitch) — x_range is None
    if nothing scanned like a leaderboard.

    Meant to run once per session (or when the configured range finds
    nothing), then be persisted via config.save_calibration, since it costs
    several OCR passes.
    """
    w = image.shape[1]
    best: tuple[int, tuple[int, int], dict[int, int], float | None] | None = None
    for x0 in range(int(w * 0.25), int(w * 0.60) - window_w, step):
        rng = (x0, x0 + window_w)
        ranks, pitch = scan_visible_ranks(image, rng)
        # Acceptance is strict because a wrong answer gets PERSISTED: at
        # least 4 badges, and a pitch matching how leaderboard rows actually
        # render (both measured devices sit at ~0.135x screen height; the
        # band below covers standard layouts -- a compact/popup layout needs
        # manual --badge-x calibration). One real run locked onto avatar
        # digits at the right of the list and poisoned every later run.
        if pitch is None or not (100 <= pitch <= 200) or len(ranks) < 4:
            continue
        score = len(ranks)
        if best is None or score > best[0]:
            best = (score, rng, ranks, pitch)
    if best is None:
        return None, {}, None
    return best[1], best[2], best[3]


def read_player_name(image: np.ndarray, region: tuple[int, int, int, int],
                     prefer: str = "") -> str | None:
    """OCR a region containing a player's display name (e.g. shown at the
    top of screen 5). Returns the cleaned-up string (whitespace collapsed,
    leading/trailing junk stripped), or None if OCR returned nothing.

    Unlike read_champion_name, this doesn't try to match against any list —
    it just gives back whatever the engine saw. The returned text may contain
    non-ASCII characters (Chinese/Korean etc.) since we use the general
    PSM-6 config without any character whitelist.

    `prefer="paddle"` reads with PaddleOCR FIRST rather than treating it as a
    low-confidence fallback. That distinction matters because Tesseract does
    not flag its own errors on this crop: measured over 60 captured names its
    confidence ran 46-96 when right and 8-92 when WRONG, and 10 of 16 wrong
    reads cleared the fallback threshold. It catches script failure (CJK
    scored 8-32) and is blind to character failure ("Därtâñän" read as
    "Dartanan" at 92), because a plausible ASCII string is exactly what it is
    confident about. No threshold separates those, so the only way to get the
    better engine onto this crop is to ask it first.

    Falls back to Tesseract whenever Paddle is unavailable or returns nothing,
    so a missing optional dependency degrades the result instead of the run.
    """
    x, y, w, h = region
    crop = image[y:y + h, x:x + w]
    if crop.size == 0:
        return None
    if prefer == "paddle":
        try:
            text, _score, _words = _run_paddle(crop)
            text = " ".join(text.split()).strip()
            if text:
                return text
        except Exception as exc:  # noqa: BLE001 -- optional backend
            _warn_once(f"[ocr] PaddleOCR unavailable ({exc}); "
                       "reading names with Tesseract for this run")
    result = read_text(crop, GENERAL_TESSERACT_CONFIG)
    text = " ".join(result.text.split()).strip()
    return text or None


def read_champion_name(image: np.ndarray, region: tuple[int, int, int, int]) -> str | None:
    """OCR a region containing a single champion-name label (e.g. "AATROX")
    and return the canonical champion name. Returns None if no match."""
    # 2026-09-25 leaderboard relayout: the CHAMPION tab no longer renders the
    # champion name as text anywhere. Rows carry a PORTRAIT plus that
    # champion's rank-1 player and score, and the bottom-left name label on
    # screen 2 was removed outright. Both callers pass None now, so fail here
    # with the reason rather than deeper in numpy with a TypeError, or worse,
    # silently returning "no rows" and letting the recovery loop spin.
    if region is None:
        raise NotImplementedError(
            "read_champion_name needs the champion NAME text, which the 2026-09-25 "
            "leaderboard relayout removed. Champion identity now has to come "
            "from portrait matching (src/icon_match.py against "
            "web-next/public/champions) or from the build popup, which still "
            "prints the name. See coords/screen_1.json and data/new leaderboard/.")

    from . import champions as champ_module

    def _match(text: str) -> str | None:
        tokens = [t for t in text.split() if t.strip()]
        # Try longest spans first (handles "Master Yi", "Twisted Fate", etc.)
        for span in range(min(champ_module.MAX_WORD_COUNT, len(tokens)), 0, -1):
            for start in range(len(tokens) - span + 1):
                canonical = champ_module.match(tokens[start:start + span])
                if canonical is not None:
                    return canonical
        return None

    x, y, w, h = region
    crop = image[y:y + h, x:x + w]
    if crop.size == 0:
        return None
    hit = _match(read_text(crop, GENERAL_TESSERACT_CONFIG).text)
    if hit is not None:
        return hit
    # Global Otsu fails when the label sits on BRIGHT splash art (cream
    # 'KARMA' over Karma's pale robes read as nothing four sessions in a
    # row, and the carousel skipped every champion whose art happened to be
    # light behind the label). Morphological TOPHAT isolates bright
    # structures narrower than the kernel -- the text strokes -- from any
    # smooth background, bright or dark; measured as the only pipeline of
    # seven that read the failing frames. 5x scale and an uppercase
    # whitelist were both required for short stylized names ('ZOE' read as
    # 'Py wih' at 3x unrestricted). Runs only when the fast path found
    # nothing, so ordinary frames pay nothing.
    # Resize the COLOR crop BEFORE grayscaling: cubic interpolation across
    # three channels preserves stroke edges that die in gray ('ZOE' at 96
    # confidence vs a lone 'K' with the orders swapped -- measured).
    up = cv2.resize(crop, None, fx=5.0, fy=5.0, interpolation=cv2.INTER_CUBIC)
    gray = cv2.cvtColor(up, cv2.COLOR_BGR2GRAY) if up.ndim == 3 else up
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (57, 57))
    tophat = cv2.morphologyEx(gray, cv2.MORPH_TOPHAT, kernel)
    _, pre = cv2.threshold(tophat, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)
    # The whitelist needs the apostrophe for K'SANTE / CHO'GATH labels, and
    # pytesseract splits config with shlex(posix=True) everywhere but Windows,
    # where a bare ' is an unclosed quote ("No closing quotation" on CI).
    # shlex.quote produces the POSIX-safe form; Windows splits non-posix and
    # must keep the bare form it has always used.
    _whitelist = "tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ'&"
    if os.name == "nt":
        config = f"--oem 3 --psm 7 -c {_whitelist} "
    else:
        config = f"--oem 3 --psm 7 -c {shlex.quote(_whitelist)}"
    text, _conf = _run_tesseract(pre, config)
    return _match(text)


def find_champion_winrates(
    image: np.ndarray,
    region: tuple[int, int, int, int],
    champions: list[str] | None = None,
    target: str | None = None,
) -> dict[str, float]:
    """OCR a region containing one or more champion tiles and return a dict
    mapping canonical champion name -> winrate.

    Pairs each champion-name word with the percentage word that is nearest in
    x-position (same column = same tile).

    `target`, when given, lets a span within one edit of that name resolve to
    it -- see resolve_champion. Callers that already know which champion they
    want should pass it: without it this function is the gate that rejects a
    tile whose name OCR'd one character wrong, before the extractor ever runs.
    """
    from . import champions as champ_module

    champ_module_local = champ_module
    if champions is None:
        champions = champ_module_local.CHAMPIONS

    x, y, w, h = region
    crop = image[y:y + h, x:x + w]
    words = read_words(crop, GENERAL_TESSERACT_CONFIG)
    if not words:
        return {}

    # Find champion-name matches (greedy left-to-right, allowing multi-word names).
    name_hits: list[tuple[str, int]] = []  # (canonical_name, x_center)
    i = 0
    max_words = champ_module_local.MAX_WORD_COUNT
    while i < len(words):
        matched = False
        for span in range(min(max_words, len(words) - i), 0, -1):
            tokens = [words[i + k].text for k in range(span)]
            canonical = resolve_champion(tokens, target)
            if canonical is not None:
                xs = [words[i + k].x for k in range(span)]
                name_hits.append((canonical, sum(xs) // span))
                i += span
                matched = True
                break
        if not matched:
            i += 1

    # Find percentage matches.
    pct_hits: list[tuple[float, int]] = []  # (value, x_center)
    for word in words:
        m = PERCENT_PATTERN.fullmatch(word.text)
        if not m:
            continue
        try:
            value = float(m.group(1).replace(",", "."))
        except ValueError:
            continue
        if 0 <= value <= 100:
            pct_hits.append((value, word.x))

    # Pair each name with the percentage at the closest x.
    result: dict[str, float] = {}
    for name, nx in name_hits:
        if not pct_hits:
            break
        value, _px = min(pct_hits, key=lambda p: abs(p[1] - nx))
        result[name] = value
    return result


def _parse_crop(s: str) -> tuple[int, int, int, int]:
    parts = [int(p) for p in s.split(",")]
    if len(parts) != 4:
        raise argparse.ArgumentTypeError("crop must be 'x,y,w,h'")
    return tuple(parts)  # type: ignore[return-value]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("image", type=Path, help="Path to a saved screenshot")
    parser.add_argument(
        "--crop", type=_parse_crop, default=None,
        help="Region to OCR as 'x,y,w,h' in image coords (default: whole image)",
    )
    parser.add_argument(
        "--mode", choices=("winrate", "text"), default="winrate",
        help="winrate: digits/percent whitelist + parse %. text: general OCR (names, labels, etc).",
    )
    parser.add_argument(
        "--debug", action="store_true",
        help="Save the preprocessed image next to the input as *_pre.png",
    )
    args = parser.parse_args()

    img = cv2.imread(str(args.image))
    if img is None:
        print(f"error: could not read {args.image}", file=sys.stderr)
        return 1

    if args.crop is not None:
        x, y, w, h = args.crop
        H, W = img.shape[:2]
        if x < 0 or y < 0 or x + w > W or y + h > H:
            print(f"error: crop {args.crop} out of bounds for {W}x{H} image", file=sys.stderr)
            return 1
        img = img[y:y + h, x:x + w]

    if args.mode == "winrate":
        value, result = read_winrate(img)
        print(f"raw text   : {result.text!r}")
        print(f"confidence : {result.confidence:.1f}")
        print(f"winrate    : {value}")
    else:
        result = read_text(img, GENERAL_TESSERACT_CONFIG)
        print(f"raw text   : {result.text!r}")
        print(f"confidence : {result.confidence:.1f}")

    if args.debug:
        out = args.image.with_name(args.image.stem + "_pre.png")
        cv2.imwrite(str(out), result.image)
        print(f"preprocessed image -> {out}")

    return 0


if __name__ == "__main__":
    sys.exit(main())


# --------------------------------------------------------------- CN strip --
#: The CN leaderboard strip is Chinese end to end: the champion name AND all
#: three field labels. Tesseract reads it as "Nf NN NNN Wt seuK Be FER", so
#: find_champion_winrates matches no champion and every CN rank is reported
#: "target not visible". Paddle reads the same crop exactly.
#:
#: Paddle also returns each field as ONE line ("胜率：61.8%") rather than a
#: bare percentage token, so the value is searched for inside the label line
#: instead of matched against the whole word.
CN_STRIP_LABELS = {
    "score": ("赛季最高", "赛李最高", "赛季最髙"),   # season high
    "games": ("场次",),
    "winrate": ("胜率", "肚率"),
}
#: Tiles sit ~276px apart on the reference strip; half that separates them
#: without splitting a tile whose lines wander a few px in x.
_CN_TILE_X_TOLERANCE = 130
_CN_NUMBER = re.compile(r"(\d+(?:[.,]\d+)?)")


#: What the GAME CLIENT renders, where that differs from Tencent's published
#: hero list (which is where cn_winrates.json gets its names).
#:
#: Both observed on captured strips, not guessed:
#:   慧      Hwei is absent from the hero list entirely, so the map had no
#:           spelling of him at all and every Hwei tile was discarded.
#:   塔莉娅   the client writes 娅 where the list writes 垭. Same champion,
#:           different character, and an exact lookup cannot bridge it.
#:   塞拉斯   Sylas (7.3f, hero 10120). In the map once cn_winrates.json
#:           carries him, but a checkout with older China data does not, and
#:           the 2026-11-17 loadout walk skipped him and dropped him from 79
#:           matchup rows that way. The app titles him 解脱者塞拉斯.
#:   雷克塞   Rek'Sai (released 2026-12-04, hero 10145), for the same reason
#:           as Sylas; the hero list titles her 虚空遁地兽 (the Void Burrower).
#:           Taken from the official hero list, not yet seen on a strip.
CN_NAME_OVERRIDES = {
    "慧": "Hwei",
    "塔莉娅": "Taliyah",
    "塞拉斯": "Sylas",
    "解脱者塞拉斯": "Sylas",
    "雷克塞": "Rek'Sai",
    "虚空遁地兽雷克塞": "Rek'Sai",
}


@functools.lru_cache(maxsize=1)
def cn_champion_names() -> dict[str, str]:
    """Chinese champion name -> our English name, from data already on disk."""
    path = Path(__file__).resolve().parent.parent / "data" / "cn_winrates.json"
    names = dict(CN_NAME_OVERRIDES)
    if not path.exists():
        return names
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 -- a malformed file must not kill a run
        return names
    for champion in data.get("champions", []):
        if champion.get("cnName"):
            names.setdefault(champion["cnName"], champion["name"])
    return names


#: Below this length a one-character substitution is not a typo, it is a
#: different champion. MEASURED on the 141-name map: every one-character
#: name (烬 易 洛 慎 蔚 霞 劫) is one substitution from every other, and at
#: two characters there are 25 confusable pairs -- 布隆/泰隆, 艾克/艾希,
#: 凯尔/纳尔/梅尔/芮尔. At three or more there are two such pairs and both
#: are caught by the uniqueness rule below.
_CN_FUZZY_MIN_LEN = 3


def match_cn_name(text: str, names: dict[str, str]) -> str | None:
    """English champion for a CN name the OCR produced, or None.

    Three rules, each requiring the answer to be UNIQUE, tried in order of
    how much they assume:

      exact         what the map says, always preferred.
      unique prefix the OCR dropped trailing characters -- 尼 for 尼菈,
                    which is Nilah every time because no other champion's
                    name starts that way. 卡 is rejected: seven do.
      unique 1-sub  one character came back wrong -- 塔莉址 and 塔莉娅 for
                    塔莉垭. Only at three characters or more, and only when
                    exactly one name is that close.

    A tie is never broken, because the cost of the two outcomes is not
    symmetric: no match loses one row, a wrong match files a champion's
    numbers under another champion's name.
    """
    text = (text or "").strip()
    if not text:
        return None
    if text in names:
        return names[text]

    starts = {english for cn, english in names.items() if cn.startswith(text)}
    if len(starts) == 1:
        return next(iter(starts))

    if len(text) >= _CN_FUZZY_MIN_LEN:
        close = {english for cn, english in names.items()
                 if len(cn) == len(text)
                 and sum(a != b for a, b in zip(cn, text)) == 1}
        if len(close) == 1:
            return next(iter(close))
    return None


def looks_like_cn_strip(words) -> bool:
    """Does this strip carry the Chinese field labels?"""
    blob = "".join((w.text or "") for w in words)
    return any(tag in blob for group in CN_STRIP_LABELS.values() for tag in group)


#: The name row of a tile, as fractions of strip height. TIGHT on purpose.
#: With detection off the recognizer treats the whole crop as one text line
#: and squeezes it to its own 48px working height, so a generous crop makes
#: the glyph SMALLER, not safer: a 248x70 band read nothing where a 130x48
#: band around the same character read it at every scale tried.
_CN_TILE_NAME_Y = (0.07, 0.31)
#: Half-width of that band as a fraction of the tile pitch. 0.24 of a 276px
#: pitch is ~66px either side of centre, which holds a four-character name
#: without reaching into the neighbouring tile.
_CN_TILE_NAME_HALF = 0.24
#: Upscale before recognition. Barely matters once detection is off, since
#: the recognizer rescales to its own height anyway; 2x keeps the
#: interpolation kind to a small glyph without making the line long.
_CN_TILE_RETRY_SCALE = 2


def _retry_cn_tile_name(crop: np.ndarray, column, columns, names,
                        target_cn: str | None = None) -> str | None:
    """Read the name of one tile again, with the recognizer alone.

    `target_cn` is the champion whose board this strip came from. It buys a
    rule the general matcher cannot have: a one-character difference is
    accepted when the candidate is THAT champion, even at one character
    long. match_cn_name refuses that globally and must -- every one-glyph
    name is one substitution from every other, so against 143 names it is a
    coin toss. Against ONE name it is a confirmation: the recognizer reads
    Jhin's 烬 as 炬, and the only question is whether this tile is the Jhin
    we came here for or something else entirely.
    """
    xs = [w.x for w in column]
    if not xs:
        return None
    centre = sum(xs) / len(xs)
    # Tile width from the gaps between neighbouring columns, so this needs
    # no constant of its own and survives a different tile count.
    centres = sorted(sum(w.x for w in c) / len(c) for c in columns if c)
    gaps = [b - a for a, b in zip(centres, centres[1:]) if b > a]
    pitch = sorted(gaps)[len(gaps) // 2] if gaps else crop.shape[1] / 6
    half = max(40, int(pitch * _CN_TILE_NAME_HALF))
    x0 = max(0, int(centre - half))
    x1 = min(crop.shape[1], int(centre + half))
    y0 = max(0, int(crop.shape[0] * _CN_TILE_NAME_Y[0]))
    y1 = max(y0 + 1, int(crop.shape[0] * _CN_TILE_NAME_Y[1]))
    band = crop[y0:y1, x0:x1]
    if band.size == 0:
        return None
    bigger = cv2.resize(band, None, fx=_CN_TILE_RETRY_SCALE, fy=_CN_TILE_RETRY_SCALE,
                        interpolation=cv2.INTER_CUBIC)
    text, _score = _rapidocr_line(bigger)
    if not text:
        return None

    matched = match_cn_name(text, names)
    if matched is not None:
        return matched
    if target_cn and len(text) == len(target_cn) and text != target_cn:
        if sum(a != b for a, b in zip(text, target_cn)) == 1:
            return names.get(target_cn)
    return None


def read_cn_strip(image: np.ndarray, region: tuple[int, int, int, int],
                  target: str | None = None,
                  ) -> dict[str, tuple[float | None, int | None, int | None]]:
    """English champion name -> (winrate, score, games) for every CN tile.

    Tiles are grouped by x, because the four lines of one tile share a column
    and neighbouring tiles are far apart. A tile clipped at the edge of the
    strip simply yields None for whatever it lost.
    """
    x, y, w, h = region
    crop = image[y:y + h, x:x + w]
    if crop.size == 0:
        return {}
    try:
        _text, _score, words = _run_paddle(crop)
    except Exception:  # noqa: BLE001 -- no backend: caller falls back
        return {}

    names = cn_champion_names()
    # The CN spelling of the champion this strip belongs to, for the retry.
    target_cn = None
    if target:
        wanted = target.strip().lower()
        target_cn = next((cn for cn, english in names.items()
                          if english.lower() == wanted), None)
    columns: list[list] = []
    for word in sorted(words, key=lambda z: z.x):
        if columns and abs(word.x - columns[-1][0].x) <= _CN_TILE_X_TOLERANCE:
            columns[-1].append(word)
        else:
            columns.append([word])

    out: dict[str, tuple[float | None, int | None, int | None]] = {}
    for column in columns:
        champion = None
        fields: dict[str, float] = {}
        for word in column:
            text = (word.text or "").strip()
            if not text:
                continue
            if champion is None:
                matched = match_cn_name(text, names)
                if matched is not None:
                    champion = matched
                    continue
            for field, tags in CN_STRIP_LABELS.items():
                if any(text.startswith(tag) for tag in tags):
                    m = _CN_NUMBER.search(text)
                    if m:
                        fields[field] = float(m.group(1).replace(",", "."))
                    break
        if champion is None and fields:
            # Numbers but no name. A one-glyph name is the known cause --
            # 烬 (Jhin) never comes back from the detector at any working
            # size, 384 through 1280 -- and the tile is otherwise perfectly
            # readable, so rather than lose the row, look again at just the
            # name and give the recognizer something bigger to work with.
            champion = _retry_cn_tile_name(crop, column, columns, names,
                                           target_cn=target_cn)
        if champion is None:
            continue
        wr = fields.get("winrate")
        out[champion] = (
            wr if wr is None or 0 <= wr <= 100 else None,
            int(fields["score"]) if "score" in fields else None,
            int(fields["games"]) if "games" in fields else None,
        )
    return out


#: The CN profile panel, as a fraction of frame width/height. Generous: this
#: is a search window, not a crop that has to land on the name.
CN_PROFILE_PANEL = (0.050, 0.000, 0.270, 0.360)
#: Furniture on that panel that is never the player's name. 个人资料 is the
#: "Personal Profile" heading; 编号 prefixes the numeric account id, which is
#: what the EU/NA name box lands on -- it sits one line BELOW the name, which
#: is why CN rows came out as "编号：2011716603" instead of a name.
CN_PROFILE_HEADING = ("个人资料", "个人资科")
CN_PROFILE_ID_PREFIX = ("编号", "编昙", "缩号")
_EN_PROFILE_HEADING = re.compile(r"[<\s]*P?ROFILE", re.IGNORECASE)
_CN_ID_DIGITS = re.compile(r"(\d{6,})")


def read_cn_profile(image: np.ndarray) -> tuple[str | None, str | None]:
    """(display name, account id) from a CN profile frame.

    FINDS the name instead of assuming an offset, for the same reason
    read_cn_row_name does: the EU/NA box is calibrated one line low here and
    returns the account id with no sign that it is not a name.

    The id is worth keeping. CN has no Riot tag, and 编号 is the stable
    per-account number, so it fills the tag slot and gives these rows
    something to be matched on besides a decorated display name.
    """
    h, w = image.shape[:2]
    x0, y0, x1, y1 = CN_PROFILE_PANEL
    panel = image[round(y0 * h):round(y1 * h), round(x0 * w):round(x1 * w)]
    if panel.size == 0:
        return None, None
    try:
        _text, _score, words = _run_paddle(panel)
    except Exception:  # noqa: BLE001 -- no backend: caller falls back
        return None, None

    name, account = None, None
    for word in sorted(words, key=lambda z: z.y):
        text = (word.text or "").strip()
        if not text:
            continue
        if any(text.startswith(t) for t in CN_PROFILE_ID_PREFIX):
            m = _CN_ID_DIGITS.search(text)
            if m:
                account = m.group(1)
            continue
        if any(t in text for t in CN_PROFILE_HEADING):
            continue
        # The EU/NA panel's own heading. Without this check the probe in
        # extract_frames took "PROFILE" for a CN name, classed every EU/NA
        # session from 2026-10-11 on as CN, and wrote "PROFILE" as all 30
        # player names. An English heading means this is not a CN panel.
        if _EN_PROFILE_HEADING.fullmatch(text):
            return None, None
        if name is None:
            name = text
    return name, account
