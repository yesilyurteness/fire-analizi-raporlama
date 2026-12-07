"""analiz.grafikler modülünün testleri: sınır dışı noktaların ayrılması."""

import pandas as pd

from analiz.grafikler import sinir_disi_noktalari


def test_ust_ve_alt_sinir_disi_ayrilir():
    # Sınırlar %2 – %8. 1. nokta üstte, 3. nokta altta; 0 ve 2 içeride.
    tablo = pd.DataFrame({
        "kusur_fire_orani": [0.05, 0.09, 0.05, 0.01],
        "alt_sinir": 0.02,
        "ust_sinir": 0.08,
        "sinir_disi": [False, True, False, True],
    })

    assert sinir_disi_noktalari(tablo) == ([1], [3])


def test_sinir_disi_yoksa_iki_liste_bos():
    tablo = pd.DataFrame({"kusur_fire_orani": [0.05], "alt_sinir": 0.02, "ust_sinir": 0.08,
                          "sinir_disi": [False]})

    assert sinir_disi_noktalari(tablo) == ([], [])
