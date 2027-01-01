"""Readiness limits and public one-variable perturbations. All bounds inclusive."""

from .fixtures import SPECS

# key -> (minimum, maximum)
LIMITS = {
    1: {
        "gain_dB": (10.25, None),
        "bw_MHz": (390, None),
        "cm_mV": (605, 787),
        "iq_uA": (None, 109),
        "size": (None, 61),
    },
    2: {
        "gain_dB": (19, None),
        "ugb_MHz": (742, None),
        "pm_deg": (69, None),
        "iq_uA": (None, 216),
        "size": (None, 114),
    },
    3: {
        "err_nA": (None, 1570),
        "span_nA": (None, 2000),
        "bias_mV": (400, 606),
        "ref_uA": (None, 21),
        "size": (None, 950),
    },
    4: {
        "ready": (532, None),
        "loaded": (902, None),
        "peak_uA": (None, 2350),
        "size": (None, 51),
    },
    5: {
        "hit": (763, None),
        "miss": (None, 290),
        "restore": (790, None),
        "iq_uA": (None, 393),
        "size": (None, 70),
    },
    6: {
        "up": (670, None),
        "down": (780, None),
        "energy_fJ": (None, 80),
        "size": (None, 125),
        "ratio": (None, 74),
    },
    7: {
        "fall_ps": (None, 3.5),
        "rise_ps": (None, 4.2),
        "delay_ps": (None, 72),
        "size": (None, 92),
    },
    8: {"noise_mV": (None, 132), "eye": (695, None), "size": (None, 109)},
    9: {
        "low": (None, 555),
        "mid": (None, 495),
        "high": (None, 355),
        "size": (None, 149),
    },
}
CALIBRATION = {
    1: ([13, 32, 85], [23, 39, 116]),
    2: ([15, 27, 24, 7, 24], [22, 33, 35, 4, 46]),
    3: ([10, 20, 15, 18], [11, 22, 6, 20]),
    4: ([18, 27, 9, 9], [25, 34, 4, 14]),
    5: ([16, 7, 16, 15], [22, 10, 23, 22]),
    6: ([12, 27, 14, 71], [7, 39, 8, 78]),
    7: ([11, 16, 20, 30, 5], [8, 12, 25, 37, 9]),
    8: ([13, 20, 8, 3], [23, 29, 10, 5]),
    9: ([30, 41, 34, 23], [39, 58, 48, 41]),
}


def trials(i):
    keys = list(SPECS[i].sizes)
    first, change = CALIBRATION[i]
    base = dict(zip(keys, first, strict=True))
    return [base] + [{**base, k: v} for k, v in zip(keys, change, strict=True)]


def worst(i, measurements):
    for key, (lo, hi) in LIMITS[i].items():
        for bound, sign, fn in [(lo, ">=", min), (hi, "<=", max)]:
            if bound is None:
                continue
            corner = fn(measurements, key=lambda c: measurements[c][key])
            value = measurements[corner][key]
            ok = value >= bound if sign == ">=" else value <= bound
            yield (key, sign, bound, corner, value, ok)
