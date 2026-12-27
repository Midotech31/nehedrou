# Nehedrou 1.0.1 • pilote fictif autonome

Sur Ubuntu 24.04 x86_64 vierge avec Docker Engine, Compose v2 récent, openssl,
python3 et curl, depuis la racine des sources, exécuter en administrateur.
Utiliser une machine dédiée sans autre proxy ni conteneur non fiable.
Les téléchargements publics des images, paquets Debian et PyPI sont requis.
La recette ne nécessite aucun compte Render, Neon ni S3.

```sh
sudo bash ops/dz/pilot.sh init pilote.example.invalid
sudo bash ops/dz/pilot.sh up
sudo bash ops/dz/pilot.sh status
sudo bash ops/dz/pilot.sh seed
sudo bash ops/dz/pilot.sh acceptance
sudo bash ops/dz/pilot.sh backup
sudo bash ops/dz/pilot.sh restore-test snapshot-AAAAMMJJTHHMMSSZ.enc
```

Remplacer le domaine avant init et le nom de sauvegarde après backup.
Le dossier neuf /etc/nehedrou-dz est réservé à root. Conserver pilot.env dans
un coffre distinct. Ne jamais le placer dans le dépôt. Le fichier fixture est
un secret aléatoire partagé par les comptes fictifs pour une recette fermée.
Ne pas ouvrir le pilote à Internet sans filtrage d’accès. Une seule exécution
de seed sur base vide. Le profil exclut les données réelles et les envois de mail.
PostgreSQL 17 reste privé. Le serveur HTTP écoute uniquement sur la boucle locale.
Sur l’hôte, adapter et valider Caddyfile avec le même nom DNS, servir derrière
un proxy TLS exclusif qui écrase X-Forwarded-Proto. Ne jamais publier le port 18080.
Limite de sauvegarde intégrée de 64 Mio pour le cumul du dump et des médias.
Mettre en pause les autres écritures avant backup. Le test de restauration garde
une nouvelle base et un nouveau répertoire privé. Vérifier les données restaurées.
stop conserve les volumes. Ne jamais détruire de volumes pour une mise à jour.
Le script verify.sh est exclusivement destiné à une machine jetable vierge.
Ne pas réutiliser de nom de projet ni de volume existant.

La commande acceptance contrôle en interne la santé, douze pages en trois langues
et les migrations. Son rapport de préparation reste distinct du résultat HTTP.
Des conditions de lancement non remplies sont normales en démonstration.
Vérifier également le DNS, le certificat et le mandataire depuis le réseau du site.
La sauvegarde demande flock (util-linux) et un service web en marche. Elle écarte
un deuxième lancement simultané puis attend la reprise du service et contrôle
les pages. En cas d’erreur, relever le code de sortie et vérifier status avant de
reprendre les opérations. L’existence du fichier ne suffit pas à valider la reprise.
