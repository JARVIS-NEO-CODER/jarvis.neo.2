# ROADMAP JARVIS NEO 2

Inspirée du cahier des charges « Black Halo » (5 déc 2026), adaptée à ce qui existe déjà.
Trois règles conservées : gratuit autant que possible, IA locale (Ollama) ou distante (Groq), et pas de fausses fonctionnalités (chaque intégration doit réellement marcher).

## Ce que Jarvis sait déjà faire

- Comprendre le français naturel, tenir une conversation, poser une question quand il ne comprend pas (Groq, llama-3.3-70b).
- Voix : transcription locale + voix, push-to-talk (F9), mot d'activation « Jarvis » (nécessite une clé Groq), interruption.
- Contrôle à distance complet via Telegram (quand le PC est allumé).
- Outils : ouvrir/fermer des applications, volume, luminosité, captures d'écran, processus, fenêtres Windows, rappels, mémoire, raccourcis appris.
- Mémoire : tâches, mémoire, raccourcis, rappels (onglet MÉMO), serveur `/api/rappels`, `/api/memoire`.
- Modules : Jarvis crée, installe, liste et supprime ses propres modules (modules/).
- Interface : HUD JARVIS style Iron Man, panneau de commande, onglets SYSTÈME / APPS / MÉMO / RAPPELS.
- Pont vers Fo (fo_bridge.py) : les tâches lourdes ou externes passent par Fo.

## Prochaines étapes, par priorité

1. **Routines / automatisation** (§5 du cahier) : « quand je lance ETS2, ferme les apps inutiles, active le profil de performances, ouvre mes outils ». Détection de lancement de processus (polling tasklist) + déclencheurs : lancement d'un programme, heure fixe, retour du PC de veille. Les routines vivent dans un JSON lu au démarrage, créées à la voix.
2. **Contrôle Windows approfondi** (§2) : clics et clavier (pyautogui), gestion des fenêtres (premier plan, redimensionner), tout en demandant confirmation avant toute action destructive.
3. **Télémétrie ETS2 + HUD** (§8) : vitesse, régime, camion via la télémétrie réellement installée (branche ets2-companion). Jarvis n'affiche que ce qu'il reçoit vraiment, jamais d'inventé.
4. **Mode créateur** (§9) : contrôle OBS (scènes, enregistrement), préparation du setup de streaming, détection des problèmes audio.
5. **Journal et sécurité** (§13) : historique de chaque action dans un fichier lisible, confirmation avant suppressions ou redémarrage, blocage des commandes dangereuses, jamais d'accès administrateur permanent, arrêt d'urgence qui coupe toutes les automatisations.
6. **IA locale en secours** (règle 2) : Ollama en relais si Internet tombe ou si le quota Groq sature.

## Plus tard (pas maintenant)

- Application mobile dédiée : Telegram couvre déjà le contrôle à distance ; une vraie app mobile est un gros projet pour un gain faible.
- Lab mode (Docker, NAS, serveurs) : rien de tout ça chez toi aujourd'hui.
- Orchestrateur d'agents : c'est déjà le rôle de Fo, pas la peine de le refaire.
- Toujours-à-l'écoute 100 % local hors ligne : le mot d'activation exige aujourd'hui une transcription distante ; à revoir quand une option locale fiable et gratuite existera.

## Identité visuelle

Le HUD reste dans le style Iron Man actuel. Si tu veux la palette Black Halo (noir, rouge, orange, réacteur central), ça se change en quelques lignes de CSS : dis-le-moi et je le fais.
