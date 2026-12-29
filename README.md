# L’entrevue — coach d'entretien IA

Simulateur d'entretien d'embauche : tu donnes une offre (texte, PDF ou lien), tu donnes ton CV, tu
choisis un recruteur virtuel ou un jury de deux à quatre, et l'IA mène un entretien qui s'adapte à tes
réponses (relance si tu restes trop vague, question suivante sinon). À la fin,
tu obtiens une fiche récapitulative (points forts / points à travailler /
notes par critère), et un historique de tous tes entretiens passés.

Deux modes d'entretien sont disponibles : **par écrit** (rien à configurer,
fonctionne tout de suite avec le fournisseur `mock`), et **en visio** — un
vrai échange à voix haute, via l'API gratuite Google Gemini Live
(boutons « Commencer en visio » et « Passer en visio »). Voir
[Le mode vocal (V2, Gemini Live)](#le-mode-vocal-v2-gemini-live) plus bas
pour la configuration et les limites à connaître.

## Ce qui est déjà là

- **RAG léger** : chaque CV est découpé en fragments (une expérience = un
  fragment), chacun embeddé. Quand l'IA pose une question sur une compétence,
  elle va chercher le fragment de CV le plus pertinent (similarité cosinus)
  et s'appuie dessus pour poser une question ancrée dans du concret plutôt
  que générique.
- **Analyse CV / offre** : avant de commencer, un bouton compare le CV aux
  compétences de l'offre (montrées, à étoffer, absentes) et prévoit les questions
  du recruteur. Un seul appel LLM par CV et par offre, puis le résultat est
  enregistré. Une citation qui n'est pas dans le CV n'est pas affichée.
- **Réglages de l'entretien** : type (mixte, RH, technique, motivation), durée,
  difficulté et langue (français ou anglais, avec une fiche en français). Ils
  valent à l'écrit et à l'oral, et « Retenter » les reprend. Tout est défini dans
  `backend/app/interview_options.py`.
- **Relances adaptatives** : après chaque réponse à une question de
  compétence, l'IA évalue si c'est assez concret. Si c'est vague, elle relance
  ("donne un exemple précis") avant de passer à la suite : une fois en difficulté
  normale, deux en difficile, jamais en facile. Un seul appel LLM juge la réponse
  et rédige la relance.
- **Questions du candidat** : à l'écrit comme en visio, le recruteur répond à partir de
  l'offre, puis reprend l'entretien. Ce que l'offre ne dit pas, il le signale au lieu de
  l'inventer. Une question ne compte ni comme une réponse vague ni comme une étape (table
  `candidate_questions`, créée au démarrage). C'est le même appel LLM que la relance ; il y
  en a un de plus seulement si la question arrive quand aucune relance n'est possible.
- **Fiche récapitulative générée** : à la fin, un appel LLM récapitule le
  transcript en points forts / points à travailler / notes par critère
  (clarté technique, structure des réponses, gestion des relances).
- **Réponses améliorées** : un onglet de la fiche montre chaque réponse donnée et
  une version plus convaincante, tirée du CV et des réponses. Ce qui manque
  reste entre crochets, et un nombre absent du CV et des réponses est remplacé
  par « [à compléter] ». Un appel LLM à la première ouverture (parfois plus après
  un entretien vocal), puis le résultat est enregistré.
- **Offre en PDF ou par lien** : le texte lu arrive dans le formulaire, à relire avant de
  commencer. Un site qui bloque les robots ou demande une connexion affiche un message. Le
  serveur refuse les adresses internes (`backend/app/services/web_fetch.py`).
- **CV enregistrés** : chaque CV envoyé reste dans le compte et se choisit d'un clic pour
  une nouvelle offre. Ajout et suppression dans « Mon compte ».
- **Fiche en PDF et courbe des notes** : bouton « PDF » sur la fiche, courbe en
  haut de l'historique, filtrable par poste.
- **Tableau de bord** (`/dashboard`, page d'arrivée après la connexion) : notes,
  progression, critères à travailler, temps d'entraînement (estimé d'après l'heure des
  messages), activité par semaine, résultats par type et par poste, compétences abordées
  et entretiens à reprendre. Sans entretien terminé, un exemple signalé comme tel.
- **Historique + retry** : chaque entretien est stocké (CV utilisé, offre,
  persona, transcript, fiche). Depuis l'historique, tu peux retenter un
  entretien avec les mêmes CV/offre/persona/réglages.
- **Fournisseur LLM interchangeable** : le code ne dépend d'aucun fournisseur
  en particulier (voir [Fournisseurs LLM](#fournisseurs-llm) plus bas).
- **Jury de deux à quatre recruteurs**, au choix, à l'écrit comme en visio : ils parlent à tour de
  rôle. Celui qui vient d'écouter ta réponse à son collègue relance ou pose la
  question suivante, sans appel LLM de plus qu'avec un seul recruteur. Le bilan
  donne l'avis et la note de chacun, puis ce qui les a départagés. Données dans
  trois tables à part (`session_juries`, `message_speakers`, `summary_opinions`) :
  une ancienne base marche sans manipulation.
- **Mode vocal (Gemini Live)** : bascule à tout moment entre entretien écrit
  et entretien à l'oral (voix-à-voix, function calling en plein milieu de la
  conversation) — voir [Le mode vocal](#le-mode-vocal-v2-gemini-live) plus
  bas.

## Architecture

```
callback-project/
├── backend/            FastAPI + SQLAlchemy + Postgres
│   └── app/
│       ├── models.py        modeles de donnees (CV, offre, session, messages, fiche)
│       ├── llm/              interface LLMProvider + implementations mock/ollama/openai
│       ├── services/         logique metier (parsing CV/offre, entretien adaptatif, fiche)
│       └── routers/          endpoints API
├── frontend/            SvelteKit + Tailwind (4 ecrans : setup, entretien, fiche, historique)
├── sample_data/          un CV et une offre d'exemple pour tester tout de suite
├── e2e/                  test de bout en bout optionnel (Playwright)
└── docker-compose.yml    Postgres pret a l'emploi
```

Le principe : **rien ne dépend d'une clé API pour tourner en local**. Par
défaut, `LLM_PROVIDER=mock` simule des réponses structurellement réalistes
(mêmes heuristiques que le "vrai" flow, sans appeler de modèle) — tu peux donc
lancer tout le projet et le montrer en entretien sans avoir configuré quoi que
ce soit. Dès que tu veux de vraies réponses générées par un modèle, un
changement de variable d'environnement suffit (voir plus bas).

## Lancer le projet

### 1. Base de données

```bash
docker compose up -d
```

Ça lance Postgres sur `localhost:5432` (utilisateur/mot de passe/base :
`callback`). Rien d'autre à configurer.

### 2. Backend

```bash
cd backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
uvicorn app.main:app --reload --port 8000
```

L'API est documentée automatiquement sur http://localhost:8000/docs
(Swagger) — pratique pour tester les endpoints sans passer par le frontend.

### 3. Frontend

Dans un autre terminal :

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

Ouvre http://localhost:5173 — tu peux utiliser `sample_data/cv_exemple.pdf`
et `sample_data/offre_exemple.txt` pour tester immédiatement sans avoir ton
propre CV sous la main.

## Fournisseurs LLM

Le code ne connaît jamais le fournisseur concret : toute la logique métier
(`app/services/`) parle à l'interface `LLMProvider` / `EmbeddingProvider`
(`app/llm/base.py`). Trois implémentations existent déjà, sélectionnées par
`LLM_PROVIDER` dans `backend/.env` :

| Valeur | Ce que ça donne | Prérequis |
|---|---|---|
| `mock` (défaut) | Réponses simulées par heuristiques, aucune vraie intelligence, mais 100% gratuit et hors-ligne | rien |
| `gemini` | Vrai modèle via l'API Gemini (gratuite) | `GEMINI_API_KEY` dans `.env` (même clé que le mode vocal) |
| `ollama` | Vrai modèle en local (ex. Llama 3.1) | [Ollama](https://ollama.com) installé, `ollama pull llama3.1` + `ollama pull nomic-embed-text` |
| `openai` | Vrai modèle via l'API OpenAI | `OPENAI_API_KEY` dans `.env`, facturé à l'usage |

**Attention** si tu changes de fournisseur après avoir déjà uploadé des CV :
les embeddings stockés ne sont pas comparables d'un fournisseur à l'autre
(dimensions différentes). Ré-uploade le CV après un changement de
`LLM_PROVIDER`.

### Quand Gemini est surchargé

Une erreur 503 de Gemini (« high demand ») vient de Google et passe en général
toute seule. Le backend réessaie quelques secondes, puis passe à un modèle de
secours : `gemini-3.5-flash-lite`, puis `gemini-3.6-flash`. Il fait de même si le
quota du modèle principal est épuisé ou s'il met trop de temps à répondre. Les
modèles se règlent avec `GEMINI_TEXT_MODEL` et `GEMINI_FALLBACK_MODELS` (séparés
par des virgules, vide = aucun secours) dans `backend/.env`. Le terminal du
backend indique quand un modèle est abandonné. Seul le modèle des embeddings n'a
pas de secours, car les vecteurs de deux modèles ne sont pas comparables.

Si aucun modèle ne répond, le site affiche un message en français. Rien n'est
enregistré à moitié : il suffit de recliquer. Les autres pannes (limite d'utilisation, clé refusée, modèle
inconnu) ont chacune leur message, et le détail est dans le terminal du backend.

### Pourquoi les questions du mode `mock` semblent génériques

Le fournisseur `mock` (celui utilisé par défaut) ne comprend rien : il repère
des compétences en cherchant des mots dans une liste fixe d'une quarantaine de
termes (`app/llm/mock_provider.py`, `KNOWN_SKILLS`), et cette liste est
biaisée vers le développement web/fullstack (React, FastAPI, PostgreSQL,
PHP...) parce que c'est le profil utilisé pour la construire. Résultat : pour
un CV ou une offre dans un autre domaine (data, mécanique, marketing...), très
peu de mots correspondent, et le peu qui reste (`SQL`, `REST`...) revient tout
le temps — d'où des questions qui semblent identiques d'un profil à l'autre.
Ce n'est pas un bug d'affichage, c'est la limite assumée du fournisseur
gratuit hors-ligne.

**La solution : passe sur `LLM_PROVIDER=gemini`** (`backend/app/llm/gemini_provider.py`).
Il utilise un vrai modèle de langage (même clé Gemini gratuite que le mode
vocal, pas besoin d'en créer une autre) pour lire le CV et l'offre et en
extraire les compétences réellement mentionnées, quel que soit le domaine —
plus de liste figée, donc plus de biais web/fullstack. Il suffit de mettre
`LLM_PROVIDER=gemini` et `GEMINI_API_KEY=...` dans `backend/.env`, puis de
relancer le backend et de ré-uploader le CV et l'offre (les embeddings
changent de fournisseur, voir l'avertissement ci-dessus).

*Honnêtement* : comme pour le mode vocal, ce fournisseur a été écrit et
vérifié contre le SDK `google-genai` installé (signatures exactes des
méthodes `generate_content`/`embed_content`, testées avec des réponses
simulées), mais pas appelé en vrai contre l'API Gemini — l'environnement de
construction du projet n'a pas accès réseau à Google. Teste-le sur un cas
simple avant de t'y fier.

## Démo sans compte

La page `/demo` propose trois questions sur un CV et une offre fictifs, sans
inscription. Comme elle est ouverte à tous, ses appels à l'IA sont limités
(3 au plus par démo) par deux réglages de `backend/.env` :

- `DEMO_DAILY_AI_SESSIONS` (3 par défaut) : démos avec IA par 24 h, au total ;
- `DEMO_AI_SESSIONS_PER_VISITOR` (2 par défaut) : la même limite par visiteur.

Au-delà, ou si l'IA est en panne, la démo continue en mode simplifié avec des
questions préparées à l'avance. En ligne, derrière un hébergeur, lance uvicorn
avec `--proxy-headers` et `--forwarded-allow-ips`, sinon tous les visiteurs
partagent la même limite. Tests : `backend/demo_test.py` et `e2e/test_demo.mjs`.

## Tests

- `backend/smoke_test.py` : test de bout en bout du backend seul (CV → offre
  → entretien → relance → fin → fiche → historique → retry), avec SQLite et
  le fournisseur mock. `cd backend && source .venv/bin/activate && python
  smoke_test.py`.
- `backend/gemini_test.py` : le parcours écrit quand Gemini est en panne, avec
  un faux serveur Gemini local (ni clé ni internet). `python gemini_test.py`.
- `backend/review_test.py` : réponses améliorées et PDF, sur une base créée avant
  cette fonctionnalité. `python review_test.py`.
- `backend/dashboard_test.py` : statistiques du tableau de bord.
  `python dashboard_test.py`.
- `backend/settings_test.py` : réglages d'entretien et analyse CV / offre, sur une
  base créée avant ces fonctionnalités. `python settings_test.py`.
- `backend/jury_test.py` : jury de deux à quatre recruteurs et avis de chacun, sur une base
  créée avant cette fonctionnalité. `python jury_test.py`.
- `backend/import_test.py` : offre en PDF ou par lien, adresses internes refusées, CV
  enregistrés et leur suppression. `python import_test.py`.
- `backend/account_test.py` : mot de passe oublié, changement de mot de passe et
  suppression du compte avec toutes ses données. `python account_test.py`.
- `e2e/test_flow.mjs` : le même parcours mais dans un vrai navigateur
  (Playwright), backend + frontend lancés en même temps. Optionnel — voir les
  instructions en haut du fichier.
- `e2e/test_jury.mjs` : le jury à l'écrit, puis la visio devant un jury et avec un
  seul recruteur, avec un faux Gemini (`e2e/fake_voice_backend.py`) et un micro
  simulé.

Ils ont été exécutés pendant la construction de ce projet, avec succès.

## Authentification

Inscription / connexion par email + mot de passe (hashé avec bcrypt), token
JWT stocké côté frontend et envoyé dans le header `Authorization: Bearer
<token>`. CV, offres, entretiens et historique sont rattachés à l'utilisateur
connecté (`user_id`) — un compte ne voit jamais les données d'un autre.

- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`.
- Page `/account` : changer son mot de passe, supprimer son compte et toutes ses
  données (`app/services/account_service.py`). La suppression suit les clés
  étrangères jusqu'à `users` : une nouvelle table est couverte dès qu'elle a une
  clé étrangère vers une table déjà rattachée à un compte.
- Changer de mot de passe ferme les autres sessions ouvertes.
- Configuration : `JWT_SECRET_KEY` / `JWT_ALGORITHM` / `JWT_EXPIRE_MINUTES`
  dans `.env` (voir `.env.example`) — **change `JWT_SECRET_KEY` avant tout
  déploiement**, la valeur par défaut n'est que pour le dev local.
- Frontend : `src/lib/auth.js` (store + localStorage) et `src/lib/api.js`
  (ajout automatique du header sur les appels protégés), pages
  `/login` et `/signup`, garde de route dans `+layout.svelte`.

### Mot de passe oublié

`/forgot-password` envoie un lien valable une heure et une seule fois. Sans
configuration, aucun email ne part : **le lien s'affiche dans le terminal du
backend**, ce qui suffit pour tester en local. Pour envoyer de vrais emails,
ajoute dans `backend/.env` les identifiants SMTP d'un service d'envoi :

```
SMTP_HOST=smtp.exemple.com
SMTP_PORT=587
SMTP_USER=...
SMTP_PASSWORD=...
EMAIL_FROM=L'entrevue <bonjour@ton-domaine.fr>
```

Le lien pointe vers `FRONTEND_ORIGIN` : mets-y l'adresse du site en ligne.

### Page de confidentialité

`/privacy` décrit ce que fait le code. Avant la mise en ligne, remplis
`frontend/src/lib/site.js` (responsable, contact, hébergeur, offre Gemini) : tant
qu'une valeur manque, la page affiche « À compléter ». Mets la page à jour si le
site enregistre ou envoie de nouvelles données.

### Page À propos

`/about` présente le projet et ses technologies. Le nom, le lien LinkedIn et la
raison du projet se remplissent aussi dans `frontend/src/lib/site.js` (`authorName`,
`linkedinUrl`, `projectReason`). Sans lien LinkedIn, la ligne est masquée.

## Limites connues (honnêtement)

- Pas de vérification d'email à l'inscription.
- Pas de limite au nombre de demandes « mot de passe oublié » : à ajouter avant
  de brancher un vrai service d'envoi sur un site public.
- Pas de migrations Alembic pour les nouvelles colonnes (`user_id`, table
  `users`) : comme le reste du schéma, tout est recréé par
  `Base.metadata.create_all` — si tu as déjà une base locale avec des données
  de test, le plus simple est de la supprimer et de la relancer.
- Pas de migrations Alembic : les tables sont créées automatiquement au
  démarrage (`Base.metadata.create_all`). Suffisant ici, mais dans un vrai
  projet en production tu voudrais des migrations versionnées.
- La recherche RAG compare les embeddings en Python (cosinus), pas via
  `pgvector` : très bien pour un CV (quelques dizaines de fragments max), mais
  ne passerait pas à l'échelle sur un vrai corpus. Le prochain pas naturel
  serait d'ajouter l'extension `pgvector` à Postgres.
- L'évaluation "réponse vague ou pas" (fournisseur mock) est une heuristique
  simple (longueur + quelques marqueurs) — avec Ollama/OpenAI, c'est un vrai
  appel LLM qui juge, donc plus fin.

## Le mode vocal (V2, Gemini Live)

L'entretien 100% vocal (façon Siri) fonctionne via l'API **Gemini Live** de
Google (voix-à-voix, gratuite avec une clé perso). Architecture : le
navigateur envoie l'audio du micro au **backend** par WebSocket, le backend
relaie vers Gemini Live (et inversement pour l'audio de réponse) — la clé API
Gemini ne quitte jamais le serveur.

```
navigateur (micro/haut-parleur)
   │  WebSocket /ws/sessions/{id}/voice  (audio brut PCM16 + JSON transcript/status)
   ▼
backend FastAPI (app/services/voice_service.py)
   │  API Gemini Live (voix-à-voix + function calling)
   ▼
Gemini Live
```

### La visio

On passe d'abord par une salle d'attente : le micro est obligatoire, la caméra
facultative. **Ta caméra ne sert qu'à l'affichage sur ton écran** : l'image n'est
jamais envoyée au backend ni à Gemini, seul le son l'est
(`frontend/src/lib/components/Visio.svelte`).

Les recruteurs apparaissent en photo. Celui qui parle est encadré, avec des barres
qui suivent le volume de sa voix. Ces visages ont été créés par une IA, et le site
le dit : voir `frontend/static/avatars/README.md` pour l'origine et la licence.

Pendant l'appel, tu peux couper le micro ou la caméra, réécouter la dernière
question (sans nouvel appel à Gemini), cacher le texte, raccrocher, puis reprendre
en visio ou à l'écrit.

### Une voix par membre du jury

Une session Gemini Live n'a qu'une voix. Le backend ouvre donc une session par
prise de parole : dès qu'un recruteur a fini sa question, il ouvre celle du
suivant, qui entend ta réponse et réagit avec sa propre voix. Ce que tu dis pendant
l'ouverture est gardé, puis envoyé.

### Configuration

1. Récupère une clé gratuite sur [aistudio.google.com](https://aistudio.google.com)
   (bouton « Get API key » dans le menu de gauche → « Create API key »).
2. Dans `backend/.env`, renseigne `GEMINI_API_KEY=ta-cle`.
3. Relance le backend (`uvicorn app.main:app --reload --port 8000`) — rien
   d'autre à configurer, `google-genai` est déjà dans `requirements.txt`.
4. Clique sur « Commencer en visio », autorise l'accès au micro dans ton
   navigateur, rejoins la visio et parle normalement.

### Ce que ça fait

- Le même déroulé qu'à l'écrit (présentation, une question par compétence
  requise, une relance si la réponse reste vague, question de clôture) est
  passé en consigne système à Gemini Live — c'est le prompt qui pilote la
  conversation, puisque l'API vocale ne connaît pas la machine à états du
  mode texte.
- Le vocal reprend la conversation en cours : les messages déjà échangés sont
  envoyés à Gemini au démarrage, et l'avancement est enregistré, donc tu peux
  aussi raccrocher et continuer à l'écrit.
- Gemini appelle un outil `start_step` (function calling en plein milieu de la
  conversation) avant chaque nouvelle question : il enregistre l'avancement et
  renvoie un extrait pertinent du CV — même recherche RAG que le mode texte.
- L'accès est protégé : le navigateur envoie le token de connexion en premier
  message, et le backend vérifie que l'entretien appartient bien à ce compte.
- Chaque tour de parole (transcription input/output fournie par Gemini) est
  sauvegardé comme message en base, exactement comme à l'écrit : la fiche
  récapitulative et l'historique fonctionnent donc à l'identique, que
  l'entretien se soit fait à l'oral ou à l'écrit (voire un mélange des deux
  en passant de l'un à l'autre).
- Une voix par recruteur (`Aoede`, `Charon`, `Kore`, `Leda`), réglable via `GEMINI_VOICE_MAP_*` dans `.env`.

### Limites connues (honnêtement)

- **Pas encore essayé avec la vraie API Gemini** : `backend/voice_test.py`
  vérifie l'accès, la reprise, les coupures et le jury avec une fausse session Gemini
  (`python voice_test.py`, sans clé ni micro). Fais un premier essai simple
  avec ta clé avant une démo ; si le comportement diffère, ajoute un
  `print(response)` dans `_forward_gemini_to_browser`
  (`backend/app/services/voice_service.py`) pour voir les messages reçus.
- Utilise `ScriptProcessorNode` côté navigateur (API dépréciée mais simple et
  largement supportée) plutôt qu'un `AudioWorklet` séparé — largement
  suffisant pour un usage portfolio.
- Google ferme chaque connexion Gemini Live au bout d'environ 10 minutes : le
  backend en rouvre une autre sans couper l'appel.
- Devant un jury, chaque prise de parole ouvre une nouvelle session Gemini : le délai
  réel et l'effet sur la limite gratuite restent à mesurer.
#   C a l l b a c k  
 