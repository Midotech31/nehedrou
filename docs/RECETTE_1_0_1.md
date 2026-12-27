# Nehedrou 1.0.1 • périmètre de recette

La démo reste réservée aux profils fictifs. Aucun changement de barème, de données,
de décision de validation clinique ou de schéma de base n’est requis.

## Vérification de l’interface

1. Ouvrir les formulaires de création de cabinet, de paramétrage et de facturation en
   arabe, français et anglais dans le même processus. Contrôler les libellés et les aides.
2. Avec le compte de test professionnel, consulter un rapport descriptif déjà finalisé.
   Vérifier les huit champs dans le tableau et la présentation compacte à 320, 390,
   768, 1024 et 1440 pixels, puis en impression A4. Le rapport initial et le rapport
   corrigé emploient le même composant. Le rapport n’affiche aucune fraction lorsque
   le dénominateur est nul.
3. Rejouer les tests de core.tests_roadmap et catalog.tests_reviewer_payload.
   La valeur inconnue de l’ancien jeu d’essai doit tenir dans les douze caractères
   du champ PostgreSQL. Le comportement sur les données anciennes reste testé.

## Réception technique du pilote

Suivre ops/dz/README.md. Sur une machine jetable, ops/dz/verify.sh teste le
démarrage, la persistance, la sauvegarde chiffrée, la remise en service et la copie
restaurée. Conserver le bilan des contrôles et distinguer l’autorisation de montrer
le pilote de celle d’utiliser des dossiers réels. Ne pas réutiliser la configuration
secrète d’un autre environnement.
