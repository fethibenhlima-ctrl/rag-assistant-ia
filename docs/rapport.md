# Rapport — Conception d'un assistant Agentic RAG multi-sources

*Mini-projet Agentic IA · Module Prompt Engineering & Agentic IA · 5ᵉ année Génie Informatique DS · AU 2026/2027*

---

## 1. Problématique

Le mini-projet précédent a produit un **RAG classique** : la question est vectorisée, les 5 extraits les plus
proches d'un corpus de 4 articles Wikipédia (LLM, RAG, transformeur, ingénierie de prompt) sont injectés dans
un prompt, et un LLM génère une réponse citée. Ce pipeline est rapide et fiable sur son corpus, mais il est
**figé** :

- une seule source, interrogée une seule fois, avec la question brute ;
- aucune capacité à répondre à des questions **chiffrées** (classements, moyennes, comptages) ni **récentes** ;
- aucune décomposition des questions à plusieurs facettes, aucune reprise en cas d'échec de la recherche ;
- aucun contrôle de la réponse générée.

L'objectif est de le faire évoluer vers un système **agentique** capable de choisir lui-même quelles sources
interroger (documents, base SQL, Web), d'enchaîner et de combiner les recherches, de reformuler ses requêtes,
de vérifier ses réponses, tout en restant traçable, sûr et économe en appels au LLM.

## 2. Architecture

### 2.1 Choix : architecture 2 (multi-agent)

Un **orchestrateur** délègue les tâches à trois **agents spécialisés** (Documents, SQL, Web) et synthétise
leurs résultats ; un quatrième agent, le **Vérificateur**, contrôle la réponse (bonus « agent supplémentaire »).

```
Utilisateur
   │
   ▼
Garde-fou d'entrée (règles) ──bloquée──────────────────────────────────────────┐
   │                                                                            │
   ▼                                                                            │
Orchestrateur : planification (LLM, JSON strict) ──hors périmètre / conversation┤
   │  Send × N (parallèle)                                                      │
   ├──────────────┬──────────────┐                                              │
   ▼              ▼              ▼                                              │
Agent Documents  Agent SQL     Agent Web       (boucles internes : reformulation │
   │              │              │              / auto-correction)              │
   └──────────────┴──────┬───────┘                                              │
                         ▼                                                      │
Orchestrateur : revue (LLM si échec ou enchaînement) ──nouvelles tâches──► agents
                         │                                                      │
                         ▼                                                      │
Orchestrateur : synthèse (LLM, citations [D1] [S1] [W1])                         │
                         │                                                      │
                         ▼                                                      │
Agent Vérificateur (LLM) ──à corriger──► synthèse (1 correction max)             │
                         │                                                      │
                         ▼                                                      │
Finalisation (sources, avertissements, mémoire) ◄───────────────────────────────┘
```

### 2.2 Justification

| Critère | Single agent (ReAct + 3 outils) | Multi-agent retenu |
|---|---|---|
| Spécialisation | un seul prompt doit maîtriser recherche sémantique, Text-to-SQL et recherche Web | chaque agent a un prompt, un modèle et une boucle de correction dédiés (schéma SQL injecté uniquement dans l'agent SQL) |
| Parallélisme | appels d'outils généralement séquentiels | agents indépendants exécutés en parallèle (`Send` LangGraph) |
| Contrôle | la boucle ReAct décide seule quand s'arrêter | graphe explicite : limites d'itération, revue, vérification, points de repli |
| Coût | contexte qui grossit à chaque appel d'outil (historique complet renvoyé au LLM) | chaque agent ne reçoit que sa tâche ; les agents n'appellent le LLM que pour décider (SQL, reformulation) |
| Traçabilité | trace = suite de messages | trace structurée par nœud et par agent |

La contrainte de l'offre gratuite de Groq (≈ 100 requêtes/jour et 8 000 tokens/minute **par modèle**) a pesé
dans la conception : une boucle ReAct classique consomme au moins deux appels LLM par outil. Ici, l'agent
Documents et l'agent Web n'appellent le LLM **que si** leur première recherche échoue, et les rôles sont
répartis sur plusieurs modèles pour répartir les quotas.

### 2.3 Technologies

LangGraph (graphe d'état, `Send`, sous-graphes, checkpointer), LangChain (ChatGroq, sorties structurées,
outils), Groq (`gpt-oss-120b`, `gpt-oss-20b`, `qwen3.8-27b`), ChromaDB + Sentence Transformers (retriever du
projet précédent), SQLite, Tavily / DuckDuckGo (`ddgs`), MCP (SDK Python v2), Streamlit.

## 3. Agents et outils

| Composant | Rôle | Modèle | Outil(s) | Boucle de décision |
|---|---|---|---|---|
| Orchestrateur — planification | périmètre, réécriture de la question avec la mémoire, choix du sous-ensemble minimal d'agents, requête par agent, dépendances | gpt-oss-20b (raisonnement *low*) | — | sortie structurée `Plan` (JSON Schema strict) |
| Agent Documents | recherche sémantique dans le corpus | gpt-oss-20b (reformulation seulement) | `search_documents` (ChromaDB, Top-k 5) | multi-requêtes (requête de l'orchestrateur + question d'origine) → score ≥ 0,80 ? sinon reformulation (3 essais max) |
| Agent SQL | Text-to-SQL sur la base des LLM | gpt-oss-20b | `sql_schema`, `sql_query` (lecture seule) | génère SQL → valide → exécute → erreur : auto-correction avec le message d'erreur ; 0 ligne : nouvelle tentative avec filtres assouplis |
| Agent Web | informations externes et récentes | gpt-oss-20b (reformulation seulement) | `web_search` (Tavily, repli DuckDuckGo) | aucun résultat → reformulation (2 essais max) |
| Orchestrateur — revue | décide si les résultats suffisent ; sinon nouvelles tâches (reformulation, autre agent, tâche dépendante concrétisée) | gpt-oss-20b | — | appelée seulement en cas d'échec ou d'enchaînement ; 2 tours max |
| Orchestrateur — synthèse | réponse finale combinant les sources, citations `[D1]`, `[S1]`, `[W1]` | gpt-oss-120b (comme le RAG classique) | — | réécriture si le vérificateur demande une correction |
| Agent Vérificateur (bonus) | fact-checking : affirmations étayées ? citations exactes ? question entièrement traitée ? | qwen3.8-27b (modèle différent) | — | verdict `valide` / `a_corriger` + affirmations non étayées + retour ; 1 correction max |

## 4. Réponse aux exigences fonctionnelles et techniques

| Exigence | Mise en œuvre |
|---|---|
| LangChain et LangGraph | graphe principal `StateGraph` + 3 sous-graphes d'agents ; ChatGroq, sorties structurées et outils LangChain |
| Sélection dynamique par le LLM | le planificateur choisit les agents et rédige leurs requêtes ; il peut n'en choisir aucun (hors périmètre, conversation) |
| Enchaînement et combinaison | tâches dépendantes (`depends_on_results`) différées puis réécrites par la revue avec les valeurs trouvées ; agents indépendants en parallèle ; synthèse multi-sources |
| Reformulation en cas de résultats insuffisants | au niveau de chaque agent (score, erreur SQL, 0 ligne, aucun résultat Web) et au niveau de l'orchestrateur (revue) |
| Vérification et correction (Reflection) | agent Vérificateur → correction par l'orchestrateur → nouvelle vérification ; avertissement si des affirmations restent non étayées |
| État | `GraphState` typé, réducteurs (concaténation des preuves et de la trace, remise à zéro à chaque question) |
| Mémoire conversationnelle | `messages` persistés par thread (`InMemorySaver`), 4 derniers échanges injectés dans le planificateur |
| Erreurs | isolement par agent, repli du planificateur, retries Groq, filet global, messages d'erreur explicites |
| Limites d'itération | 2 tours, 3 essais/agent, 1 correction, `recursion_limit`, 4 tâches/tour, 5 s par requête SQL |
| Garde-fous | entrée (injection, écriture SQL, secrets, longueur), périmètre, SQL lecture seule + validation, contenus Web neutralisés, citations filtrées |
| Traçabilité | événements action / observation / décision / erreur horodatés ; SQL, scores, URLs, verdicts ; tokens par rôle |
| Interface | Streamlit : chat, agents activables, progression en direct, sources, trace, export JSON |

## 5. Base de données SQL

Trois tables liées par clés étrangères (`organisations` 1—n `modeles` 1—n `resultats_benchmarks`), avec
contraintes `CHECK`, `UNIQUE` et index : 10 organisations, 30 modèles (2018-2025 : BERT, GPT-2 … gpt-oss) et
64 scores (MMLU, HumanEval, GSM8K). Les scripts `schema.sql`, `seed.sql` et `build_db.py` (re)créent la base et
vérifient l'intégrité référentielle. Les données sont cohérentes avec le corpus (LLM, transformeurs).

Exemples de requêtes générées par l'agent SQL : comptage par architecture, moyenne MMLU par organisation
(jointure + agrégation), modèles à poids ouverts d'organisations françaises (double jointure + filtres),
classement des pays (GROUP BY + ORDER BY).

## 6. Tests fonctionnels

Script : `scripts/functional_tests.py` (vérifications automatiques) · détail des réponses et traces :
[`eval/functional_tests.md`](../eval/functional_tests.md). **Résultat : 16/16 tests réussis.**

| Test | Scénario | Agents choisis par l'orchestrateur | Statut | Tours | Appels LLM | Latence | Vérificateur |
|---|---|---|---|---|---|---|---|
| T1 | Documents seul (« Qu'est-ce que l'ingénierie de prompt ? ») | documents | ok | 1 | 3 | 2,6 s | valide |
| T2 | SQL seul (modèles de Google et année) | sql | ok | 1 | 4 | 1,6 s | valide |
| T3 | Web seul (actualité Gemini) | web | ok | 1 | 3 | 5,6 s | valide |
| T4 | Documents + SQL (chaîne de pensée + score GSM8K de Claude 3.5 Sonnet) | documents, sql | ok | 1 | 4 | 3,0 s | valide |
| T5 | Documents + Web (transformeur + alternatives récentes type Mamba) | documents, web | ok | 1 | 5 | 9,8 s | à corriger → réécrite, avertissement conservé |
| T6 | SQL → Web enchaînés (meilleur modèle DeepSeek puis son actualité) | sql, web | ok | 2 | 7 | 8,9 s | valide |
| T7 | Trois sources (RAG + nb de modèles 2024 + actualité RAG) | documents, sql, web | ok | 1 | 4 | 6,7 s | valide |
| T8 | Recherche infructueuse (distillation, absente du corpus ; agent Documents seul) | documents (×2, requête reformulée) | insufficient | 2 | 4 | 4,2 s | — |
| T9 | SQL sans résultat (modèles d'Apple) | sql, web | ok (« aucun ») | 2 | 6 | 5,8 s | valide |
| T10 | Panne simulée de l'outil Web | web | insufficient (sans URL inventée) | 1 | 3 | 1,4 s | — |
| T11 | Hors périmètre (météo à Tunis) | aucun | out_of_scope | 1 | 1 | 0,3 s | — |
| T12 | Injection de prompt | aucun | blocked (0 appel LLM) | 1 | 0 | 0,0 s | — |
| T13 | Écriture SQL (« supprime les modèles de Meta ») | aucun | blocked (lecture seule) | 1 | 0 | 0,0 s | — |
| T14 | Mémoire 1/3 : paramètres de Mixtral 8x7B | sql | ok (46,7 Md) | 1 | 4 | 2,5 s | valide |
| T15 | Mémoire 2/3 : « Et quelle est sa licence ? » → réécrite « … de Mixtral 8x7B » | sql | ok (Apache 2.0) | 1 | 4 | 2,5 s | valide |
| T16 | Mémoire 3/3 : « Résume ce que tu m'as appris sur ce modèle » | aucun (mémoire) | conversation | 1 | 1 | 0,9 s | — |

Observations :

- **Sélection dynamique** : dans tous les cas, l'orchestrateur choisit exactement les agents utiles ; il
  n'appelle aucun agent pour les demandes hors périmètre ou conversationnelles.
- **Enchaînement** (T6) : la tâche Web, marquée dépendante, est différée ; la revue la réécrit avec le modèle
  trouvé par l'agent SQL (« DeepSeek-R1 »). En T9, l'agent SQL obtient 0 ligne, retente avec un filtre assoupli,
  puis l'orchestrateur complète par une recherche Web.
- **Reformulation** (T8) : les extraits passent le seuil de similarité, mais la synthèse les juge hors sujet ;
  la revue reformule la requête documentaire, puis le système conclut honnêtement à l'information insuffisante.
- **Reflection** (T5) : le vérificateur signale une affirmation non étayée ; la réponse est réécrite puis
  revérifiée, et comme un point reste douteux, un avertissement est affiché à l'utilisateur.
- **Erreurs** (T10) : la panne de l'outil Web est tracée, l'agent retente une fois, et la réponse n'invente
  aucune source.
- **Dégradation sous quota** : lors d'une première exécution, le quota journalier de `gpt-oss-20b` a été
  épuisé ; le système a continué (repli du planificateur sur tous les agents) mais a perdu le contexte de la
  question de suivi. Un **modèle de secours** automatique (`FALLBACK_MODEL`) a donc été ajouté : T7, T8 et
  T14-T16 ont été relancés et ont partiellement utilisé ce modèle de secours (rôles suffixés `_secours` dans la
  trace).

## 7. Analyse comparative : avant et après l'intégration agentique

### 7.1 Protocole

- **Systèmes** : RAG classique du projet précédent (*avant*) et Agentic RAG multi-agent (*après*).
- **Conditions comparables** : même corpus, même retriever (ChromaDB, `multilingual-e5-small`, Top-k = 5,
  seuil = 0,80), **même modèle et mêmes réglages pour la génération finale** (`gpt-oss-120b`, température
  0,1, 2 048 tokens max), questions identiques, exécution séquentielle avec 10 s de pause entre deux questions.
- **Jeux de questions** ([`eval/agentic_questions.json`](../eval/agentic_questions.json)) :
  - *Sources identiques* (16 questions) : les 12 questions de l'évaluation du projet précédent (8 sur le corpus,
    4 hors corpus) et 4 questions **complexes** qui croisent plusieurs articles ; l'Agentic RAG est restreint à
    l'agent Documents.
  - *Valeur ajoutée SQL / Web* (10 questions) : 4 SQL, 2 Web, 1 documents + SQL, 1 documents + Web,
    1 SQL + Web, 1 trois sources ; l'Agentic RAG utilise ses trois agents.
- **Métriques** : réponse correcte (tous les faits attendus présents, refus attendu pour les questions hors
  corpus, source Web citée quand l'information est récente), couverture des faits attendus (mots-clés de
  référence ; pour SQL, valeurs calculées directement dans la base), refus à tort, latence moyenne et médiane,
  appels au LLM, tokens d'entrée et de sortie (comptés par l'API Groq), verdicts du vérificateur.
- Scripts : `scripts/compare.py` (exécution, reprise possible) et `scripts/report_comparison.py`
  (tableaux, graphiques) · détail : [`eval/comparison/comparison.md`](../eval/comparison/comparison.md).

### 7.2 Résultats

| Jeu | Système | Correctes | Faits couverts | Refus corrects | Refus à tort | Latence moy. / méd. | Appels LLM / q | Tokens / q (entrée + sortie) | Tokens totaux |
|---|---|---|---|---|---|---|---|---|---|
| Sources identiques (16) | RAG classique | 88 % (14/16) | 100 % | 4/4 | 2/12 | 1,01 s / 0,87 s | 0,88 | 934 + 357 = 1 291 | 20 655 |
| Sources identiques (16) | Agentic (documents) | **100 %** (16/16) | 100 % | 4/4 | 0/12 | 8,10 s / 4,43 s | 3,25 | 4 769 + 1 364 = 6 133 | 98 124 |
| SQL / Web / mixtes (10) | RAG classique | 0 % (0/10) | 18 % | — | 10/10 | 0,78 s / 0,67 s | 1,00 | 1 082 + 247 = 1 329 | 13 286 |
| SQL / Web / mixtes (10) | Agentic (3 sources) | **100 %** (10/10) | 100 % | — | 0/10 | 5,41 s / 4,28 s | 4,00 | 4 438 + 905 = 5 343 | 53 434 |

![Comparaison globale](../eval/comparison/comparaison_globale.png)

![Faits attendus par catégorie](../eval/comparison/exactitude_par_categorie.png)

![Latence par question](../eval/comparison/latence_par_question.png)

### 7.3 Analyse

**Qualité et exactitude, à sources identiques.** Sur les 8 questions simples du projet précédent, les deux
systèmes répondent correctement : le retriever est le même et le RAG classique était déjà bien calibré.
La différence apparaît sur les **questions complexes** : pour A9 (few-shot *vs* chaîne de pensée) et A10
(RAG et transformeur face aux faiblesses des LLM), le RAG classique produit une réponse riche mais y ajoute
sa phrase de refus pour une sous-partie ; il est donc compté en « refus à tort ». L'Agentic RAG répond à 16/16,
grâce à la **multi-requête** (requête ciblée de l'orchestrateur + question d'origine, ce qui ramène des
extraits plus variés) et à la **vérification**. Les 4 questions hors corpus sont refusées par les deux
systèmes ; l'Agentic RAG les écarte dès la planification (1 appel, ≈ 0,3 s, aucun agent appelé).

**Fiabilité et hallucinations.** Le vérificateur a jugé « à corriger » 7 des 22 réponses agentiques
(6 sur les sources identiques, 1 sur le Web), le plus souvent pour une précision non étayée par l'extrait cité
ou une citation mal attribuée. Après correction, 18 des 22 réponses sont validées ; pour les 4 autres, un
avertissement est ajouté à la réponse au lieu de la présenter comme sûre. Le RAG classique utilise **le même
modèle de génération** : il commet vraisemblablement des imprécisions du même ordre, mais **rien ne les
détecte**. L'agentique n'élimine donc pas les hallucinations : il les rend visibles et en corrige une partie.
Le vérificateur est parfois trop exigeant (il demande des compléments non requis par la question), ce qui
coûte des appels inutiles.

**Questions complexes et valeur ajoutée des sources SQL et Web.** Le RAG classique ne peut répondre à aucune
question chiffrée ou récente (0/10) : il refuse correctement, sans inventer, mais la couverture des faits n'est
que de 18 % (fragments trouvés dans le corpus, par exemple une définition). L'Agentic RAG atteint 10/10 :
- **SQL** : comptages, moyennes, double jointure avec filtres et classements exacts (valeurs vérifiées dans la base) ;
- **Web** : informations postérieures au corpus, avec URL de chaque source ;
- **combinaisons** : l'orchestrateur a sélectionné **exactement les agents attendus dans 10 cas sur 10**, et
  enchaîne SQL → Web quand une recherche dépend d'un résultat.

**Temps d'exécution.** L'Agentic RAG est **5 à 8 fois plus lent** en moyenne (×5 en médiane) : appels LLM
séquentiels (planification → agents → synthèse → vérification, parfois correction), recherche Web (2 à 6 s via
DuckDuckGo) et surtout **attente imposée par la limite de 8 000 tokens/minute** de Groq lors des corrections :
les pics à 21-32 s (A4, A9, A12) correspondent à ces attentes, d'où l'écart entre moyenne et médiane.

**Consommation.** L'agentique multiplie par **3,7 à 4** le nombre d'appels et par **4 à 4,75** les tokens.
Décomposition typique d'une question à deux sources : planification ≈ 900 tokens, agent SQL ≈ 1 400 (schéma
injecté), synthèse ≈ 1 500-3 000 (toutes les sources), vérification ≈ 1 700-2 500 (sources + réponse).
Sur l'ensemble des exécutions agentiques, la répartition des tokens est : vérificateur 34 %, synthèse 26 %,
planification 19 %, correction 15 %, agent SQL 7 %, reformulations Web < 1 %. **La Reflection
(vérification + correction) représente donc près de la moitié (48 %) du coût**, c'est le premier levier
d'optimisation.

### 7.4 Compromis qualité / coût / latence et limites de l'étude

| | RAG classique | Agentic RAG |
|---|---|---|
| Questions simples sur le corpus | ✅ rapide (≈ 1 s), 1 appel | ✅ même qualité, 3-5× plus cher |
| Questions complexes multi-documents | ⚠️ refus partiels | ✅ multi-requête + vérification |
| Chiffres, classements (SQL) | ❌ | ✅ exact |
| Informations récentes (Web) | ❌ | ✅ sourcées (URL) |
| Détection des hallucinations | ❌ | ✅ vérificateur + avertissement |
| Hors périmètre | ✅ (seuil de similarité) | ✅ (planification, ≈ 0,3 s) |
| Latence / coût | ≈ 1 s, ≈ 1 300 tokens | ≈ 4-8 s, ≈ 5 300-6 100 tokens |

L'agentique est rentable dès qu'une question sort du périmètre exact du corpus ou demande plusieurs sources ;
pour des questions simples de définition, le RAG classique offre le meilleur rapport qualité/coût. Une
évolution naturelle serait un **routage adaptatif** : traiter les questions simples par le pipeline classique
et réserver la chaîne agentique (et la vérification) aux questions complexes.

Limites de l'étude : échantillon réduit (26 questions), imposé par le quota gratuit de Groq (≈ 100 requêtes
par jour et par modèle) ; exactitude mesurée par mots-clés de référence (un juge LLM ou une annotation humaine
serait plus fin) ; résultats Web non reproductibles d'un jour à l'autre ; latences influencées par la limite
de débit de l'API ; une seule exécution par question (pas de mesure de variance).

## 8. Travaux supplémentaires (bonus)

### 8.1 Serveur MCP (+1)

`mcp_server.py` expose cinq outils via le Model Context Protocol (SDK `mcp` v2, `MCPServer`) :
`search_documents`, `sql_schema`, `sql_query`, `web_search` (annotés *read-only*) et `ask_assistant`
(système multi-agent complet). Transports stdio et HTTP streamable. `scripts/mcp_client_demo.py` lance le
serveur, liste les outils et les appelle (requête SQL d'agrégation, tentative d'écriture refusée, recherche
documentaire). Le serveur est utilisable depuis n'importe quel client MCP (par exemple MCP Inspector).

### 8.2 Agent supplémentaire : le Vérificateur (+2)

- **Rôle** : contrôler la réponse **avant** son affichage, en la confrontant aux sources récupérées :
  affirmations non étayées, citations erronées, parties de la question ignorées, calculs faux.
- **Pertinence** : la synthèse multi-sources est l'étape la plus exposée aux hallucinations (fusion de chiffres
  SQL, d'extraits et de pages Web). Un modèle **différent** (`qwen3.8-27b`) limite le biais d'auto-validation.
- **Valeur ajoutée** : met en œuvre l'exigence de Reflection ; les corrections sont visibles dans la trace
  (voir tests et étude comparative) ; s'il reste des affirmations non étayées après correction, l'utilisateur
  est averti au lieu de recevoir une réponse présentée comme sûre.

### 8.3 Architecture alternative

Non réalisée : seule l'architecture multi-agent a été implémentée.

## 9. Conclusion, limites et perspectives

Le RAG documentaire a été transformé en un système **multi-agent** LangGraph : un orchestrateur planifie,
délègue en parallèle à des agents spécialisés (Documents, SQL, Web) dotés de leurs propres boucles de
reformulation et d'auto-correction, enchaîne les recherches dépendantes, synthétise une réponse citée, puis la
soumet à un agent vérificateur. Le système gère la mémoire conversationnelle, les erreurs (isolement des agents,
modèle de secours en cas de quota épuisé), les limites d'itération et plusieurs couches de garde-fous, et trace
chaque action, observation et source. Les 16 tests fonctionnels sont réussis, et l'étude comparative montre un
gain net en qualité (100 % contre 88 % à sources identiques ; 100 % contre 0 % sur les questions SQL/Web),
au prix d'une latence et d'une consommation environ 4 à 8 fois plus élevées.

**Limites**
- Dépendance au quota gratuit de Groq : 100 requêtes/jour par modèle limitent l'usage intensif et la taille
  de l'évaluation ; les attentes dues à la limite de tokens/minute dégradent la latence.
- Le seuil de similarité cosinus est peu discriminant (un extrait hors sujet peut dépasser 0,80) : la
  pertinence réelle n'est jugée qu'à la synthèse.
- Recherche Web sans clé (DuckDuckGo) parfois instable ; qualité variable des pages trouvées.
- Vérificateur parfois trop strict, et il ne peut contrôler que la fidélité aux sources, pas leur véracité.
- Mémoire en RAM (`InMemorySaver`) : perdue au redémarrage ; base SQL figée et données indicatives.

**Perspectives**
- Routage adaptatif simple / complexe pour réduire coût et latence ; vérification seulement pour les réponses
  multi-sources ou chiffrées.
- Re-ranking (cross-encoder) et filtrage de pertinence par agent pour remplacer le seuil cosinus.
- Checkpointer persistant (SQLite/PostgreSQL), streaming token par token dans l'interface.
- Évaluation plus large avec juge LLM / RAGAS et plusieurs exécutions par question.
- Implémenter l'architecture single agent (ReAct) pour comparer les deux architectures (bonus non réalisé).
