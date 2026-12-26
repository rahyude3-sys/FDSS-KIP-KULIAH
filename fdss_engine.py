
import numpy as np

def triangular_mf(x, a, b, c):
    return np.maximum(
        np.minimum((x-a)/(b-a), (c-x)/(c-b)), 0
    )

def trapezoidal_mf(x, a, b, c, d):
    return np.maximum(
        np.minimum(np.minimum((x-a)/(b-a), 1), (d-x)/(d-c)), 0
    )

def kategori_fuzzy(nilai):
    if nilai >= 0.75:
        return "SANGAT LAYAK"
    elif nilai >= 0.55:
        return "LAYAK"
    elif nilai >= 0.40:
        return "DIPERTIMBANGKAN"
    return "KURANG LAYAK"
