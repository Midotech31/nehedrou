# Qualification de Nehedrou 1.0.2

L’édition reste une démonstration à données fictives. Les outils de préparation ne changent aucun droit, contrat, prix ou état clinique.

## Préparation éditoriale par variété

Dans le contexte privé de l’application, lancer `python manage.py review_queue`. Le JSON donne la dernière version non fictive de chaque série offerte, son état et les références de son et d’image manquantes pour les côtés A et B. Il ne contient ni nom de patient, ni mot de l’exercice, ni adresse de média. Une référence renseignée ne prouve ni le droit d’utilisation, ni l’intégrité du fichier. Ne jamais déduire une décision clinique du comptage. Pour chaque série, rapprocher la version du registre des droits, des enregistrements adultes, des avis clinique et linguistique indépendants et du périmètre de diffusion. Refaire la comparaison à chaque révision.

## Diagnostics du site

Lancer `python manage.py check_operations --database --strict` puis `python manage.py check_readiness --strict --json`. Un code de sortie non nul interdit de conclure à la préparation du site. Les critères de stockage et d’origine sont désormais communs aux deux rapports. Dans le bloc configuration du premier, la clé private_durable_media_configured remplace private_remote_media_configured. Adapter les tableaux de supervision qui lisaient cette clé. Un volume local déclaré durable doit exister, hors des sources et des fichiers statiques. La persistance, la confidentialité, l’accès après redémarrage et la restauration sur une machine de secours demandent toujours des essais indépendants. Ne pas désactiver le mode démo sur le pilote public.

## Import local d’une archive du fournisseur

Utiliser la restauration normale en premier. Pour une archive d’origine vérifiée contenant des instructions de colonne pg_attver rejetées par le serveur de destination, l’option explicite --portable-local remplace le script séparé de la version précédente. Elle exige un cluster isolé sur 127.0.0.1, un identifiant de base distinct et vide et un chemin média neuf. Aucun accès de production dans cet environnement. Le rôle local, le chemin des outils PostgreSQL 17 et la clé distincte de l’archive sont fournis depuis le coffre. Prendre un répertoire parent privé, avec suffisamment de place pour le SQL décompressé, le contenu média et la base restaurée. Utiliser le même chemin local direct pour l’application et la migration.

    python manage.py restore_nehedrou --source /coffre/lot.enc --verify-only
    python manage.py restore_nehedrou --source /coffre/lot.enc --postgres-database copie_essai --media-destination /coffre/medias_essai --portable-local

L’adaptation ne traite que les lignes autonomes reconnues de la section initiale du schéma public. Les données ne sont jamais filtrées. Les sections sont rejouées en une transaction. Un format inconnu entraîne un arrêt. Si le résultat est incertain, conserver les éléments privés et isoler la cible. Ne jamais répéter l’import sur une base partiellement utilisée. Refaire le test sur une cible neuve après diagnostic. Comparer toutes les tables, les séquences, les relations et les octets des fichiers, puis vérifier l’accès aux dossiers restaurés avec les procédures de l’exploitant. L’archive d’origine reste intacte.

## Recette indépendante

Le scénario ops/dz/verify.sh travaille sur une installation jetable, sans aucun autre utilisateur. Il confronte les lignes de chaque table publique, les dernières valeurs de séquences, les clés étrangères et les empreintes de fichiers à la copie restaurée. Maintenir la source au repos durant cette recette. L’affichage se limite aux quantités. Le test d’un pilote natif sur Ubuntu et celui d’une archive fournisseur sur un poste local ne valent pas réception d’un site définitif.

Le retour du code vers la version 1.0.1 ne nécessite pas de modification de schéma. Vérifier le tag, le service, la santé, les langues, les opérations privées et la configuration des sondes après retour. Toute restauration de données reste une opération séparée.
