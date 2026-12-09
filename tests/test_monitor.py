import numpy as np

from vel.evals.monitor import Cusum


def test_sustained_loss_alarms_and_noise_rarely_does():
    c = Cusum(0.5, 5.0)
    alarms = [c.update(z)[0] for z in [0.2, -0.1, -2.0, -2.5, -2.2, -2.0]]
    assert any(alarms)
    rng = np.random.default_rng(0)
    c = Cusum(0.5, 5.0)
    false = sum(c.update(float(z))[0] for z in rng.normal(0, 1, 2000))
    assert false / 2000 < 0.01


def test_steady_learning_is_not_an_emerging_capability_but_a_jump_is():
    c = Cusum(0.5, 5.0)
    ups = [c.update(1.5 + 0.1 * np.sin(i))[1] for i in range(30)]
    assert not any(ups)
    ups = [c.update(z)[1] for z in [1.5, 1.5, 6.0, 7.0, 6.5]]
    assert any(ups)


def test_missing_values_are_ignored():
    assert Cusum(0.5, 5.0).update(float("nan")) == (False, False)
