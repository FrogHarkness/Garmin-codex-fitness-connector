# Personal Fitness Connector

[English](../README.md) · **Français** · [简体中文](README.zh-CN.md) · [日本語](README.ja.md) · [한국어](README.ko.md)

[Télécharger l’application](https://github.com/FrogHarkness/personal-fitness-connector/releases/latest)

Une application de bureau et un plugin Codex local pour consulter votre historique Garmin Connect et vos propres exports d’activités Strava. L’application fonctionne sur macOS (Apple Silicon ou Intel) et Windows (x64). Son interface est disponible en anglais, français, chinois simplifié, japonais et coréen.

## Installer et connecter

1. Téléchargez l’archive ZIP correspondant à votre ordinateur et décompressez-la. Sur macOS, déplacez **Personal Fitness Connector.app** dans le dossier Applications avant de l’ouvrir. Sur Windows, lancez **Personal Fitness Connector.exe** et conservez ensemble les fichiers du dossier extrait. Ces versions communautaires sont distribuées sans signature Apple Developer ID ni signature d’éditeur Windows.
2. Créez une clé API personnelle dans Garmin Connect. Collez-la dans l’application, sélectionnez la région de votre compte Garmin Connect, puis cliquez sur **Enregistrer et vérifier**. L’application teste la connexion avant de remplacer une clé déjà enregistrée. Lisez les conditions d’utilisation de l’API personnelle lors de la création de la clé. [Créer une clé Garmin](https://connect.garmin.com/app/settings/personalApiToken) · [Informations sur l’API personnelle](https://developer.garmin.com/gc-developer-program/personal/personal-faq/)
3. Réglez la langue de Strava sur l’anglais, puis exportez les données de votre compte. Importez l’archive ZIP ou le fichier `activities.csv` d’origine dans l’application. Si vous importez à nouveau la même archive, chaque activité est conservée ou mise à jour selon son identifiant Strava. [Exporter ses données Strava](https://support.strava.com/en-us/articles/15401919-how-do-i-export-my-strava-data)
4. Cliquez sur **Installer dans Codex**, puis redémarrez complètement l’application de bureau Codex. Ouvrez une conversation locale et sélectionnez **Personal Fitness Connector** dans le catalogue local de plugins si le plugin n’est pas déjà actif. Si vous déplacez l’application ou son dossier Windows après l’installation, cliquez de nouveau sur **Installer dans Codex**.

## Données disponibles

- Garmin fournit l’historique des activités, la fréquence cardiaque, la fréquence cardiaque au repos, la variabilité de la fréquence cardiaque (VFC), le sommeil, les pas et d’autres données. Codex peut afficher les résumés d’activités page par page ou les enregistrer dans un fichier local. Les résultats dépendent des données disponibles auprès de Garmin et de celles enregistrées par votre appareil. [Documentation de l’API personnelle Garmin Connect](https://developer.garmin.com/gc-developer-program/personal/swagger-docs/)
- L’historique de la composition corporelle Garmin peut inclure le poids en kilogrammes, l’IMC, les pourcentages de masse grasse et d’eau corporelle, les masses osseuse et musculaire, l’âge métabolique et d’autres mesures relevées par la balance. Les valeurs manquantes restent vides.
- Les estimations Garmin de VO₂ max sont exprimées en mL/kg/min et reprennent la catégorie fournie par Garmin. Une estimation est indiquée comme générale si Garmin ne précise pas le sport. Les autres catégories comprennent le vélo et l’aviron. L’âge de forme physique (*Fitness Age*) correspond à la dernière estimation disponible à la date de fin choisie.
- Les résumés Strava sont consultables par date et par sport. Ils incluent la distance, la durée et les fréquences cardiaques moyenne et maximale si elles figurent dans l’export. L’import se limite aux résumés d’activité et exclut les fichiers FIT/GPX, les traces GPS, les descriptions et les relevés de fréquence cardiaque seconde par seconde.

### Exemples de demandes dans Codex

- « Compare l’évolution de mon poids et de mon pourcentage de masse grasse enregistrés dans Garmin au cours des six derniers mois. »
- « Affiche ma dernière estimation de VO₂ max, indique sa catégorie et montre son évolution au cours des 90 derniers jours. »
- « Liste les sorties de course à pied de mon export Strava pour ce mois et indique la fréquence cardiaque moyenne lorsqu’elle est disponible. »

## Données et identifiants

Chaque personne exécute sa propre copie du programme et utilise sa propre clé Garmin. La clé est stockée dans le trousseau macOS ou le Gestionnaire d’identifiants Windows. Elle est transmise à Garmin pour obtenir un jeton d’accès. Les résumés importés de Strava sont conservés dans une base de données SQLite locale. Lorsque vous utilisez le plugin, les données demandées peuvent être transmises à Codex.

Le projet est développé de manière indépendante et utilise Garmin et Strava comme sources de données. Le programme s’exécute localement sur votre appareil. L’application permet de supprimer la clé enregistrée et d’effacer la bibliothèque d’activités Strava importées. Pour révoquer la clé elle-même, supprimez-la dans Garmin Connect.

## Compiler à partir du code source

Utilisez Python 3.12 avec Tk sur Windows ou macOS. Ouvrez un terminal dans ce dépôt, activez un environnement virtuel et exécutez les commandes suivantes.

```sh
python -m pip install -r requirements.txt
python desktop_ui.py
```

Lancez les tests avec `python -m unittest discover -s tests`. Pour créer une archive ZIP pour votre plateforme, installez les dépendances de `requirements-build.txt` et exécutez `python scripts/build_desktop.py`. GitHub Actions crée et vérifie les trois archives.
