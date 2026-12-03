"""--verify (verify_sync) on synthetic audio curves: the two false alarms it used to raise, and the real errors
it must keep catching."""
import types

import numpy as np
import pytest
from signals import repeated, shift, sound, track

from remuxy.core import verify

DUR = 1500  # seconds of "movie": 12 windows of 120 s, as with the default --points/--window


def run_verify(monkeypatch, capsys, new, orig, offset=0.0):
    """Runs verify_sync with the new track #0 and the original #1 of a fake output. Returns (exit code, log)."""
    monkeypatch.setattr(verify, "get_track", lambda chk, i: new if i == 0 else orig)
    args = types.SimpleNamespace(ref_audio=0, offset=offset, points=12, window=120, min_score=0.03)
    rc = verify.verify_sync(args, None, 0, [1])
    return rc, capsys.readouterr().out


def test_repeated_music_does_not_give_a_false_peak(monkeypatch, capsys):
    # Example Movie 1: a score built on a phrase that repeats every 2.7 s, and dialogue that differs between the
    # dub and the original. The audio is in sync, but each window has near-equal peaks at -2.7, 0 and +2.7 s and
    # the dialogue noise decides which one is the highest: the old verify took the highest and reported
    # "median error -2700 ms" with ALERT.
    rng = np.random.default_rng(4)
    music = repeated(rng, DUR, 2.7)
    new, orig = track(music + sound(rng, DUR)), track(music + sound(rng, DUR))
    rc, out = run_verify(monkeypatch, capsys, new, orig)
    assert "ALERT" not in out
    assert "median error +0 ms" in out or "median error -0 ms" in out
    assert rc == 0


def test_low_correlation_windows_are_inconclusive_not_an_alert(monkeypatch, capsys):
    # Example Movie 2 (anime, 2.0): dub and original share only a faint music bed; every window correlates at
    # ~0.1 and its peak wanders tens of ms around the right place. The old verify voted with that noise and
    # reported ALERT (max 45-60 ms) on audio that is in sync.
    rng = np.random.default_rng(0)
    bed = sound(rng, DUR, 0.6)
    new, orig = track(2.0 * bed + sound(rng, DUR)), track(2.0 * bed + sound(rng, DUR))
    rc, out = run_verify(monkeypatch, capsys, new, orig)
    assert "ALERT" not in out
    assert "inconclusive" in out
    assert rc == 0


def test_in_sync_is_ok(monkeypatch, capsys):
    rng = np.random.default_rng(1)
    shared = sound(rng, DUR)
    new, orig = track(shared + 0.5 * sound(rng, DUR)), track(shared + 0.5 * sound(rng, DUR))
    rc, out = run_verify(monkeypatch, capsys, new, orig)
    assert "OK" in out and rc == 0


@pytest.mark.parametrize("late", [0.3, 3.0, -1.5])
def test_a_real_desync_still_alerts(monkeypatch, capsys, late):
    # Preferring the peak near the expected alignment must not hide a real error: with no repetition there is
    # no peak there at all, so the true one (even seconds away) still wins.
    rng = np.random.default_rng(2)
    shared = sound(rng, DUR)
    new = track(shift(shared, late) + 0.5 * sound(rng, DUR))
    orig = track(shared + 0.5 * sound(rng, DUR))
    rc, out = run_verify(monkeypatch, capsys, new, orig)
    assert f"median error {-late * 1000:+.0f} ms" in out
    assert "ALERT" in out and rc == 2


def test_intentional_offset_is_not_an_alert(monkeypatch, capsys):
    rng = np.random.default_rng(3)
    shared = sound(rng, DUR)
    new, orig = track(shift(shared, 0.2) + 0.5 * sound(rng, DUR)), track(shared + 0.5 * sound(rng, DUR))
    rc, out = run_verify(monkeypatch, capsys, new, orig, offset=0.2)
    assert "intentional" in out and rc == 0


def test_pick_peak_prefers_the_near_peak_only_when_it_is_comparable():
    from remuxy.core.correlation import pick_peak
    tot = np.zeros(101)
    tot[[20, 50, 75]] = [1.0, 0.8, 0.9]           # repetition: three comparable peaks, the expected one at 50
    assert pick_peak(tot, 50, None) == 20          # plain argmax: the highest
    assert pick_peak(tot, 50, 0.7) == 50           # comparable peak at the expected place wins
    tot[50] = 0.3                                  # a weak bump where it was expected: not a real match
    assert pick_peak(tot, 50, 0.7) == 75           # nearest of the strong peaks
