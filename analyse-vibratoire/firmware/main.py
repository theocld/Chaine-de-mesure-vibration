# Banc d'analyse vibratoire - programme de l'ESP32 (MicroPython)
# Accéléromètre MPU6050 (module Joy-IT SEN-MPU6050) en I2C : SCL = GPIO22, SDA = GPIO21
# À chaque connexion du PC sur le port 5000 : une salve de N points, puis envoi.

import gc
import network
import socket
import time
from array import array
from machine import I2C, Pin

from config_wifi import SSID, MOT_DE_PASSE  # fichier séparé, jamais publié

FS = 500        # fréquence d'échantillonnage en Hz
N = 2048        # points par salve, soit 4,1 s à 500 Hz
FILTRE = 0x01   # filtre passe-bas interne : 0x01 = 184 Hz, 0x00 = 260 Hz
ETENDUE = 0x00  # 0x00 = ±2 g (16384 points/g), 0x08 = ±4 g (8192 points/g)

ADR = 0x68
i2c = None


def init_capteur():
    # 100 kHz : plus tolérant aux fils longs et aux parasites du moteur que 400 kHz,
    # et une lecture (environ 1 ms) tient toujours dans la période de 2 ms
    global i2c
    i2c = I2C(0, scl=Pin(22), sda=Pin(21), freq=100000)
    i2c.writeto_mem(ADR, 0x6B, b"\x01")           # sortie de veille
    i2c.writeto_mem(ADR, 0x1A, bytes([FILTRE]))   # filtre passe-bas interne
    i2c.writeto_mem(ADR, 0x1C, bytes([ETENDUE]))  # étendue de mesure


init_capteur()

t_us = array("I", [0] * N)
ax = array("h", [0] * N)
ay = array("h", [0] * N)
az = array("h", [0] * N)
tampon = bytearray(6)


def signe(haut, bas):
    v = (haut << 8) | bas
    return v - 65536 if v > 32767 else v


def lire():
    # Lecture avec 3 essais : un raté I2C ne plante plus le programme
    for _ in range(3):
        try:
            i2c.readfrom_mem_into(ADR, 0x3B, tampon)
            return True
        except OSError:
            try:
                init_capteur()
            except OSError:
                pass
    return False


def salve():
    gc.collect()  # évite une pause mémoire pendant la salve
    periode = 1000000 // FS
    erreurs = 0
    debut = time.ticks_us()
    for i in range(N):
        cible = time.ticks_add(debut, i * periode)
        while time.ticks_diff(cible, time.ticks_us()) > 0:
            pass
        ok = lire()
        t_us[i] = time.ticks_diff(time.ticks_us(), debut)
        if ok:
            ax[i] = signe(tampon[0], tampon[1])
            ay[i] = signe(tampon[2], tampon[3])
            az[i] = signe(tampon[4], tampon[5])
        else:  # point perdu : on recopie le précédent et on le compte
            erreurs += 1
            j = i - 1 if i else 0
            ax[i], ay[i], az[i] = ax[j], ay[j], az[j]
    return erreurs


wlan = network.WLAN(network.STA_IF)
wlan.active(True)
wlan.connect(SSID, MOT_DE_PASSE)
while not wlan.isconnected():
    time.sleep(0.5)
print("Adresse IP :", wlan.ifconfig()[0])

serveur = socket.socket()
serveur.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
serveur.bind(("", 5000))
serveur.listen(1)

while True:
    client, _ = serveur.accept()  # le PC se connecte : on mesure, puis on envoie
    try:
        erreurs = salve()
        for i in range(N):
            client.sendall("{},{},{},{}\n".format(t_us[i], ax[i], ay[i], az[i]).encode())
        client.sendall("# points perdus : {}\n".format(erreurs).encode())
        print("Salve envoyée, points perdus :", erreurs)
    except Exception as e:  # quoi qu'il arrive, on prévient le PC et on reste en écoute
        print("Erreur :", repr(e))
        try:
            client.sendall("# ERREUR ESP32 : {}\n".format(repr(e)).encode())
        except Exception:
            pass
    finally:
        client.close()
