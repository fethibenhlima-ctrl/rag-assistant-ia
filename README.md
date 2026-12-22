# 🤖 Assistant Agentic RAG multi-sources — Intelligence artificielle

Mini-projet *Prompt Engineering & Agentic IA* (5ᵉ année Génie Informatique DS, AU 2026/2027).

Ce dépôt fait évoluer l'assistant **RAG documentaire** du mini-projet précédent vers un système
**agentique multi-agent** (LangChain + LangGraph). Un **orchestrateur** sélectionne, interroge et combine trois
sources d'information de manière autonome, puis un **agent vérificateur** contrôle la réponse avant de l'afficher :

| Source | Agent | Contenu |
|---|---|---|
| 📄 Documents | Agent Documents | Retriever du projet RAG (ChromaDB + `multilingual-e5-small`) sur 4 articles Wikipédia FR (LLM, RAG, transformeur, ingénierie de prompt) |
| 🗄️ SQL | Agent SQL | Base SQLite en lecture seule : `organisations` → `modeles` → `resultats_benchmarks` (10 organisations, 30 LLM, 64 scores) ; Text-to-SQL avec jointures, filtres, agrégations et auto-correction |
| 🌐 Web | Agent Web | Tavily (si clé) ou DuckDuckGo (sans clé) ; titre + URL de chaque source consultée |
| 🔎 — | Agent Vérificateur (bonus) | Fact-checking de la réponse contre les sources (Reflection) ; demande une correction si besoin |

Le RAG classique du projet précédent est conservé (`app.py`, `rag_core/`) : il sert de référence « avant » dans
l'étude comparative.

## Architecture (architecture 2 : multi-agent)

```mermaid
flowchart TD
    U([Utilisateur]) --> G[🛡️ Garde-fou d'entrée<br/>règles, sans LLM]
    G -- bloquée --> F
    G --> P[🧭 Orchestrateur : planification<br/>LLM, sortie structurée]
    P -- hors périmètre / conversation --> F
    P -- "Send × N (parallèle)" --> D[📄 Agent Documents<br/>recherche → score ≥ seuil ?<br/>sinon reformulation]
    P --> S[🗄️ Agent SQL<br/>génère SQL → exécute en lecture seule<br/>erreur / 0 ligne → correction]
    P --> W[🌐 Agent Web<br/>recherche → aucun résultat ?<br/>reformulation]
    D & S & W --> R[🔁 Orchestrateur : revue<br/>échec → nouvelle requête ou autre agent<br/>tâche dépendante → enchaînement]
    R -- nouvelles tâches --> D & S & W
    R --> Y[✍️ Orchestrateur : synthèse<br/>citations D1 / S1 / W1]
    Y --> V[🔎 Agent Vérificateur<br/>affirmations étayées ?]
    V -- à corriger --> Y
    V --> F[📦 Finalisation<br/>sources, avertissements, mémoire]
    F --> U
```

- **Sélection dynamique** : l'orchestrateur (LLM, sortie JSON stricte) décide du périmètre, réécrit la question
  avec la mémoire, choisit le **sous-ensemble minimal** d'agents et leur rédige une requête adaptée.
- **Enchaînement** : une tâche qui dépend d'un résultat (ex. « le modèle trouvé dans la base ») est marquée
  `depends_on_results` ; elle est différée puis réécrite par la revue avec les valeurs concrètes
  (ex. SQL → « DeepSeek-R1 » → recherche Web « DeepSeek-R1 actualités »).
- **Combinaison** : les agents indépendants s'exécutent **en parallèle** (`Send` de LangGraph) ; la synthèse
  combine leurs résultats et cite chaque source.
- **Reformulation** : chaque agent reformule sa requête quand ses résultats sont insuffisants (score sous le
  seuil, erreur SQL, 0 ligne, aucun résultat Web) ; si la synthèse juge les extraits hors sujet, la revue
  reformule la recherche ou relance un autre agent avant de conclure à l'information insuffisante.
- **Reflection** : l'agent vérificateur (modèle différent : `qwen3.8-27b`) contrôle chaque affirmation ;
  si la réponse est « à corriger », l'orchestrateur la réécrit avec son retour (1 correction maximum),
  puis elle est revérifiée.

Le schéma du graphe compilé est aussi affiché dans l'interface (*Graphe LangGraph*).

### Gestion de l'état, de la mémoire, des erreurs et des limites

| Aspect | Mise en œuvre |
|---|---|
| État | `GraphState` (TypedDict) : question, plan, tâches, preuves, réponse, vérification, trace ; réducteurs dédiés (remise à zéro à chaque question) |
| Mémoire conversationnelle | `messages` persistés par thread avec le checkpointer LangGraph (`InMemorySaver`) ; les 4 derniers échanges sont injectés dans le planificateur, qui réécrit la question (« et sa licence ? » → « Quelle est la licence de Mixtral 8x7B ? ») ou répond directement aux questions sur la conversation |
| Erreurs | chaque agent est isolé (exception → statut `error` tracé, les autres agents continuent) ; retries automatiques sur les erreurs 429/5xx de Groq ; **modèle de secours** (`FALLBACK_MODEL`) quand le quota journalier d'un modèle est épuisé ; repli du planificateur sur tous les agents ; filet de sécurité global |
| Limites d'itération | 2 tours de délégation, 3 essais par agent, 1 correction après vérification, `recursion_limit` LangGraph, 4 tâches max par tour, délai max de 5 s par requête SQL |

### Garde-fous (guardrails)

1. **Entrée** (sans LLM) : longueur maximale, détection d'injection de prompt, demandes d'écriture en base,
   demandes de secrets.
2. **Périmètre** : l'orchestrateur refuse les demandes hors du domaine de l'IA sans appeler d'agent.
3. **SQL** : connexion SQLite `mode=ro` + `PRAGMA query_only`, validation (un seul `SELECT`/`WITH`, mots-clés
   interdits), `LIMIT` automatique, délai d'exécution maximal.
4. **Web** : contenus traités comme non fiables (extraits tronqués, instructions injectées neutralisées).
5. **Sortie** : citations inventées supprimées, vérificateur, avertissement si des affirmations restent non étayées.

### Traçabilité

Chaque étape produit un événement `{temps, nœud, agent, type (action / observation / décision / erreur),
contenu, données}` : requêtes envoyées à chaque agent, scores des extraits, SQL exécuté et aperçu du résultat,
URLs consultées, verdict du vérificateur. La trace, les sources citées et la consommation (appels LLM, tokens
d'entrée et de sortie par rôle) sont affichées sous chaque réponse et exportables en JSON.

### Choix des modèles (Groq, offre gratuite)

L'offre gratuite de Groq limite chaque modèle à environ **100 requêtes/jour** et **8 000 tokens/minute**.
Les rôles sont donc répartis sur plusieurs modèles, et les agents n'appellent le LLM que lorsqu'une décision
est nécessaire (génération SQL, reformulation après un échec) :

| Rôle | Modèle par défaut | Variable |
|---|---|---|
| Planification et revue | `openai/gpt-oss-20b` (raisonnement *low*) | `ORCHESTRATOR_MODEL` |
| Synthèse (identique au RAG classique) | `openai/gpt-oss-120b` | `SYNTHESIS_MODEL` |
| Agents SQL / reformulations | `openai/gpt-oss-20b` | `AGENT_MODEL` |
| Vérificateur | `qwen/qwen3.8-27b` | `VERIFIER_MODEL` |

## Base de données SQL

Scripts : [`data/sql/schema.sql`](data/sql/schema.sql) (tables, clés étrangères, contraintes `CHECK`),
[`data/sql/seed.sql`](data/sql/seed.sql) (données), [`scripts/build_db.py`](scripts/build_db.py) (création et
contrôle des clés étrangères). La base générée `data/sql/llm_ecosystem.db` est versionnée.

```
organisations (id, nom, pays, annee_fondation, type)
      1 ──── n
modeles (id, nom, organisation_id → organisations, date_sortie, annee, parametres_milliards,
         architecture, type_transformeur, contexte_tokens, licence, poids_ouverts)
      1 ──── n
resultats_benchmarks (id, modele_id → modeles, benchmark [MMLU | HumanEval | GSM8K], domaine, score)
```

Les valeurs sont indicatives, issues des rapports techniques et annonces publiques des éditeurs
(protocoles d'évaluation variables ; `NULL` = non divulgué).

## Installation et lancement

Prérequis : Python 3.10 à 3.12, une clé API Groq gratuite (https://console.groq.com/keys) et, en option,
une clé Tavily gratuite (https://app.tavily.com ; sans clé, la recherche Web passe par DuckDuckGo).

```bash
git clone <url-du-depot>
cd rag
python -m venv .venv
# Windows : .venv\Scripts\activate    |    Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # Windows : copy .env.example .env
# puis renseignez GROQ_API_KEY (et éventuellement TAVILY_API_KEY)

python scripts/build_db.py    # (re)crée la base SQL (déjà fournie)
python scripts/build_index.py # optionnel : l'index est construit au premier lancement

streamlit run app_agentic.py  # Agentic RAG  → http://localhost:8501
streamlit run app.py          # RAG classique (projet précédent)
```

Au premier lancement, le modèle d'embeddings est téléchargé depuis Hugging Face (≈120 Mo).

### Interface

`app_agentic.py` : chat avec mémoire, activation/désactivation de chaque agent et du vérificateur, progression
en direct des étapes, sources citées (extraits avec score, requête SQL, liens Web), trace détaillée,
consommation de tokens par rôle, nouvelle conversation et export JSON.

### Serveur MCP (bonus)

[`mcp_server.py`](mcp_server.py) expose les outils via le **Model Context Protocol** (SDK `mcp` v2) :
`search_documents`, `sql_schema`, `sql_query` (lecture seule), `web_search` et `ask_assistant` (système
multi-agent complet).

```bash
python mcp_server.py                 # transport stdio
python mcp_server.py --http          # transport HTTP streamable : http://127.0.0.1:8000/mcp
python scripts/mcp_client_demo.py    # client de démonstration : liste et appelle les outils
```

Pour l'utiliser depuis un client MCP (par exemple MCP Inspector), déclarez la commande
`<chemin>/.venv/Scripts/python <chemin>/mcp_server.py` (transport stdio).

## Tests et évaluation

```bash
python scripts/functional_tests.py   # 16 tests fonctionnels → eval/functional_tests.md
python scripts/compare.py            # RAG classique vs Agentic RAG → eval/comparison/results.json
python scripts/report_comparison.py  # tableaux + graphiques → eval/comparison/comparison.md
python scripts/evaluate.py           # évaluation du RAG classique (projet précédent)
```

`compare.py` enregistre chaque résultat au fil de l'eau et reprend là où il s'était arrêté : il peut être
relancé si le quota Groq est atteint.

### Résultats obtenus

- **Tests fonctionnels : 16/16 réussis** ([`eval/functional_tests.md`](eval/functional_tests.md)).
- **Étude comparative** ([`eval/comparison/comparison.md`](eval/comparison/comparison.md)) :

| Jeu de questions | Système | Correctes | Latence moy. / méd. | Appels LLM / q | Tokens / q |
|---|---|---|---|---|---|
| Sources identiques (16) | RAG classique | 88 % | 1,0 s / 0,9 s | 0,9 | 1 291 |
| Sources identiques (16) | Agentic (documents seuls) | 100 % | 8,1 s / 4,4 s | 3,3 | 6 133 |
| SQL / Web / mixtes (10) | RAG classique | 0 % | 0,8 s / 0,7 s | 1,0 | 1 329 |
| SQL / Web / mixtes (10) | Agentic (3 sources) | 100 % | 5,4 s / 4,3 s | 4,0 | 5 343 |

Le rapport complet (architecture, agents, tests, analyse critique) est dans [`docs/rapport.md`](docs/rapport.md).

## Structure

```
app_agentic.py          Interface Streamlit de l'Agentic RAG
app.py                  Interface du RAG classique (projet précédent)
mcp_server.py           Serveur MCP (bonus)
agentic/
  config.py             Paramètres (modèles par rôle, limites, sources)
  llm.py                Fabrique ChatGroq, comptage des tokens, sorties structurées
  tools.py              Outils Documents / SQL (lecture seule) / Web
  guardrails.py         Garde-fous d'entrée, SQL, Web et sortie
  prompts.py            Prompts de l'orchestrateur et des agents
  agents.py             Agents Documents, SQL, Web (sous-graphes LangGraph) et Vérificateur
  graph.py              Graphe de l'orchestrateur (planification, délégation, revue, synthèse, vérification)
  service.py            Façade : question → réponse, sources, trace, tokens, latence
rag_core/               Pipeline RAG du projet précédent (réutilisé par l'agent Documents)
data/corpus/            Corpus documentaire
data/sql/               Schéma, données et base SQLite
scripts/                Construction de la base et de l'index, tests, comparaison, démo MCP
eval/                   Questions, résultats des tests fonctionnels et de l'étude comparative
```

## Sécurité

Les clés API sont lues depuis `.env`, exclu du dépôt par `.gitignore`. La base SQL est ouverte en lecture
seule et toute requête générée est validée avant exécution.
