# Capture d'une salve envoyée par l'ESP32
# Utilisation : python capture.py 192.168.1.14 donnees/mesure.csv
#
# Colonnes du fichier :
#   t_us              temps depuis le début de la salve, en microsecondes (gardé tel quel
#                     pour mesurer la gigue d'échantillonnage)
#   ax, ay, az        valeurs brutes du capteur (données d'origine)
#   ax_g, ay_g, az_g  accélérations en g, avec la sensibilité nominale

import socket
import sys

SENSIBILITE = 16384  # points par g à ±2 g ; 8192 si l'ESP32 est réglé à ±4 g


def main():
    ip, fichier = sys.argv[1], sys.argv[2]
    donnees = bytearray()
    print("Salve en cours, environ 4 s...")
    with socket.create_connection((ip, 5000), timeout=30) as s:
        while True:
            bloc = s.recv(4096)
            if not bloc:
                break
            donnees.extend(bloc)

    n = 0
    with open(fichier, "w") as f:
        f.write("t_us,ax,ay,az,ax_g,ay_g,az_g\n")
        for ligne in donnees.decode().splitlines():
            if ligne.startswith("#"):  # message de l'ESP32 (points perdus, erreur)
                print(ligne[1:].strip())
                continue
            try:
                t, x, y, z = (int(v) for v in ligne.split(","))
            except ValueError:
                continue
            f.write("{},{},{},{},{:.5f},{:.5f},{:.5f}\n".format(
                t, x, y, z, x / SENSIBILITE, y / SENSIBILITE, z / SENSIBILITE))
            n += 1
    print(n, "points enregistrés dans", fichier)
    if n == 0:
        print("Aucun point reçu : regarde le message de l'ESP32 ci-dessus.")


if __name__ == "__main__":
    main()
