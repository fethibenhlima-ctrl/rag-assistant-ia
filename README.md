# 📚 Assistant documentaire RAG — Intelligence artificielle

Mini-projet *Prompt Engineering & Agentic IA* (5ᵉ année Génie Informatique DS).

Application de question-réponse fondée sur le **Retrieval-Augmented Generation** : elle répond
en français à partir d'un corpus de documents sur l'IA (LLM, RAG, transformeurs, ingénierie de
prompt) et cite les sources (document + page) utilisées.

## Corpus

4 articles de Wikipédia en français, exportés en PDF avec du texte extractible
(licence CC BY-SA 4.0). Les fichiers sont dans `data/corpus/` ; les liens d'origine
sont dans [`data/sources.json`](data/sources.json).

| Fichier | Article |
|---|---|
| `01_grand_modele_de_langage.pdf` | [Grand modèle de langage](https://fr.wikipedia.org/wiki/Grand_mod%C3%A8le_de_langage) |
| `02_generation_enrichissement_contextuel_rag.pdf` | [Génération à enrichissement contextuel](https://fr.wikipedia.org/wiki/G%C3%A9n%C3%A9ration_%C3%A0_enrichissement_contextuel) |
| `03_transformeur.pdf` | [Transformeur](https://fr.wikipedia.org/wiki/Transformeur) |
| `04_ingenierie_de_prompt.pdf` | [Ingénierie de prompt](https://fr.wikipedia.org/wiki/Ing%C3%A9nierie_de_prompt) |

Total : 4 documents, 38 pages (15 + 8 + 6 + 9), versions du 9 décembre 2026.

Pour re-télécharger le corpus : `python scripts/download_corpus.py --force`.

## Pipeline

| Étape | Implémentation | Fichier |
|---|---|---|
| 1. Loading | Parcours de `data/corpus/` (PDF, TXT, MD) | `rag_core/loader.py` |
| 2. Parsing & Preprocessing | PyMuPDF page par page ; suppression des appels de notes en exposant et des sections annexes (références, bibliographie, liens), normalisation Unicode, recollage des mots coupés, suppression des en-têtes/pieds répétés et numéros de page | `rag_core/loader.py` |
| 3. Chunking & Metadata | `RecursiveCharacterTextSplitter` (900 caractères, chevauchement 150) ; métadonnées : source, titre, page, index du chunk | `rag_core/chunking.py` |
| 4. Embeddings | Sentence Transformers `intfloat/multilingual-e5-small` (multilingue, 384 dim., CPU), vecteurs normalisés | `rag_core/embeddings.py` |
| 5. Indexing & Storage | ChromaDB persistant (`storage/chroma`), index HNSW cosinus | `rag_core/vectorstore.py` |
| 6. Retrieval | Vectorisation de la question, Top-k chunks les plus proches (k = 5 par défaut) | `rag_core/vectorstore.py` |
| 7. Context Augmentation | Prompt système + extraits numérotés `[n]` avec source/page + question | `rag_core/prompting.py` |
| 8. Answer Generation | LLM via l'API Groq (`openai/gpt-oss-120b` par défaut, modèle modifiable dans l'interface), citations `[n]` converties en sources | `rag_core/llm.py`, `rag_core/pipeline.py` |

### Fonctionnalités

- Interface Streamlit de type chat : question, réponse, sources (document + page).
- **Mode diagnostic** (barre latérale) : chunks récupérés avec score cosinus, chunks cités, prompt envoyé au LLM, temps de chaque étape.
- **Information insuffisante** : double garde-fou — si le meilleur chunk a un score inférieur au seuil (0,80 par défaut, calibré : questions du corpus 0,84–0,93, questions hors sujet 0,75–0,84), aucun appel au LLM ; sinon le prompt impose une phrase de refus quand le contexte ne contient pas la réponse.
- **Historique** conservé pendant la session, avec reformulation des questions de suivi (« et ses limites ? ») et export JSON.
- Réglages dans l'interface : modèle Groq, Top-k, seuil, reconstruction de l'index.

### Justification des choix techniques

- **PyMuPDF** : extraction rapide et fiable, numéros de page disponibles.
- **LangChain Text Splitters** : découpage récursif qui respecte paragraphes et phrases.
- **multilingual-e5-small** : bon modèle d'embeddings pour le français, léger (≈120 Mo), sans GPU.
- **ChromaDB** : vector store persistant sans serveur, filtrage par métadonnées.
- **Groq** : inférence gratuite et très rapide de modèles open-weight (gpt-oss, Qwen), sans installation locale. La liste des modèles est lue dynamiquement depuis l'API, car Groq retire régulièrement des modèles.
- **Streamlit** : interface en Python pur, gestion de session intégrée pour l'historique.

## Installation et lancement

Prérequis : Python 3.10 à 3.12 et une clé API Groq gratuite (https://console.groq.com/keys).

```bash
git clone <url-du-depot>
cd rag
python -m venv .venv
# Windows : .venv\Scripts\activate    |    Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # Windows : copy .env.example .env
# puis éditez .env et renseignez GROQ_API_KEY

python scripts/build_index.py # optionnel : l'application construit l'index au premier lancement
streamlit run app.py
```

L'application s'ouvre sur http://localhost:8501. Au premier lancement, le modèle d'embeddings
est téléchargé depuis Hugging Face (≈120 Mo).

### Évaluation

```bash
python scripts/evaluate.py
```

Lance les questions de `eval/questions.json` (8 sur le corpus, 4 hors corpus) et écrit `eval/results.md`
(tableau : réponse, sources, retrieval correct, refus correct, score, latence).

## Structure

```
app.py                  Interface Streamlit
rag_core/               Pipeline RAG (une étape par module)
scripts/                Téléchargement du corpus, indexation, évaluation
data/corpus/            Documents du corpus
data/sources.json       Références et liens des sources
eval/                   Questions de test et résultats
```

## Sécurité

La clé API est lue depuis `.env`, exclu du dépôt par `.gitignore`. Aucune clé n'est présente dans le code.
