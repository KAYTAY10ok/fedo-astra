"""Seeded gradient and value noise in pure Python."""
import math
import random


class Noise:
    """2D lattice noise. Every octave walks through its own rotated copy of the lattice."""

    def __init__(self, seed):
        rng = random.Random(seed)
        order = list(range(256))
        rng.shuffle(order)
        self.perm = order + order
        angles = [rng.random() * math.tau for _ in range(256)]
        self.gx = [math.cos(a) for a in angles]
        self.gy = [math.sin(a) for a in angles]
        self.val = [rng.uniform(-1.0, 1.0) for _ in range(256)]

    def gradient(self, x, y):
        """Perlin gradient noise, roughly in [-0.7, 0.7]."""
        p, gx, gy = self.perm, self.gx, self.gy
        i, j = math.floor(x), math.floor(y)
        fx, fy = x - i, y - j
        i &= 255
        j &= 255
        a, b = p[i] + j, p[i + 1] + j
        h00, h10, h01, h11 = p[a], p[b], p[a + 1], p[b + 1]
        u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
        v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
        n00 = gx[h00] * fx + gy[h00] * fy
        n10 = gx[h10] * (fx - 1) + gy[h10] * fy
        n01 = gx[h01] * fx + gy[h01] * (fy - 1)
        n11 = gx[h11] * (fx - 1) + gy[h11] * (fy - 1)
        top = n00 + u * (n10 - n00)
        return top + v * (n01 + u * (n11 - n01) - top)

    def fbm(self, x, y, octaves, gain=0.5):
        total, amp = 0.0, 1.0
        for _ in range(octaves):
            total += amp * self.gradient(x, y)
            x, y = 1.6 * x + 1.2 * y + 17.3, -1.2 * x + 1.6 * y + 9.1
            amp *= gain
        return total

    def eroded(self, x, y, octaves):
        """Value-noise fBm whose octaves are damped by the accumulated slope.

        Steep ground receives less detail, which leaves sharp crests above smooth scree: the
        look of eroded mountains without simulating water.
        """
        p, val = self.perm, self.val
        total, amp, dx, dy = 0.0, 1.0, 0.0, 0.0
        for _ in range(octaves):
            i, j = math.floor(x), math.floor(y)
            fx, fy = x - i, y - j
            i &= 255
            j &= 255
            pa, pb = p[i] + j, p[i + 1] + j
            a, b, c, d = val[p[pa]], val[p[pb]], val[p[pa + 1]], val[p[pb + 1]]
            u = fx * fx * fx * (fx * (fx * 6 - 15) + 10)
            v = fy * fy * fy * (fy * (fy * 6 - 15) + 10)
            du = 30 * fx * fx * (fx * (fx - 2) + 1)
            dv = 30 * fy * fy * (fy * (fy - 2) + 1)
            k = a - b - c + d
            dx += du * ((b - a) + k * v)
            dy += dv * ((c - a) + k * u)
            total += amp * (a + (b - a) * u + (c - a) * v + k * u * v) / (1 + dx * dx + dy * dy)
            amp *= 0.5
            x, y = 1.6 * x - 1.2 * y + 5.7, 1.2 * x + 1.6 * y + 2.3
        return total


def smoothstep(lo, hi, x):
    t = (x - lo) / (hi - lo)
    if t <= 0:
        return 0.0
    if t >= 1:
        return 1.0
    return t * t * (3 - 2 * t)
