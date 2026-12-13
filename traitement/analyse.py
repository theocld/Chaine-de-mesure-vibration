# Analyse d'une salve : cadence réelle, spectre, pics principaux, valeur efficace
# Utilisation : python analyse.py ventilo.csv [axe]   (axe = ax, ay ou az ; ay par défaut)
#
# Le plus grand pic n'est pas forcément la rotation : sur Z en vitesse 3, le pic
# de passage des pales (3x) dépasse le pic de rotation (1x). Le script prend donc
# comme rotation probable le pic fort (au moins 25 % du plus grand) de plus basse
# fréquence, et exprime chaque pic en multiple de cette rotation.
#
# Fréquence et amplitude de chaque pic sont affinées entre deux points du spectre
# (interpolation sur trois points). Sans cela, la fenêtre de Hann sous-estime
# l'amplitude jusqu'à 15 % quand la vraie fréquence tombe entre deux points.

import sys

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

NB_PICS = 5      # nombre de pics affichés
F_MIN = 5.0      # Hz : en dessous, on ignore (dérive lente du capteur)
SEUIL_ROT = 0.25 # part du plus grand pic pour être candidat à la rotation
SEUIL_BRUIT = 20 # un pic doit dépasser 20 fois le niveau médian du spectre (le bruit)


def pics(freqs, spectre):
    # maxima locaux au-dessus de F_MIN, du plus grand au plus petit
    i = np.arange(1, len(spectre) - 1)
    i = i[(spectre[i] >= spectre[i - 1]) & (spectre[i] >= spectre[i + 1]) & (freqs[i] > F_MIN)]
    return i[np.argsort(spectre[i])[::-1]][:NB_PICS]


def affiner(freqs, spectre, k):
    # interpolation parabolique sur le logarithme des trois points autour du pic
    y0, y1, y2 = np.log(spectre[k - 1:k + 2])
    d = 0.5 * (y0 - y2) / (y0 - 2 * y1 + y2)  # décalage en fraction de point
    gain = np.sinc(d) / (1 - d ** 2)           # réponse de la fenêtre de Hann à ce décalage
    return freqs[k] + d * freqs[1], spectre[k] / gain


def main():
    fichier = sys.argv[1]
    axe = sys.argv[2] if len(sys.argv) > 2 else "ay"
    df = pd.read_csv(fichier)

    dt = np.diff(df["t_us"])
    fs = 1e6 / dt.mean()
    print("Fréquence réelle : {:.1f} Hz ; gigue : {:.1f} µs".format(fs, dt.std()))

    a = df[axe + "_g"].to_numpy()
    a = a - a.mean()  # retire la gravité et le décalage de zéro
    fenetre = np.hanning(len(a))
    spectre = np.abs(np.fft.rfft(a * fenetre)) * 2 / fenetre.sum()
    freqs = np.fft.rfftfreq(len(a), 1 / fs)

    liste = pics(freqs, spectre)
    bruit = np.median(spectre[freqs > F_MIN])
    print("Niveau de bruit du spectre : {:.2f} mg".format(bruit * 1000))
    if spectre[liste[0]] < SEUIL_BRUIT * bruit:
        print("Aucun pic ne sort du bruit : pas de rotation détectée (machine à l'arrêt ?)")
        print("Plus grand pic : {:.2f} Hz, {:.2f} mg, soit {:.0f} fois le bruit".format(
            freqs[liste[0]], spectre[liste[0]] * 1000, spectre[liste[0]] / bruit))
        print("Valeur efficace : {:.4f} g ; résolution du spectre : {:.3f} Hz".format(
            a.std(), freqs[1]))
        return
    forts = [k for k in liste if spectre[k] >= SEUIL_ROT * spectre[liste[0]]]
    rot = min(forts, key=lambda k: freqs[k])
    f_rot, _ = affiner(freqs, spectre, rot)
    print("Axe {} ; rotation probable : {:.2f} Hz, soit {:.0f} tr/min".format(
        axe, f_rot, f_rot * 60))
    print("Pics principaux :")
    for k in liste:
        f_pic, a_pic = affiner(freqs, spectre, k)
        print("  {:7.2f} Hz  {:6.1f} mg  = {:.2f} x rotation".format(
            f_pic, a_pic * 1000, f_pic / f_rot))
    print("Valeur efficace : {:.4f} g ; résolution du spectre : {:.3f} Hz".format(
        a.std(), freqs[1]))

    plt.figure(figsize=(9, 4))
    plt.plot(freqs, spectre * 1000)
    plt.xlabel("Fréquence (Hz)")
    plt.ylabel("Amplitude crête (mg)")
    plt.title("Spectre de {} ({})".format(fichier, axe))
    plt.tight_layout()
    plt.savefig(fichier.rsplit(".", 1)[0] + "_" + axe + "_spectre.png", dpi=150)
    plt.show()


if __name__ == "__main__":
    main()
