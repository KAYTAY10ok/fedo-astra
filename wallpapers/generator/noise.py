"""Seeded gradient noise on numpy arrays."""
import numpy as np

F = np.float32


class Noise:
    """2D Perlin noise. Every octave walks through its own rotated copy of the lattice."""

    def __init__(self, seed):
        rng = np.random.default_rng(seed)
        order = rng.permutation(256)
        self.perm = np.concatenate([order, order]).astype(np.int32)
        angles = rng.random(256) * 2 * np.pi
        self.gx = np.cos(angles).astype(F)
        self.gy = np.sin(angles).astype(F)

    def gradient(self, x, y, period=(256, 256)):
        """Gradient noise, roughly in [-0.7, 0.7]; repeats every `period` lattice cells (<= 256)."""
        x, y = np.asarray(x, F), np.asarray(y, F)
        x, y = np.broadcast_arrays(x, y)
        i, j = np.floor(x), np.floor(y)
        fx, fy = x - i, y - j
        i, j = i.astype(np.int32), j.astype(np.int32)
        i0, i1 = i % period[0], (i + 1) % period[0]
        j0, j1 = j % period[1], (j + 1) % period[1]
        p, gx, gy = self.perm, self.gx, self.gy
        a, b = p[i0], p[i1]
        u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
        v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)

        def corner(h, dx, dy):
            return gx[h] * dx + gy[h] * dy

        n00 = corner(p[a + j0], fx, fy)
        n10 = corner(p[b + j0], fx - 1, fy)
        n01 = corner(p[a + j1], fx, fy - 1)
        n11 = corner(p[b + j1], fx - 1, fy - 1)
        top = n00 + u * (n10 - n00)
        return top + v * (n01 + u * (n11 - n01) - top)

    def fbm(self, x, y, octaves, gain=0.5):
        x, y = np.asarray(x, F), np.asarray(y, F)
        total, amp = 0.0, 1.0
        for _ in range(octaves):
            total = total + F(amp) * self.gradient(x, y)
            x, y = 1.6 * x + 1.2 * y + F(17.3), -1.2 * x + 1.6 * y + F(9.1)
            amp *= gain
        return total

    def ridged(self, x, y, octaves, gain=0.5):
        """Sharp-crested noise in about [0, 1]."""
        x, y = np.asarray(x, F), np.asarray(y, F)
        total, amp, weight, norm = 0.0, 1.0, 1.0, 0.0
        for _ in range(octaves):
            r = np.clip(1 - np.abs(self.gradient(x, y)) * F(1.9), 0, 1)
            r = r * r
            total = total + F(amp) * r * weight
            weight = np.clip(r * F(1.4), 0, 1)
            norm += amp
            x, y = 1.6 * x - 1.2 * y + F(3.1), 1.2 * x + 1.6 * y + F(7.7)
            amp *= gain
        return total / F(norm)


def smoothstep(lo, hi, x):
    t = np.clip((x - lo) / (hi - lo), 0, 1)
    return t * t * (3 - 2 * t)
