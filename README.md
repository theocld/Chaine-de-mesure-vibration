# Analyse vibratoire d'un ventilateur par accéléromètre MEMS

Chaîne de mesure vibratoire complète, du capteur au diagnostic : un accéléromètre 3 axes MPU6050 posé sur le moteur d'un ventilateur, lu à 500 Hz par un ESP32, transmis en Wi-Fi au PC, puis analysé par transformée de Fourier.

<p align="center">
  <img src="docs/photo_banc.jpg" alt="Banc de mesure : ventilateur sur pied, module MPU6050 scotché sur le dessus du carter moteur, relié par quatre fils à un ESP32 posé sur le bureau" width="560">
</p>
<p align="center"><em>Le banc : module MPU6050 scotché sur le dessus du carter moteur, à côté du bouton d'oscillation ; ESP32 sur sa carte d'extension, posé sur le bureau et alimenté par l'USB.</em></p>

| Résultat | Valeur |
| --- | --- |
| Vitesse de rotation mesurée (vitesses 1, 2, 3) | 1122, 1189 et 1258 tr/min |
| Vibration dominante, vitesse 3 | 1× rotation sur l'axe latéral : 128 mg ± 29 mg crête (k = 2) |
| Signatures identifiées | Rotation (1×), passage des 3 pales (3×), effort magnétique du moteur (100 Hz), composante vers 200 Hz modulée par la rotation |
| Bruit du capteur, à l'arrêt | 2,9 mg efficaces ; plancher du spectre 0,11 mg |
| Acquisition | 500,1 Hz, salves de 2048 points (4,1 s), résolution 0,244 Hz, aucun point perdu |

Le projet couvre le choix des composants, le câblage, la programmation en MicroPython et Python, l'acquisition sur une machine réelle, le traitement du signal et le diagnostic. La chaîne n'est pas étalonnée : l'incertitude est évaluée à partir des caractéristiques constructeur (type B) et de la dispersion mesurée entre deux séries (type A).

## Sommaire

- [Architecture de la chaîne](#architecture-de-la-chaîne)
- [Caractéristiques des composants](#caractéristiques-des-composants)
- [Câblage et pose du capteur](#câblage-et-pose-du-capteur)
- [Logiciel](#logiciel)
- [Mesures sur le ventilateur](#mesures-sur-le-ventilateur)
- [Diagnostic](#diagnostic)
- [Reproductibilité](#reproductibilité)
- [Budget d'incertitude](#budget-dincertitude)
- [Limites et améliorations](#limites-et-améliorations)

## Architecture de la chaîne

```mermaid
flowchart LR
    A["<b>MPU6050</b><br/>Accéléromètre MEMS 3 axes<br/>±2 g, CAN 16 bits<br/>Filtre interne 184 Hz"] -- "I2C 100 kHz" --> B["<b>ESP32</b><br/>Salve de 2048 points<br/>à 500 Hz<br/>MicroPython"]
    B -- "Wi-Fi, TCP port 5000" --> C["<b>PC : capture.py</b><br/>Conversion en g<br/>Fichier CSV"]
    C --> D["<b>PC : analyse.py</b><br/>Fenêtre de Hann, FFT<br/>Pics, multiples de la rotation"]
```

L'ESP32 attend la connexion du PC. À chaque connexion, il enregistre une salve en mémoire, puis l'envoie d'un bloc : la transmission Wi-Fi ne perturbe donc pas la cadence d'échantillonnage. Tout le traitement se fait sur le PC.

## Caractéristiques des composants

La justesse de l'amplitude est fixée par la tolérance de sensibilité du capteur (±3 %). La bande utile est limitée par la cadence : 250 Hz au maximum (fréquence de Nyquist).

### Accéléromètre MPU6050

| Caractéristique | Valeur |
| --- | --- |
| Module | Joy-IT SEN-MPU6050, 25 × 20 × 7 mm |
| Puce | InvenSense MPU-6050 : accéléromètre et gyroscope MEMS, 3 axes chacun |
| Étendue utilisée | ±2 g (±4, ±8 et ±16 g possibles) |
| Convertisseur | 16 bits |
| Sensibilité | 16 384 points/g, soit 0,061 mg par point |
| Tolérance initiale de sensibilité | ±3 % |
| Dérive thermique de sensibilité | ±0,02 %/°C |
| Non-linéarité | 0,5 % |
| Sensibilité transverse | ±2 % |
| Décalage de zéro | ±50 mg sur X et Y, ±80 mg sur Z |
| Densité spectrale de bruit | 400 µg/√Hz typique |
| Filtre passe-bas interne | Programmable de 5 à 260 Hz ; ici 184 Hz, retard 2,0 ms |
| Cadence de sortie de l'accéléromètre | 1 kHz au maximum |
| Liaison | I2C, adresse 0x68 (broche AD0 au niveau bas) |

Caractéristiques déduites :

- **Marge d'étendue** : la plus grande valeur mesurée est 1,07 g sur Z, gravité comprise, soit 54 % de l'étendue de ±2 g. Aucune saturation.
- **Bruit attendu** : sur la bande du filtre, la densité de 400 µg/√Hz donne quelques mg efficaces. Le bruit mesuré à l'arrêt est de 2,8 à 3,8 mg selon l'axe.
- **Usage en vibration** : un MEMS grand public mesure jusqu'au continu, ce qui permet de lire son orientation par la gravité. En revanche, sa bande et sa résolution sont loin de celles d'un accéléromètre piézoélectrique industriel.

Sources : [fiche technique MPU-6000/MPU-6050, rév. 3.4](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Datasheet1.pdf), document « MPU-6000 and MPU-6050 Register Map and Descriptions » pour le filtre interne, [fiche technique Joy-IT SEN-MPU6050](https://joy-it.net/files/files/Produkte/SEN-MPU6050/SEN-MPU6050_Datasheet_2021-11-04.pdf).

### Carte d'acquisition

| Caractéristique | Valeur |
| --- | --- |
| Carte | ESP32 DevKit, module ESP32-WROOM-32, interface USB CH340C, sur carte d'extension à borniers |
| Firmware | MicroPython pour ESP32 |
| Liaison avec le capteur | I2C0, GPIO22 (SCL) et GPIO21 (SDA), 100 kHz |
| Liaison avec le PC | Wi-Fi 2,4 GHz, serveur TCP sur le port 5000 |
| Alimentation | USB du PC |

### Paramètres d'acquisition

| Paramètre | Valeur |
| --- | --- |
| Cadence | 500 Hz demandés ; 500,09 à 500,10 Hz mesurés |
| Gigue d'échantillonnage | 29 à 38 µs (écart-type des intervalles) ; intervalle maximal 2,51 ms |
| Taille d'une salve | 2048 points, soit 4,09 s |
| Résolution du spectre | 500,1 / 2048 = 0,244 Hz |
| Bande analysable | 0 à 250 Hz (fréquence de Nyquist) |

La lecture des 6 octets d'accélération prend environ 1 ms à 100 kHz : elle tient dans la période de 2 ms.

## Câblage et pose du capteur

Le module est relié à la carte d'extension de l'ESP32 par 4 fils femelle-femelle, sans plaque d'essai.

| Broche module | Rôle | Fil | Borne carte d'extension | GPIO |
| --- | --- | --- | --- | --- |
| VCC | Alimentation 3,3 V | Rouge | 3.3V du bloc d'alimentation | — |
| GND | Masse commune | Noir | GND du bloc I2C | — |
| SCL | Horloge I2C | Jaune | D22 du bloc I2C | GPIO22 |
| SDA | Données I2C | Bleu | D21 du bloc I2C | GPIO21 |
| XDA, XCL, AD0, INT | Bus auxiliaire, adresse, interruption | — | non connectées | — |

<p align="center">
  <img src="docs/photo_cablage.jpg" alt="Câblage : quatre fils rouge, noir, jaune et bleu entre le module MPU6050 et la carte d'extension de l'ESP32" width="480">
</p>
<p align="center"><em>Câblage : jaune et bleu sur D22 et D21 du bloc I2C, noir sur GND du même bloc, rouge sur la sortie 3,3 V.</em></p>

**Pose** : module à plat sur le dessus du carter moteur, à côté du bouton d'oscillation, composants vers le haut, fixé au ruban adhésif. Les axes du capteur sont alors :

| Axe | Direction | Rôle pour la machine |
| --- | --- | --- |
| X | Vers les pales | Axial (le long de l'arbre) |
| Y | Horizontal, perpendiculaire à l'arbre | Radial horizontal |
| Z | Vertical | Radial vertical |

<p align="center">
  <img src="docs/schema_banc.svg" alt="Schéma du banc vu de côté : PC relié à l'ESP32 par USB et Wi-Fi, ESP32 relié au module MPU6050 par quatre fils, module à plat sur le carter moteur avec les axes X vers les pales, Z vers le haut et Y perpendiculaire au dessin" width="760">
</p>
<p align="center"><em>Schéma du banc, vu de côté. Le repère du capteur est direct : avec X vers les pales et Z vers le haut, Y s'éloigne du lecteur.</em></p>

La gravité confirme la pose : à l'arrêt, Z lit 0,993 g et l'inclinaison apparente est de 3,8°. Ce chiffre inclut le décalage de zéro du capteur, jusqu'à ±50 mg sur X et Y.

## Logiciel

Deux programmes sur le PC et un sur l'ESP32 : l'ESP32 mesure, `capture.py` récupère et convertit, `analyse.py` calcule le spectre et trouve les pics.

**Programme de l'ESP32** ([`firmware/main.py`](firmware/main.py), MicroPython), lancé automatiquement à la mise sous tension.

1. Configure le MPU6050 : registre `0x6B` à `0x01` (sortie de veille), `0x1A` à `0x01` (filtre interne 184 Hz), `0x1C` à `0x00` (étendue ±2 g).
2. Se connecte au Wi-Fi avec les identifiants de `config_wifi.py`, fichier séparé et jamais publié (modèle : [`firmware/config_wifi.example.py`](firmware/config_wifi.example.py)). Affiche son adresse IP.
3. À chaque connexion du PC, enregistre une salve : 2048 lectures des registres `0x3B` à `0x40`, cadencées sur l'horloge en microsecondes, avec l'instant réel de chaque lecture.
4. Une lecture ratée est retentée 3 fois, avec réinitialisation du bus. Un point perdu est remplacé par le précédent et compté.
5. Envoie une ligne `t_us,ax,ay,az` par point, puis `# points perdus : N`. En cas d'erreur, envoie un message et reste en écoute.

**Capture sur le PC** ([`acquisition/capture.py`](acquisition/capture.py), Python 3)

1. Se connecte à l'ESP32 sur le port 5000, avec 30 s de délai maximal.
2. Convertit les valeurs brutes en g avec la sensibilité nominale de 16 384 points/g.
3. Écrit le fichier CSV, valeurs brutes conservées, et affiche le nombre de points perdus.

**Analyse sur le PC** ([`traitement/analyse.py`](traitement/analyse.py), Python 3 + NumPy, pandas, Matplotlib)

1. Calcule la cadence réelle et la gigue à partir des instants enregistrés.
2. Retire la valeur moyenne (gravité et décalage de zéro), applique une fenêtre de Hann et calcule le spectre d'amplitude crête :

```math
A(f_k) = \frac{2}{\sum_n w_n}\left|\sum_n w_n\,a_n\,e^{-2i\pi kn/N}\right|
```

3. Estime le niveau de bruit (médiane du spectre au-dessus de 5 Hz). Si aucun pic ne dépasse 20 fois ce niveau, conclut qu'aucune rotation n'est détectée.
4. Sinon, prend comme rotation le pic fort de plus basse fréquence : au moins 25 % du plus grand pic. Le plus grand pic n'est pas toujours la rotation : sur Z en vitesse 3, le passage des pales le dépasse.
5. Affine la fréquence et l'amplitude de chaque pic entre deux points du spectre, puis exprime chaque pic en multiple de la rotation.

L'affinage corrige un biais de la fenêtre de Hann : quand la vraie fréquence tombe entre deux points, l'amplitude lue sur le point le plus haut est sous-estimée jusqu'à 15 %. Le décalage δ, en fraction de point, est obtenu par interpolation parabolique sur le logarithme des trois points autour du pic, puis l'amplitude est divisée par la réponse de la fenêtre à ce décalage :

```math
\delta = \frac{1}{2}\,\frac{\ln A_{k-1} - \ln A_{k+1}}{\ln A_{k-1} - 2\ln A_k + \ln A_{k+1}} \qquad W(\delta) = \frac{\operatorname{sinc}\delta}{1-\delta^2}
```

Méthode vérifiée sur des sinusoïdes simulées de 18 à 22 Hz : erreur résiduelle inférieure à 0,71 % sur l'amplitude et à 0,004 Hz sur la fréquence.

**Format des données** : une ligne par point, instant en microsecondes depuis le début de la salve, valeurs brutes puis valeurs en g.

```csv
t_us,ax,ay,az,ax_g,ay_g,az_g
2023,770,-2080,16342,0.04700,-0.12695,0.99744
3590,682,-2152,16018,0.04163,-0.13135,0.97766
5290,1822,-2262,16436,0.11121,-0.13806,1.00317
```

Utilisation :

```bash
pip install numpy pandas matplotlib
python acquisition/capture.py 192.168.1.14 donnees/mesure.csv
python traitement/analyse.py donnees/mesure.csv ay
```

## Mesures sur le ventilateur

**Machine** : ventilateur domestique sur pied à 3 vitesses, alimenté sur le secteur à 50 Hz. Une salve par état : à l'arrêt, puis en vitesses 1, 2 et 3, à environ 25 s d'intervalle, sans toucher au capteur. Fichiers [`donnees/ventilo_arret.csv`](donnees/ventilo_arret.csv), [`ventilo_v1.csv`](donnees/ventilo_v1.csv), [`ventilo_v2.csv`](donnees/ventilo_v2.csv), [`ventilo_v3.csv`](donnees/ventilo_v3.csv).

**Qualité des salves** : 2048 points dans chacune, aucun point perdu, cadence de 500,09 à 500,10 Hz.

![Spectres des trois axes, à l'arrêt et aux trois vitesses du ventilateur](docs/spectres_ventilateur.png)

*Spectres d'amplitude crête, fenêtre de Hann, résolution 0,244 Hz. Les courbes sont tracées point par point, sans l'affinage d'amplitude ; les tableaux donnent les valeurs affinées.*

À l'arrêt, aucun pic ne dépasse 1 mg. En marche, le spectre est dominé par la rotation sur l'axe Y, avec quelques pics secondaires dont l'origine est discutée au [diagnostic](#diagnostic).

**Pics principaux**, amplitudes crête en mg, valeurs affinées :

| Composante | Vitesse 1 | Vitesse 2 | Vitesse 3 |
| --- | --- | --- | --- |
| Rotation, fréquence | 18,71 Hz, soit 1122 tr/min | 19,81 Hz, soit 1189 tr/min | 20,96 Hz, soit 1258 tr/min |
| 1× rotation, X / Y / Z | 48,0 / 83,6 / 17,6 | 67,0 / 89,8 / 15,8 | 83,8 / 128,3 / 13,8 |
| 3× rotation, fréquence | 56,17 Hz | 59,50 Hz | 62,94 Hz |
| 3× rotation, X / Y / Z | 2,8 / 4,8 / 6,4 | 10,6 / 10,0 / 10,8 | 22,6 / 9,1 / 21,3 |
| 100 Hz, X / Y / Z | 28,3 / 12,2 / 3,2 | 21,8 / 11,3 / 3,5 | 20,9 / 12,9 / 5,0 |
| Vers 200 Hz, Y | 5,7 à 200,15 Hz | 6,6 à 200,20 Hz | 12,2 à 200,14 Hz |
| Vers 200 Hz moins 1×, Y | 2,6 à 181,53 Hz | 5,2 à 180,35 Hz | 12,8 à 179,15 Hz |
| Vers 200 Hz plus 1×, Y | 3,8 à 218,64 Hz | 2,7 à 219,96 Hz | 6,4 à 221,10 Hz |

**Niveaux globaux** :

| Grandeur | Arrêt | Vitesse 1 | Vitesse 2 | Vitesse 3 |
| --- | --- | --- | --- | --- |
| Accélération efficace, X / Y / Z (mg) | 2,8 / 2,9 / 3,8 | 40,5 / 60,2 / 15,8 | 51,9 / 65,7 / 17,6 | 65,5 / 93,0 / 25,8 |
| Vitesse vibratoire efficace 10–240 Hz, X / Y / Z (mm/s) | 0,10 / 0,09 / 0,15 | 2,85 / 4,90 / 1,06 | 3,78 / 5,01 / 0,94 | 4,44 / 6,75 / 0,88 |

La vitesse vibratoire est obtenue en divisant la densité spectrale d'accélération par (2πf)², puis en intégrant entre 10 et 240 Hz :

```math
v_\text{eff} = \sqrt{\int_{10}^{240} \frac{G_a(f)}{(2\pi f)^2}\,df}
```

## Diagnostic

La méthode : exprimer chaque pic en multiple de la fréquence de rotation. Un rapport entier, constant d'une vitesse à l'autre, signe un phénomène lié à la rotation. Une fréquence fixe, qui ne suit pas la vitesse, vient d'ailleurs, ici de l'alimentation électrique.

| Pic | Comportement | Origine |
| --- | --- | --- |
| 1× rotation | Dominant sur Y ; croît avec la vitesse | Balourd : défaut de répartition des masses de l'hélice |
| 3× rotation | Rapport de 3,00 à toutes les vitesses ; surtout sur Z, et sur X en vitesse 3 | Passage des 3 pales |
| 100 Hz | Fréquence fixe : 99,97 à 99,99 Hz, quelle que soit la vitesse | Effort magnétique du moteur, à deux fois la fréquence du secteur |
| Vers 200 Hz, et 200 Hz ± 1× | Bandes latérales exactement espacées de la rotation | Composante électrique modulée par la rotation |

**Rotation et moteur** : 1122 à 1258 tr/min, sous les 1500 tr/min du synchronisme d'un moteur asynchrone 4 pôles à 50 Hz. C'est très probablement un moteur asynchrone monophasé, que le sélecteur de vitesse ralentit en augmentant son glissement : de 25 % en vitesse 1 à 16 % en vitesse 3. Cela explique le faible écart de vitesse entre les positions : +12 % de la vitesse 1 à la vitesse 3.

**Balourd** : la signature est celle d'un balourd. La vibration est radiale, à la fréquence de rotation, et augmente avec la vitesse. L'effort de balourd varie comme ω² : de la vitesse 1 à la vitesse 3, ω² est multiplié par 1,26 mais l'amplitude sur Y par 1,54. Cet excès suggère une amplification par une résonance du carter ou du pied, au-dessus de 21 Hz, à confirmer.

**Passage des pales** : le rapport 3× / 1× vaut 3,003, 3,004 et 3,003 aux trois vitesses. L'hélice a donc très probablement 3 pales. En vitesse 3, ce pic est plus de deux fois plus fort dans l'axe de l'arbre (X) et à la verticale (Z) que sur Y. C'est cohérent avec une impulsion aérodynamique à chaque passage de pale, qui pousse surtout dans l'axe.

**Composante à 100 Hz** : sa fréquence affinée, 99,97 à 99,99 Hz, donne un secteur à 49,99 Hz. L'attraction magnétique entre stator et rotor pulse deux fois par période du secteur, d'où une vibration à 100 Hz indépendante de la vitesse.

**Composante vers 200 Hz et ses bandes latérales** : les pics à 179–182 Hz et à 219–221 Hz tombent à 200 Hz ± 1× rotation, à 0,2 Hz près, aux trois vitesses. Ce sont des bandes latérales : la composante centrale est modulée en amplitude au rythme de la rotation. En diagnostic de moteur, une composante électrique modulée à 1× est la signature classique d'une excentricité du rotor : l'entrefer varie au cours du tour.

L'origine de la composante centrale reste ouverte. Deux candidates :
- 4 × 49,99 Hz = 199,96 Hz : une vraie composante à 200 Hz.
- 6 × 49,99 Hz = 299,95 Hz, au-delà de la fréquence de Nyquist. Le filtre interne de 184 Hz ne l'élimine pas forcément complètement : elle se replierait à 500,09 − 299,95 = 200,14 Hz.

Le centre des bandes latérales mesuré, 200,09 à 200,16 Hz, penche pour le repliement. Mais l'écart entre les deux candidates, 0,2 Hz, est inférieur à la résolution de 0,244 Hz : la mesure ne permet pas de trancher.

**Comparaison normative** : sur Y en vitesse 3, la vitesse vibratoire efficace atteint 6,75 mm/s. Pour une petite machine industrielle (classe I de l'ISO 10816-1, remplacée par l'ISO 20816-1), ce serait la zone D, au-delà de 4,5 mm/s. La comparaison ne vaut qu'en ordre de grandeur : la norme vise des mesures sur paliers, sur des machines à fondation rigide, dans la bande 10–1000 Hz. Ici, la mesure est faite sur un carter en plastique et s'arrête à 240 Hz.

## Reproductibilité

Une série de contrôle, prise une vingtaine de minutes plus tôt avec le même montage, est conservée dans [`donnees/controle_reproductibilite/`](donnees/controle_reproductibilite/). Entre les deux séries, le capteur a très légèrement bougé : X moyen passe d'environ 0,05 g à 0,06 g, soit un peu moins de 1°.

| Grandeur | Vitesse 1 | Vitesse 2 | Vitesse 3 |
| --- | --- | --- | --- |
| Rotation, série de contrôle puis série principale | 1097 puis 1122 tr/min | 1176 puis 1189 tr/min | 1250 puis 1258 tr/min |
| 1× sur Y, écart entre séries | +10,0 % | +11,8 % | +15,8 % |
| 1× sur X, écart | +58,9 % | +23,0 % | +14,6 % |
| 3× sur Z, écart | −8,1 % | +10,2 % | +1,8 % |
| 100 Hz sur X, écart | +13,7 % | +12,2 % | +8,1 % |

- **Diagnostic** : identique dans les deux séries. Mêmes pics, même rapport 3,00, même composante à 100 Hz.
- **Vitesse de rotation** : elle varie de 8 à 25 tr/min d'une série à l'autre. Le glissement d'un moteur asynchrone dépend de la tension du secteur et de la température du moteur.
- **Amplitudes** : elles varient de 2 à 16 % sur Y, sur Z et pour la composante à 100 Hz, mais jusqu'à 59 % sur X en vitesse 1. La composante à 100 Hz, d'origine électrique, varie autant que la rotation sur Y. Une part de l'écart vient donc probablement de la fixation, qui a bougé, plutôt que de la machine elle-même.

## Budget d'incertitude

Pour le pic 1× sur Y en vitesse 3, l'incertitude élargie est de ±29 mg (k = 2), soit ±23 %. La méthode suit le GUM : chaque cause est convertie en incertitude-type, puis combinée en somme quadratique.

| Cause | Évaluation | Valeur | Conversion | Incertitude-type |
| --- | --- | --- | --- | --- |
| Tolérance de sensibilité | Type B, constructeur | ±3 % | ÷ √3 | 1,73 % |
| Non-linéarité | Type B, constructeur | ±0,5 % | ÷ √3 | 0,29 % |
| Sensibilité transverse | Type B, constructeur | ±2 % de 84,9 mg (X et Z au même instant), soit ±1,32 % | ÷ √3 | 0,76 % |
| Atténuation du filtre de 184 Hz à 21 Hz | Type B, premier ordre supposé | 0,64 % au plus | ÷ √3 | 0,37 % |
| Affinage d'amplitude | Type B, simulation | ±0,71 % | ÷ √3 | 0,41 % |
| Bruit | Type A, mesuré | 0,35 mg | — | 0,27 % |
| **Instrument seul** | | | | **2,0 %, soit U = 5,2 mg (k = 2)** |
| Reproductibilité entre deux séries | Type A, mesuré | écart de 15,8 % | ÷ √2 | 11,2 % |
| **Incertitude-type composée** | | | | **11,4 %** |
| **Incertitude élargie, k = 2** | | | | **22,7 %, soit 29 mg** |

```math
u_c = \sqrt{\sum_i u_i^2} \qquad U = 2\,u_c
```

Résultat : **pic 1× sur Y en vitesse 3 = 128 mg ± 29 mg crête (k = 2)**.

Hypothèses et limites :

- Les valeurs constructeur sont des bornes : elles suivent une loi rectangulaire, d'où la division par √3.
- La reproductibilité pèse 97 % de la variance. Elle est estimée sur une seule paire de séries, donc très grossièrement : avec un seul degré de liberté, k = 2 ne garantit pas un niveau de confiance de 95 %. Cinq à dix séries fiabiliseraient l'estimation.
- La dérive thermique (±0,02 %/°C) est négligée : moins de 0,1 % sur quelques degrés.
- La qualité du couplage par ruban adhésif sur un carter en plastique n'est pas chiffrée. Elle est en partie incluse dans la reproductibilité, car le capteur a bougé entre les séries.
- **Fréquence de rotation** : l'affinage donne la fréquence à 0,004 Hz près, soit 0,2 tr/min. C'est négligeable devant la variation réelle de la vitesse d'une série à l'autre, jusqu'à 25 tr/min. L'horloge de l'ESP32 n'a pas été comparée à une référence.

## Limites et améliorations

La limite principale est la fixation du capteur. Le ruban adhésif sur un carter en plastique donne un couplage mal maîtrisé, qui a bougé entre deux séries.

| Amélioration | Effet attendu |
| --- | --- |
| Fixation rigide : embase vissée ou collée à la cyanoacrylate | Couplage maîtrisé et répétable ; réduit la composante principale de l'incertitude |
| Cinq à dix salves par vitesse, sans toucher au montage | Moyenne des spectres et vraie estimation de la répétabilité |
| Étalonnage statique sur 6 faces (±1 g par la gravité) | Corrige la sensibilité et le zéro de chaque axe ; supprime le terme de ±3 % |
| Balourd volontaire : masse connue ajoutée au bout d'une pale | Confirme le diagnostic : seul le pic 1× doit augmenter |
| Mesure pendant le ralentissement, moteur coupé | Fait défiler la fréquence de rotation et révèle une éventuelle résonance au-dessus de 21 Hz |
| Cadence de 1 kHz, maximum de l'accéléromètre | Repousse la fréquence de Nyquist à 500 Hz et lève le doute sur la composante vers 200 Hz |
| Salves plus longues, si la mémoire de l'ESP32 le permet | Résolution plus fine que 0,244 Hz : séparerait 199,96 et 200,14 Hz |
| Accéléromètre piézoélectrique de référence | Bande jusqu'à 1000 Hz et plus ; comparaison normative possible |
