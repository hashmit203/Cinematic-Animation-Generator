import math


def ease(t):
    return 0.5 - 0.5 * math.cos(math.pi * t)


MOTIONS = {
    "zoom_in": lambda t: (0, 0, 1.00 + 0.12 * ease(t)),
    "zoom_out": lambda t: (0, 0, 1.12 - 0.12 * ease(t)),
    "pan_left": lambda t: (-1 + 2 * ease(t), 0, 1.0),
    "pan_right": lambda t: (1 - 2 * ease(t), 0, 1.0),
    "tilt_up": lambda t: (0, 1 - 2 * ease(t), 1.0),
    "orbit": lambda t: (
        math.sin(2 * math.pi * t) * 0.9,
        math.cos(2 * math.pi * t) * 0.4 - 0.4,
        1.04,
    ),
    "dolly": lambda t: (math.sin(math.pi * t) * 0.5, 0, 1.00 + 0.10 * ease(t)),
}
