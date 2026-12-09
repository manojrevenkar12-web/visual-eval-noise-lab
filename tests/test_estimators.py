import numpy as np
import pytest

from vel.evals.estimators import Estimate, combine, mean_se, ppi_mean, wilson, z_value


def _draw(rng, n, big, truth=0.03, judge_bias=0.05, slope=0.8, noise=0.02):
    """Human differences around the truth; a judge that is biased but correlated with them."""
    latent = rng.normal(truth, 0.15, n + big)
    h = latent[:n] + rng.normal(0, 0.10, n)
    j = judge_bias + slope * latent + rng.normal(0, noise, n + big)
    return h, j[:n], j[n:]


def test_ppi_is_unbiased_when_the_judge_is_biased():
    rng = np.random.default_rng(0)
    ests = [ppi_mean(*_draw(rng, 80, 2000)).est for _ in range(400)]
    assert abs(np.mean(ests) - 0.03) < 0.004, "PPI must not inherit the judge's bias"
    naive = [_draw(rng, 80, 2000)[2].mean() for _ in range(50)]
    assert np.mean(naive) > 0.06, "the judge alone is biased in this setup"


def test_ppi_intervals_cover_and_beat_humans_alone():
    rng = np.random.default_rng(1)
    z = z_value(0.10)
    cover, widths, human_widths = [], [], []
    for _ in range(400):
        h, ja, jr = _draw(rng, 60, 2000)
        e = ppi_mean(h, ja, jr)
        lo, hi = e.interval(z)
        cover.append(lo <= 0.03 <= hi)
        widths.append(hi - lo)
        human_widths.append(2 * z * mean_se(h).se)
    assert 0.85 <= np.mean(cover) <= 0.95
    assert np.mean(widths) < 0.8 * np.mean(human_widths)


def test_ppi_ignores_a_blind_judge():
    rng = np.random.default_rng(2)
    h = rng.normal(0.02, 0.2, 60)
    e = ppi_mean(h, rng.normal(0, 0.1, 60), rng.normal(0, 0.1, 3000))
    assert abs(e.corr) < 0.35, "a blind judge earns no trust"
    assert e.se == pytest.approx(mean_se(h).se, rel=0.2)


def test_ppi_needs_some_humans():
    e = ppi_mean(np.array([0.1, 0.2]), np.array([0.1, 0.2]), np.ones(10))
    assert not np.isfinite(e.est) and e.se == float("inf")


def test_combine_and_wilson():
    c = combine([Estimate(0.1, 0.01), Estimate(-0.2, 0.02)], np.array([0.5, 0.5]))
    assert c.est == pytest.approx(-0.05) and c.se == pytest.approx(np.sqrt(0.005**2 + 0.01**2))
    lo, hi = wilson(832, 1600, z_value(0.10))
    assert lo < 0.52 < hi and hi - lo < 0.05
