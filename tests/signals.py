"""Synthetic envelope curves for the sync tests: stand-ins for decoded Tracks, built directly with numpy.

A Track reduces audio to curves at ENV_HZ points per second; these helpers build such curves from smoothed
noise ("sound") so a test can say exactly what the new and the original audio share and what they don't.
"""
import types

import numpy as np

from remuxy.core.constants import ENV_HZ


def sound(rng, seconds, smooth=0.05):
    """Loudness curve of `seconds` of random sound, smoothed over `smooth` s (events, not white noise)."""
    n = int(seconds * ENV_HZ)
    k = max(int(smooth * ENV_HZ), 1)
    return np.convolve(rng.standard_normal(n + k), np.ones(k) / k, mode="valid")[:n]


def repeated(rng, seconds, period):
    """Music that repeats the same phrase every `period` s (an ostinato, a beat)."""
    phrase = sound(rng, period)
    return np.tile(phrase, int(np.ceil(seconds / period)))[: int(seconds * ENV_HZ)]


def shift(x, seconds):
    """x delayed by `seconds` (negative = advanced), zero-filled."""
    n = round(seconds * ENV_HZ)
    out = np.zeros_like(x)
    if n >= 0:
        out[n:] = x[: len(x) - n]
    else:
        out[:n] = x[-n:]
    return out


def track(loudness):
    """Track-like object (env, on, dur, feats) from a loudness curve, post-processed like Track."""
    e = np.asarray(loudness, dtype=np.float64)
    on = np.maximum(np.diff(e, prepend=e[:1]), 0.0)
    w = 2 * ENV_HZ  # 2 s moving average removed, as Track does
    c = np.cumsum(np.insert(e, 0, 0.0))
    m = (c[w:] - c[:-w]) / w
    env = e - np.concatenate([np.full(w // 2, m[0]), m, np.full(len(e) - len(m) - w // 2, m[-1])])
    t = types.SimpleNamespace(env=env, on=on, dur=len(e) / ENV_HZ, no_center=False)
    t.feats = lambda: (t.env, t.on)
    return t
