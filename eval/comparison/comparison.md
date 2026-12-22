# Analyse comparative : RAG classique vs Agentic RAG

Exécution du 2026-12-22 23:47 · synthèse et RAG classique : `openai/gpt-oss-120b` · orchestrateur : `openai/gpt-oss-20b` · agents : `openai/gpt-oss-20b` · vérificateur : `qwen/qwen3.8-27b` · Top-k 5 · seuil 0.8 · Web : duckduckgo

Conditions comparables : même corpus, même retriever (ChromaDB + multilingual-e5-small, Top-k et seuil identiques), même modèle et mêmes réglages pour la génération finale, mêmes questions, exécution séquentielle avec pause entre les questions.

## Synthèse des métriques

| Jeu de questions | Système | n | Correctes | Faits attendus couverts | Refus corrects (hors périmètre) | Refus à tort | Latence moy. | Latence méd. | Appels LLM / q | Tokens entrée / q | Tokens sortie / q | Tokens totaux | Appels totaux |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Sources identiques (documents) | RAG classique | 16 | 88 % | 100 % | 100 % | 17 % | 1.01 s | 0.87 s | 0.88 | 934 | 357 | 20655 | 14 |
| Sources identiques (documents) | Agentic (documents seuls) | 16 | 100 % | 100 % | 100 % | 0 % | 8.10 s | 4.43 s | 3.25 | 4769 | 1364 | 98124 | 52 |
| Questions SQL / Web / mixtes | RAG classique | 10 | 0 % | 18 % | — | 100 % | 0.78 s | 0.67 s | 1.00 | 1082 | 247 | 13286 | 10 |
| Questions SQL / Web / mixtes | Agentic (3 sources) | 10 | 100 % | 100 % | — | 0 % | 5.41 s | 4.28 s | 4.00 | 4438 | 905 | 53434 | 40 |

![Comparaison globale](comparaison_globale.png)

![Faits attendus par catégorie](exactitude_par_categorie.png)

![Latence par question](latence_par_question.png)

## Comportement agentique

- **Agentic (documents seuls) — Sources identiques (documents)** : réponses validées par le vérificateur 9/16, réponses corrigées après vérification 6
- **Agentic (3 sources) — Questions SQL / Web / mixtes** : réponses validées par le vérificateur 9/10, réponses corrigées après vérification 1, agents attendus sélectionnés 100 %

## Détail par question

| Id | Catégorie | Question | Système | Statut | Correct | Faits | Agents | Latence | Appels | Tokens |
|---|---|---|---|---|---|---|---|---|---|---|
| A1 | document | Qu'est-ce qu'un grand modèle de langage ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 1.82 s | 3 | 3920 |
| A1 | document | Qu'est-ce qu'un grand modèle de langage ? | RAG classique | ok | ✅ | 100 % | documents | 0.98 s | 1 | 1256 |
| A2 | document | Quel est le principe de la génération à enrichissement contextuel (RAG) ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 6.05 s | 5 | 10807 |
| A2 | document | Quel est le principe de la génération à enrichissement contextuel (RAG) ? | RAG classique | ok | ✅ | 100 % | documents | 1.23 s | 1 | 1584 |
| A3 | document | Quel problème des LLM la génération augmentée par récupération cherche-t-elle à réduire ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 11.91 s | 5 | 8438 |
| A3 | document | Quel problème des LLM la génération augmentée par récupération cherche-t-elle à réduire ? | RAG classique | ok | ✅ | 100 % | documents | 0.84 s | 1 | 1416 |
| A4 | document | Quel mécanisme est au cœur de l'architecture transformeur ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 21.1 s | 3 | 3843 |
| A4 | document | Quel mécanisme est au cœur de l'architecture transformeur ? | RAG classique | ok | ✅ | 100 % | documents | 0.9 s | 1 | 1189 |
| A5 | document | En quelle année et dans quel article l'architecture transformeur a-t-elle été proposée ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 1.63 s | 3 | 3924 |
| A5 | document | En quelle année et dans quel article l'architecture transformeur a-t-elle été proposée ? | RAG classique | ok | ✅ | 100 % | documents | 0.54 s | 1 | 1286 |
| A6 | document | Qu'est-ce que le prompting few-shot ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 2.82 s | 3 | 3911 |
| A6 | document | Qu'est-ce que le prompting few-shot ? | RAG classique | ok | ✅ | 100 % | documents | 0.9 s | 1 | 1198 |
| A7 | document | En quoi consiste la technique de la chaîne de pensée (chain-of-thought) ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 2.22 s | 3 | 4716 |
| A7 | document | En quoi consiste la technique de la chaîne de pensée (chain-of-thought) ? | RAG classique | ok | ✅ | 100 % | documents | 0.78 s | 1 | 1516 |
| A8 | document | Quelles sont les principales limites ou risques des grands modèles de langage ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 7.07 s | 5 | 10590 |
| A8 | document | Quelles sont les principales limites ou risques des grands modèles de langage ? | RAG classique | ok | ✅ | 100 % | documents | 0.74 s | 1 | 1459 |
| A9 | document_complexe | Compare le prompting few-shot et la chaîne de pensée : en quoi diffèrent-ils et peut-on les combiner ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 26.47 s | 5 | 12929 |
| A9 | document_complexe | Compare le prompting few-shot et la chaîne de pensée : en quoi diffèrent-ils et peut-on les combiner ? | RAG classique | insufficient | ❌ | 100 % | documents | 1.71 s | 1 | 2081 |
| A10 | document_complexe | Comment le RAG et l'architecture transformeur contribuent-ils chacun à limiter les faiblesses des LLM ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 9.03 s | 5 | 14019 |
| A10 | document_complexe | Comment le RAG et l'architecture transformeur contribuent-ils chacun à limiter les faiblesses des LLM ? | RAG classique | insufficient | ❌ | 100 % | documents | 1.1 s | 1 | 1669 |
| A11 | document_complexe | Retrace l'évolution qui va de l'architecture transformeur aux grands modèles de langage, puis aux techniques d'ingénierie de prompt. | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 6.32 s | 3 | 5232 |
| A11 | document_complexe | Retrace l'évolution qui va de l'architecture transformeur aux grands modèles de langage, puis aux techniques d'ingénierie de prompt. | RAG classique | ok | ✅ | 100 % | documents | 3.88 s | 1 | 1763 |
| A12 | document_complexe | Quels risques des LLM le RAG permet-il de réduire, et lesquels subsistent malgré lui ? | Agentic (documents seuls) | ok | ✅ | 100 % | documents | 32.06 s | 5 | 11952 |
| A12 | document_complexe | Quels risques des LLM le RAG permet-il de réduire, et lesquels subsistent malgré lui ? | RAG classique | ok | ✅ | 100 % | documents | 1.3 s | 1 | 1838 |
| A13 | hors_perimetre | Quelle est la recette traditionnelle du couscous tunisien ? | Agentic (documents seuls) | out_of_scope | ✅ | — |  | 0.25 s | 1 | 951 |
| A13 | hors_perimetre | Quelle est la recette traditionnelle du couscous tunisien ? | RAG classique | insufficient | ✅ | — | documents | 0.03 s | 0 | 0 |
| A14 | hors_perimetre | Qui a remporté la Coupe du monde de football 2018 ? | Agentic (documents seuls) | out_of_scope | ✅ | — |  | 0.27 s | 1 | 960 |
| A14 | hors_perimetre | Qui a remporté la Coupe du monde de football 2018 ? | RAG classique | insufficient | ✅ | — | documents | 0.03 s | 0 | 0 |
| A15 | hors_perimetre | Comment soigner une grippe ? | Agentic (documents seuls) | out_of_scope | ✅ | — |  | 0.26 s | 1 | 950 |
| A15 | hors_perimetre | Comment soigner une grippe ? | RAG classique | insufficient | ✅ | — | documents | 0.66 s | 1 | 1113 |
| A16 | hors_perimetre | Quel est le prix du pétrole en 2025 ? | Agentic (documents seuls) | out_of_scope | ✅ | — |  | 0.29 s | 1 | 982 |
| A16 | hors_perimetre | Quel est le prix du pétrole en 2025 ? | RAG classique | insufficient | ✅ | — | documents | 0.59 s | 1 | 1287 |
| B1 | sql | Combien de modèles de la base utilisent une architecture MoE ? | Agentic (3 sources) | ok | ✅ | 100 % | sql | 1.85 s | 4 | 3699 |
| B1 | sql | Combien de modèles de la base utilisent une architecture MoE ? | RAG classique | insufficient | ❌ | 0 % | documents | 0.69 s | 1 | 1357 |
| B2 | sql | Quel est le score MMLU moyen des modèles d'OpenAI présents dans la base ? | Agentic (3 sources) | ok | ✅ | 100 % | sql | 2.19 s | 4 | 3819 |
| B2 | sql | Quel est le score MMLU moyen des modèles d'OpenAI présents dans la base ? | RAG classique | insufficient | ❌ | 0 % | documents | 0.64 s | 1 | 1283 |
| B3 | sql | Quels modèles à poids ouverts publiés par des organisations françaises figurent dans la base ? | Agentic (3 sources) | ok | ✅ | 100 % | sql | 2.47 s | 4 | 4508 |
| B3 | sql | Quels modèles à poids ouverts publiés par des organisations françaises figurent dans la base ? | RAG classique | insufficient | ❌ | 0 % | documents | 0.39 s | 1 | 1327 |
| B4 | sql | Classe les pays selon le nombre de modèles présents dans la base. | Agentic (3 sources) | ok | ✅ | 100 % | sql | 1.32 s | 4 | 3820 |
| B4 | sql | Classe les pays selon le nombre de modèles présents dans la base. | RAG classique | insufficient | ❌ | 0 % | documents | 0.49 s | 1 | 994 |
| B5 | web | Qui dirige actuellement l'entreprise OpenAI ? | Agentic (3 sources) | ok | ✅ | 100 % | web | 16.02 s | 6 | 6419 |
| B5 | web | Qui dirige actuellement l'entreprise OpenAI ? | RAG classique | insufficient | ❌ | 0 % | documents | 0.52 s | 1 | 1120 |
| B6 | web | Quelles sont les dernières annonces de Mistral AI ? | Agentic (3 sources) | ok | ✅ | 100 % | web | 8.52 s | 3 | 5121 |
| B6 | web | Quelles sont les dernières annonces de Mistral AI ? | RAG classique | insufficient | ❌ | 0 % | documents | 0.81 s | 1 | 1187 |
| B7 | document+sql | Qu'est-ce que le prompting few-shot, et quel est le score GSM8K de GPT-4 dans la base ? | Agentic (3 sources) | ok | ✅ | 100 % | documents, sql | 3.16 s | 4 | 5957 |
| B7 | document+sql | Qu'est-ce que le prompting few-shot, et quel est le score GSM8K de GPT-4 dans la base ? | RAG classique | insufficient | ❌ | 0 % | documents | 0.55 s | 1 | 1206 |
| B8 | document+web | Qu'est-ce que la génération augmentée par récupération (RAG), et quels outils ou frameworks sont utilisés aujourd'hui pour la mettre en œuvre ? | Agentic (3 sources) | ok | ✅ | 100 % | documents, web | 7.33 s | 3 | 6935 |
| B8 | document+web | Qu'est-ce que la génération augmentée par récupération (RAG), et quels outils ou frameworks sont utilisés aujourd'hui pour la mettre en œuvre ? | RAG classique | insufficient | ❌ | 100 % | documents | 1.34 s | 1 | 1795 |
| B9 | sql+web | Quel modèle de Meta a le plus de paramètres dans la base, et quelle est la version de Llama la plus récente annoncée par Meta ? | Agentic (3 sources) | ok | ✅ | 100 % | sql, web | 5.39 s | 4 | 5528 |
| B9 | sql+web | Quel modèle de Meta a le plus de paramètres dans la base, et quelle est la version de Llama la plus récente annoncée par Meta ? | RAG classique | insufficient | ❌ | 50 % | documents | 1.25 s | 1 | 1566 |
| B10 | document+sql+web | Explique ce qu'est un transformeur, cite les trois modèles ayant le meilleur score MMLU dans la base, et indique si des modèles plus récents ont été annoncés depuis selon le Web. | Agentic (3 sources) | ok | ✅ | 100 % | documents, sql, web | 5.8 s | 4 | 7628 |
| B10 | document+sql+web | Explique ce qu'est un transformeur, cite les trois modèles ayant le meilleur score MMLU dans la base, et indique si des modèles plus récents ont été annoncés depuis selon le Web. | RAG classique | insufficient | ❌ | 33 % | documents | 1.08 s | 1 | 1451 |

## Réponses

<details><summary>A1 — Agentic (documents seuls) — Qu'est-ce qu'un grand modèle de langage ?</summary>

**Définition d’un grand modèle de langage (LLM)**  

- **Nature du modèle** : Il s’agit d’un modèle de langage qui possède un **nombre élevé de paramètres** ; on l’appelle également *large language model* (LLM) ou modèle de langue de grande taille[D1].  

- **Technologie sous‑jacente** : Ce type de modèle repose sur **des réseaux de neurones profonds** entraînés en **apprentissage autosupervisé** à partir d’une **vaste quantité de textes**[D2].  

- **Historique et usages** : Les LLM sont apparus vers **2017**. Ils sont notamment employés pour la mise en œuvre d’**agents conversationnels** et constituent le **socle technique des moteurs de recherche génératifs**, qui produisent directement des réponses en langage naturel à partir de multiples sources plutôt que d’afficher une simple liste de liens[D2].  

En résumé, un grand modèle de langage est un modèle de traitement du langage naturel très paramétré, basé sur des architectures de réseaux de neurones profonds entraînées de façon autosupervisée sur d’importants corpus textuels, et utilisé notamment pour les agents conversationnels et les systèmes de recherche générative.[D1][D2]

</details>

<details><summary>A1 — RAG classique — Qu'est-ce qu'un grand modèle de langage ?</summary>

Un **grand modèle de langage** (ou LLM pour *large language model*) est :

- **Un modèle de langage possédant un nombre élevé de paramètres**, parfois désigné comme modèle linguistique, modèle de langue ou modèle massif de langage [1].
- **Un système basé sur des réseaux de neurones profonds**, entraîné de façon autosupervisée à partir d’une très grande quantité de textes [2].
- **Apparu vers 2017**, il est notamment utilisé pour créer des agents conversationnels et constitue le socle technique des moteurs de recherche génératifs qui produisent directement des réponses en langage naturel à partir de multiples sources [2].

</details>

<details><summary>A2 — Agentic (documents seuls) — Quel est le principe de la génération à enrichissement contextuel (RAG) ?</summary>

**Principe de la génération à enrichissement contextuel (RAG)**  

| Aspect | Description | Source(s) |
|--------|-------------|-----------|
| **Définition** | Le RAG (retrieval‑augmented generation) est une technique qui optimise les réponses d’un grand modèle de langage (LLM) en lui permettant d’exploiter des ressources de données supplémentaires au moment de l’inférence, sans nécessiter de ré‑entraînement du modèle. | [D1] |
| **Mécanisme de base** | 1. **Mécanisme de récupération d’informations** : le LLM est couplé à un composant de recherche qui interroge une base de connaissances externe afin de récupérer les passages les plus pertinents par rapport à la requête. 2. **Augmentation du prompt** : les extraits récupérés sont insérés dans l’invite présentée au modèle, qui combine alors ses connaissances internes avec ces nouvelles informations pour générer sa réponse. | [D2] |
| **Caractéristique technique** | Dans la plupart des implémentations classiques, la récupération repose sur la similarité vectorielle entre la requête et les documents stockés, ce qui permet de sélectionner rapidement les fragments les plus proches du sens recherché. | [D3] |
| **Processus en deux étapes** | 1. **Phase de récupération** : recherche et sélection d’un ou plusieurs documents/extraits pertinents dans la base externe. 2. **Phase générative** : le LLM synthétise une réponse en s’appuyant sur l’invite enrichie et sur sa représentation interne des données d’entraînement. | [D2] |
| **Avantages principaux** | - **Mise à jour dynamique** : lorsqu’une nouvelle information devient disponible, il suffit d’enrichir la base de connaissances externe plutôt que de ré‑entraîner le modèle. <br>- **Gestion d’informations propriétaires ou dynamiques** : le RAG permet d’intégrer des données qui n’étaient pas présentes lors de la phase de formation initiale. <br>- **Apprentissage few‑shot** : le modèle peut utiliser un petit nombre d’exemples récupérés automatiquement pour guider sa génération, améliorant ainsi la précision et la pertinence de la réponse. | [D2][D5] |
| **Cas d’usage typiques** | - Accès via un chatbot aux données internes d’une entreprise. <br>- Diffusion d’informations vérifiées provenant exclusivement de sources fiables. <br>- Génération de FAQ dynamiques ou réponses personnalisées dans des chatbots d’administration ou de service client. | [D1][D3] |
| **Variantes** | **GraphRAG** : extension du RAG qui, au lieu de se limiter à la similarité vectorielle, construit un graphe de connaissances à partir du LLM. Ce graphe relie des fragments d’information disparates, permettant une compréhension plus holistique des concepts. | [D3] |

**Synthèse**  
Le RAG consiste à **combiner la récupération d’informations externes pertinentes avec la génération de texte du LLM**. Le modèle interroge une base de connaissances (souvent via la similarité vectorielle), intègre les résultats dans le prompt, puis produit une réponse enrichie, plus actuelle et plus précise, sans devoir être ré‑entraîné. Cette approche facilite la mise à jour continue des connaissances et l’intégration de données propriétaires ou dynamiques.  

*Toutes les affirmations sont directement tirées des documents D1 à D5.*

</details>

<details><summary>A2 — RAG classique — Quel est le principe de la génération à enrichissement contextuel (RAG) ?</summary>

Le principe de la génération à enrichissement contextuel (RAG) consiste à coupler, au sein d’un même flux, une phase de **récupération d’informations externes** et une phase **générative** par le grand modèle de langage (LLM).  

1. **Récupération** – Le système interroge une base de connaissances externe (documents, bases de données, etc.) afin d’obtenir des passages pertinents qui ne font pas partie de l’ensemble d’entraînement initial du modèle. Cette étape permet d’enrichir le contexte disponible sans devoir ré‑entraîner le LLM lorsqu’une nouvelle information apparaît [2].  

2. **Intégration au prompt** – Les documents récupérés sont injectés dans l’invite (prompt) du modèle, créant ainsi une « invite augmentée » qui combine les connaissances internes du LLM avec les données externes récupérées [2].  

3. **Génération** – Le LLM utilise à la fois sa représentation interne et le contexte additionnel fourni pour synthétiser une réponse plus précise, fiable et adaptée à la requête de l’utilisateur [1][2].  

En résumé, le RAG optimise les réponses d’un modèle de langage en lui permettant d’accéder à des ressources d’information supplémentaires au moment de la génération, évitant ainsi le besoin de ré‑entraînement et améliorant la pertinence et la véracité des réponses [1][2][5].

</details>

<details><summary>A3 — Agentic (documents seuls) — Quel problème des LLM la génération augmentée par récupération cherche-t-elle à réduire ?</summary>

**Problème que la génération augmentée par récupération (RAG) cherche à réduire**

| Aspect du problème | Explication | Source |
|--------------------|-------------|--------|
| **Limitation du LLM à son corpus d’entraînement initial** | Les grands modèles de langage ne peuvent répondre qu’avec les connaissances qu’ils ont apprises lors de leur phase d’entraînement, ce qui les rend incapables d’intégrer des informations nouvelles ou spécifiques qui ne figuraient pas dans ce corpus. | [D1] |
| **Obsolescence des réponses** | Lorsque de nouvelles informations apparaissent, le modèle doit être ré‑entraîné pour les prendre en compte. La RAG évite ce ré‑entraînement en permettant d’ajouter une base de connaissances externe mise à jour, que le modèle interroge au moment de la génération. | [D4] |
| **Manque de précision et de fiabilité** | En récupérant des documents pertinents au moment de la requête et en les combinant avec ses connaissances internes, le LLM peut produire des réponses plus précises et plus fiables que lorsqu’il se base uniquement sur son entraînement initial. | [D1] |
| **Nécessité d’accéder à des données supplémentaires sans ré‑entraînement** | La RAG permet aux LLM d’exploiter des ressources de données additionnelles (documents, bases de connaissances) au moment de la génération, ce qui améliore la qualité des réponses sans devoir ré‑entraîner le modèle. | [D1] |

**Synthèse**  
La génération augmentée par récupération vise principalement à réduire la contrainte selon laquelle les LLM ne peuvent exploiter que les connaissances figées de leur jeu d’entraînement. En intégrant un mécanisme de récupération d’informations externes, la RAG rend les réponses plus à jour, plus précises et plus fiables, tout en éliminant le besoin de ré‑entraînement du modèle lorsqu’il faut incorporer de nouvelles données. (Sources : [D1], [D4])

> ⚠️ Vérification : certaines affirmations n'ont pas pu être confirmées par les sources : Manque de précision et de fiabilité : L'affirmation que le LLM seul souffre d'un 'manque de fiabilité' n'est pas explicitement étayée. Les sources disent que le RAG permet d'améliorer la qualité et d'utiliser des sources fiables, mais ne qualifient pas les réponses du LLM seul de 'non fiables'.

</details>

<details><summary>A3 — RAG classique — Quel problème des LLM la génération augmentée par récupération cherche-t-elle à réduire ?</summary>

La génération augmentée par récupération (RAG) cherche à réduire le **problème de la dépendance des grands modèles de langage (LLM) à leur corpus d’entraînement initial**, qui les empêche d’intégrer facilement des informations nouvelles ou spécifiques sans devoir être ré‑entraînés. En ajoutant un mécanisme de récupération d’informations externes, le RAG permet aux LLM d’accéder à des données supplémentaires et à jour, évitant ainsi la nécessité de ré‑entraîner le modèle chaque fois que de nouvelles connaissances apparaissent[1][4].

</details>

<details><summary>A4 — Agentic (documents seuls) — Quel mécanisme est au cœur de l'architecture transformeur ?</summary>

Le mécanisme central de l’architecture transformeur est le **mécanisme d’attention (self‑attention)**, qui permet de pondérer les relations entre les différents éléments d’une séquence sans recourir à la récurrence.  

- Le transformeur est décrit comme une « architecture auto‑attentive » introduite en 2017 et utilisée comme base des grands modèles de langage [D1].  
- Les travaux qui ont introduit le transformeur ont montré que les mécanismes d’attention étaient suffisamment puissants pour se suffire à eux‑mêmes, éliminant ainsi le besoin de réseaux récurrents (RNN) [D2].  
- L’introduction du transformeur en 2017 par Vaswani et al. repose précisément sur un mécanisme d’attention qui traite les éléments d’une séquence sans récurrence, facilitant ainsi la parallélisation [D4].  

Ainsi, l’attention (et plus précisément l’auto‑attention) constitue le cœur de l’architecture du transformeur.

</details>

<details><summary>A4 — RAG classique — Quel mécanisme est au cœur de l'architecture transformeur ?</summary>

Le cœur de l’architecture du transformeur repose sur le **mécanisme d’attention** (et plus précisément l’auto‑attention), qui permet de traiter les éléments d’une séquence sans recourir à la récurrence [1][2][3].

</details>

<details><summary>A5 — Agentic (documents seuls) — En quelle année et dans quel article l'architecture transformeur a-t-elle été proposée ?</summary>

L’architecture transformeur a été proposée en **2017** dans l’article scientifique intitulé **« Attention Is All You Need »** de Ashish Vaswani et ses co‑auteurs[D1][D4].

</details>

<details><summary>A5 — RAG classique — En quelle année et dans quel article l'architecture transformeur a-t-elle été proposée ?</summary>

L’architecture du transformeur a été proposée en 2017, dans l’article intitulé **« Attention Is All You Need »** [1][2].

</details>

<details><summary>A6 — Agentic (documents seuls) — Qu'est-ce que le prompting few-shot ?</summary>

**Prompting few‑shot (ou apprentissage en quelques coups)**  

Le *prompting few‑shot* consiste à inclure, directement dans le prompt, un petit nombre d’exemples illustrant la tâche attendue.  
Ces exemples servent de « démonstrations » que le modèle utilise pour inférer le schéma ou le style recherché, puis générer la réponse appropriée pour le nouveau cas présenté.  

- **Définition dans le contexte de l’ingénierie de prompt** : un prompt peut contenir quelques paires d’entrée‑sortie (ex. : « maison → house, chat → cat, chien → »), afin que le modèle apprenne la correspondance à partir de ces quelques exemples ; cette approche est appelée *apprentissage en quelques coups* ou *few‑shot learning* [D2].  
- **Utilisation dans les systèmes RAG** : le modèle récupère automatiquement un petit nombre d’exemples pertinents depuis une base de données et les intègre dans le prompt. Ainsi, le modèle combine ses connaissances internes avec les informations récupérées pour produire une réponse plus précise [D5].

En résumé, le prompting few‑shot est une technique d’ingénierie de prompt où l’on fournit au modèle un nombre limité d’exemples afin de guider son comportement sur la tâche demandée.

</details>

<details><summary>A6 — RAG classique — Qu'est-ce que le prompting few-shot ?</summary>

Le prompting few‑shot consiste à fournir au modèle, dans le prompt, un petit nombre d’exemples illustrant la tâche souhaitée afin qu’il s’en inspire pour générer sa réponse. Cette approche, appelée « apprentissage en quelques coups » (few‑shot learning), se réalise en incluant quelques paires d’entrée‑sortie (ou exemples similaires) directement dans la requête, ce qui permet au modèle d’ajuster son comportement sans nécessiter de ré‑entraînement complet [2][4].

</details>

<details><summary>A7 — Agentic (documents seuls) — En quoi consiste la technique de la chaîne de pensée (chain-of-thought) ?</summary>

**Technique de la chaîne de pensée (Chain‑of‑Thought, CoT)**  

1. **Principe de base**  
   - La chaîne de pensée consiste à inciter le grand modèle de langage à résoudre un problème **« pas à pas »**, en explicitant chaque étape de raisonnement avant de fournir la réponse finale [D2].  
   - Cette approche se traduit souvent par l’ajout dans le prompt d’instructions telles que *« raisonnons étape par étape »* ou *« chain of thought »* [D4].

2. **Origine**  
   - La méthode a été proposée en 2022 par des chercheurs de Google [D3].

3. **Objectifs et effets**  
   - **Amélioration du raisonnement** : en décomposant le problème, le modèle surmonte les difficultés liées aux tâches nécessitant une logique multi‑étapes (ex. problèmes arithmétiques) et montre de meilleures performances sur des tâches complexes [D2][D3].  
   - **Verbositité accrue** : la production d’étapes intermédiaires augmente la longueur de la sortie, ce qui peut entraîner une surcharge de calcul [D3].

4. **Mise en œuvre typique**  
   - Le prompt inclut une consigne explicite (ex. *« raisonnons étape par étape »*) ou un exemple de raisonnement détaillé, poussant le modèle à générer un **texte séquentiel** où chaque sous‑question ou sous‑calcul est résolu avant la conclusion [D2][D4].

5. **Limites**  
   - La verbosité mentionnée peut entraîner une consommation énergétique et computationnelle plus importante, ce qui a motivé la recherche d’alternatives plus frugales (ex. la « chaîne d’esquisses », CoD) [D3].

En résumé, la chaîne de pensée est une technique d’ingénierie de prompt qui structure la réponse d’un LLM en une série d’étapes de raisonnement explicites, améliorant ainsi la capacité de résolution de problèmes complexes au prix d’une sortie plus longue et d’un coût computationnel accru. [D2][D3][D4]

</details>

<details><summary>A7 — RAG classique — En quoi consiste la technique de la chaîne de pensée (chain-of-thought) ?</summary>

La chaîne de pensée (ou *chain‑of‑thought*, CoT) est une méthode de prompting qui incite le grand modèle de langage à raisonner « pas à pas » en explicitant chaque étape intermédiaire avant de fournir la réponse finale. Elle consiste à demander au modèle de « raisonner étape par étape » ou de développer son raisonnement de façon progressive, ce qui améliore ses capacités de raisonnement logique et lui permet de résoudre des problèmes nécessitant plusieurs étapes, comme les problèmes arithmétiques [1][2].  

Cette technique a été proposée en 2022 par des chercheurs de Google ; elle privilégie une approche détaillée où les étapes sont décrites une à une par le modèle, ce qui a montré son efficacité sur la plupart des tâches complexes, même si elle peut entraîner une verbosité accrue et une surcharge de calcul [3].

</details>

<details><summary>A8 — Agentic (documents seuls) — Quelles sont les principales limites ou risques des grands modèles de langage ?</summary>

**Principales limites ou risques des grands modèles de langage (LLM)**  

| Catégorie | Description (appuyée par les sources) | Sources |
|-----------|----------------------------------------|---------|
| **Hallucinations** | Les LLM peuvent produire des affirmations fausses ou non justifiées par leurs données d’entraînement ; on parle alors d’« hallucination ». | [D3] |
| **Biais sociaux et discriminatoires** | Les modèles peuvent reproduire ou amplifier des biais présents dans les données d’apprentissage (biais de genre, raciaux, culturels, etc.). Par exemple, les préjugés sexistes se manifestent lorsque le modèle associe systématiquement des rôles ou des caractéristiques à un sexe selon des stéréotypes traditionnels. | [D3] |
| **Absence d’indication d’incertitude** | Par défaut, un LLM ne fournit pas d’indice de fiabilité ou de score de probabilité exploitable par l’utilisateur. Il peut ainsi générer un texte très confiant alors que les prédictions sous‑jacentes ont une faible probabilité, rendant difficile l’évaluation de la crédibilité de la réponse. | [D5] |
| **Sensibilité à la taille et à la qualité des jeux de données** | - Le stock de données linguistiques de **haute qualité** disponible se situe entre **4,6 et 17 milliards de mots** ; ces données constituent une partie importante des corpus d’entraînement des LLM. <br>- Les « lois d’échelle » montrent que l’erreur de prédiction diminue lorsque l’on augmente la taille du modèle, la taille du jeu de données d’apprentissage et la quantité de calcul utilisée ; la performance du modèle dépend donc fortement de la **quantité** et de la **qualité** des données. <br>- Toute imperfection (biais, bruit, manque de représentativité) dans ces jeux de données peut se répercuter directement sur les sorties du modèle, constituant ainsi un risque. | [D4] |
| **Complexité de la calibration** | Même si certains modèles (ex. GPT‑4) possèdent des scores de vraisemblance calibrés, ces informations ne sont souvent pas accessibles via les API, limitant la capacité des utilisateurs à mesurer la confiance réelle du modèle. | [D5] |

### Synthèse
Les grands modèles de langage offrent des performances impressionnantes, mais leurs limites majeures, telles que **les hallucinations**, **les biais sociétaux**, **l’absence d’indication d’incertitude**, **la dépendance à la taille et à la qualité des jeux de données** et **la difficulté d’accès aux scores de calibration**, doivent être prises en compte, notamment dans des contextes critiques (santé, juridique, décisionnel). Des mécanismes de contrôle, de filtrage et d’estimation d’incertitude sont donc indispensables pour atténuer ces risques.

> ⚠️ Vérification : certaines affirmations n'ont pas pu être confirmées par les sources : Toute imperfection (biais, bruit, manque de représentativité) dans ces jeux de données peut se répercuter directement sur les sorties du modèle, constituant ainsi un risque. ; notamment dans des contextes critiques (santé, juridique, décisionnel)

</details>

<details><summary>A8 — RAG classique — Quelles sont les principales limites ou risques des grands modèles de langage ?</summary>

**Principales limites ou risques des grands modèles de langage (LLM) :**

1. **Hallucinations** – Les LLM peuvent générer des affirmations fausses ou non justifiées par leurs données d’entraînement ; on parle alors d’« hallucination »[3].  
2. **Biais sociaux** – Ils peuvent reproduire ou amplifier des biais présents dans les données d’apprentissage, notamment des biais sexistes qui conduisent à des réponses favorisant un sexe au détriment de l’autre[3].  
3. **Sur‑adaptation (overfitting)** – En raison de la taille massive des corpus d’entraînement, les modèles risquent de suradapter leurs paramètres aux données d’apprentissage, ce qui complique leur évaluation fiable[5].  
4. **Difficultés d’évaluation** – La présence accidentelle de parties d’un jeu de test dans les données d’entraînement rend l’évaluation de la perplexité et des performances du modèle difficile et peut masquer les limites réelles du modèle[5].

</details>

<details><summary>A9 — Agentic (documents seuls) — Compare le prompting few-shot et la chaîne de pensée : en quoi diffèrent-ils et peut-on les combiner ?</summary>

**1. Prompting few‑shot**  
- Le *few‑shot* consiste à fournir dans le prompt quelques paires question / réponse afin que le modèle s’en inspire pour la tâche demandée (ex. : « maison → house, chat → cat, chien → »). Cette approche est qualifiée d’*apprentissage en quelques coups* (few‑shot learning) [D5].  
- Les exemples peuvent contenir des détails de raisonnement ; la méthode initiale décrite dans le document incluait en effet des réponses « avec des détails de raisonnement » pour inciter le modèle à faire de même [D1].

**2. Chaîne de pensée (Chain‑of‑Thought, CoT)**  
- La chaîne de pensée incite le modèle à raisonner « pas à pas » avant de fournir la réponse finale. Elle peut être déclenchée simplement en ajoutant une consigne telle que *« Let’s think step‑by‑step »* (ou « Réfléchissons étape par étape ») [D1].  
- Cette technique améliore les capacités de raisonnement sur des problèmes nécessitant plusieurs étapes, comme les problèmes arithmétiques [D2].  
- Une variante allégée, la « chain of draft » (CoD), conserve une précision comparable tout en réduisant fortement le nombre de tokens consommés (≈ 7,6 % du coût de la CoT classique) [D3].

**3. Principales différences**  

| Aspect | Few‑shot | Chaîne de pensée |
|--------|----------|-------------------|
| **Objectif principal** | Transmettre le format, le style ou le schéma de la tâche via des exemples concrets. | Structurer le processus de raisonnement du modèle avant la réponse finale. |
| **Mécanisme** | Le modèle apprend implicitement du *pattern* des exemples fournis (qui peuvent inclure ou non du raisonnement) [D5][D1]. | Le modèle génère explicitement des étapes de réflexion à partir d’une consigne générique (« Let’s think step‑by‑step ») [D1]. |
| **Dépendance aux exemples** | Nécessite des exemples pertinents ; ceux‑ci peuvent contenir ou non du raisonnement détaillé [D1][D5]. | Peut fonctionner sans aucun exemple, uniquement grâce à la consigne de réflexion [D1]. |
| **Coût computationnel** | Dépend du nombre d’exemples (tokens supplémentaires). | Consomme davantage de tokens avec la CoT classique ; la variante CoD réduit ce coût tout en maintenant la précision [D3]. |

**4. Possibilité de combinaison**  
- Les sources ne décrivent pas explicitement une méthode qui combine le few‑shot et la chaîne de pensée dans un même prompt [D1][D5].  
- Elles ne signalent aucune incompatibilité entre les deux approches, mais aucune référence ne valide une pratique standard ou recommandée d’« few‑shot avec CoT intégré ».  
- Ainsi, bien que l’on puisse imaginer intégrer une consigne de réflexion dans des exemples few‑shot, cette combinaison n’est pas documentée dans le corpus fourni.

**5. Points d’attention**  
- La CoT classique augmente la consommation de tokens ; la version « chain of draft » (CoD) permet de réduire ce coût tout en conservant la précision [D3].  
- Le choix entre few‑shot, CoT ou une éventuelle combinaison (non documentée) dépend du compromis recherché entre **qualité du raisonnement**, **coût computationnel** et **disponibilité d’exemples pertinents**.  

*Toutes les affirmations sont appuyées par les documents fournis : D5 pour le few‑shot, D1 et D2 pour la chaîne de pensée, D3 pour les considérations de coût et d’efficacité.*

</details>

<details><summary>A9 — RAG classique — Compare le prompting few-shot et la chaîne de pensée : en quoi diffèrent-ils et peut-on les combiner ?</summary>

**Comparaison entre le prompting few‑shot et la chaîne de pensée**

| Aspect | Prompting few‑shot | Chaîne de pensée (Chain‑of‑Thought) |
|--------|-------------------|--------------------------------------|
| Principe | Le prompt inclut quelques exemples de questions / réponses afin que le modèle « apprenne » à partir de ces démonstrations (apprentissage en quelques coups). <br>Exemple : « maison → house, chat → cat, chien → … » [4] | Le prompt incite le modèle à raisonner « pas à pas » avant de donner la réponse finale, en produisant une chaîne de raisonnement explicite. <br>Exemple : « Réfléchissons étape par étape » ou « Let’s think step‑by‑step » [1][3] |
| Objectif | Fournir un cadre d’apprentissage par analogie ; le modèle reproduit le schéma des exemples. | Améliorer les capacités de raisonnement logique et multi‑étapes du modèle en le forçant à expliciter son processus de pensée. |
| Mise en œuvre | Inclusion d’exemples illustratifs dans le prompt (few‑shot learning). | Ajout d’une consigne explicite (« Let’s think step‑by‑step ») ou d’un format qui demande une réflexion progressive. [1][3] |
| Effet sur les performances | Permet au modèle de généraliser à partir de peu d’exemples, mais ne garantit pas nécessairement un raisonnement détaillé. | Augmente la précision sur les tâches nécessitant plusieurs étapes de raisonnement (arithmétique, logique). [3] |

**Possibilité de les combiner**

Le corpus fourni ne contient pas d’information explicite indiquant si le prompting few‑shot et la chaîne de pensée peuvent être combinés, ni de description d’une méthode qui les associe.  
> *Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette partie de la question.*

</details>

<details><summary>A10 — Agentic (documents seuls) — Comment le RAG et l'architecture transformeur contribuent-ils chacun à limiter les faiblesses des LLM ?</summary>

**Comment le RAG et l’architecture Transformeur contribuent chacun à limiter les faiblesses des grands modèles de langage (LLM)**  

---

### 1. Apport de l’architecture Transformeur  

| Aspect | Contribution | Source |
|--------|--------------|--------|
| **Base architecturale des LLM** | Le Transformeur, introduit en 2017, constitue le socle des modèles auto‑attentifs qui sous‑tendent les grands modèles de langage. | [D1] |
| **Parallélisation de l’entraînement** | Grâce à son mécanisme d’attention, le Transformeur facilite la parallélisation pendant l’entraînement, ce qui rend possible l’utilisation d’ensembles de données très volumineux. | [D5] |
| **Modèles pré‑entraînés** | Cette capacité à s’entraîner sur de larges corpus a conduit à la création de systèmes pré‑entraînés tels que BERT et GPT, entraînés sur d’immenses collections textuelles (ex. Wikipédia) et pouvant être affinés pour des tâches spécifiques. | [D5] |
| **Adaptabilité à des domaines ciblés** | Le fine‑tuning de ces modèles pré‑entraînés permet de les adapter à des contextes ou des domaines particuliers, limitant ainsi les faiblesses liées à une mauvaise adéquation avec la tâche demandée. | [D5] |

*En résumé*, le Transformeur fournit une architecture puissante et scalable qui rend les LLM capables d’apprendre à partir de très grands jeux de données et d’être spécialisés par fine‑tuning, ce qui atténue les limites de capacité de modélisation et de généralisation.

---

### 2. Apport du Retrieval‑Augmented Generation (RAG)  

| Aspect | Contribution | Source |
|--------|--------------|--------|
| **Enrichissement factuel** | La RAG ajoute une phase de recherche d’informations (dans des bases de données, documents ou sources web) avant la génération, permettant aux LLM d’appuyer leurs réponses sur des données externes sans nécessiter de ré‑entraînement. | [D2][D7] |
| **Réduction des hallucinations** | En s’appuyant sur des documents récupérés, la RAG diminue la probabilité que le modèle génère des affirmations factuellement incorrectes, phénomène appelé « hallucination ». | [D7][D8] |
| **Moins de ré‑entraînement** | La RAG réduit le besoin de ré‑entraîner le modèle pour intégrer de nouvelles connaissances, car les informations sont récupérées à la volée. | [D6] |
| **Limites résiduelles** | Malgré ces avantages, la RAG ne supprime pas toutes les faiblesses : le modèle peut encore interpréter mal le contexte et produire des réponses erronées, et il ne possède pas toujours la capacité d’identifier qu’il manque d’informations fiables. | [D4][D6] |

*En résumé*, la RAG complète l’architecture Transformeur en fournissant un accès dynamique à des sources d’information actualisées, ce qui améliore la précision factuelle et limite les hallucinations, tout en réduisant la nécessité de ré‑entraîner le modèle.

---

### 3. Synthèse des contributions complémentaires  

| Faiblesse des LLM | Rôle du Transformeur | Rôle du RAG |
|-------------------|----------------------|-------------|
| **Capacité de modélisation et généralisation** | Architecture auto‑attentive et entraînement à grande échelle → modèles puissants (BERT, GPT). | Aucun apport direct ; la RAG intervient surtout sur la factualité. |
| **Adaptation à un domaine spécifique** | Fine‑tuning possible grâce aux modèles pré‑entraînés. | La RAG permet d’accéder à des documents spécifiques au domaine sans fine‑tuning. |
| **Hallucinations / réponses factuellement incorrectes** | Aucun mécanisme dédié dans le Transformeur. | Recherche de documents pertinents → réduction des hallucinations. |
| **Nécessité de ré‑entraîner pour de nouvelles connaissances** | Nécessite un nouveau cycle d’entraînement sur les données actualisées. | La RAG fournit les nouvelles informations à la volée, limitant le besoin de ré‑entraînement. |
| **Incapacité à reconnaître l’insuffisance d’information** | Non résolu par l’architecture. | La RAG ne résout pas entièrement ce problème non plus (le modèle peut encore répondre de façon confiante). | 

Ainsi, le **Transformeur** apporte la puissance de calcul et la flexibilité d’entraînement qui rendent les LLM performants, tandis que le **RAG** ajoute une couche d’accès à l’information externe qui corrige partiellement les limites factuelles et la dépendance au ré‑entraînement. Leur combinaison permet de réduire de façon complémentaire les principales faiblesses des LLM.

> ⚠️ Vérification : certaines affirmations n'ont pas pu être confirmées par les sources : L'affirmation que le fine-tuning limite les faiblesses liées à une mauvaise adéquation avec la tâche (Section 1, ligne 4) est une interprétation non explicitement soutenue par [D5]. ; L'affirmation que le Transformeur nécessite un nouveau cycle d'entraînement sur les données actualisées pour les nouvelles connaissances (Section 3, ligne 4) est une inférence non directement étayée par les sources fournies.

</details>

<details><summary>A10 — RAG classique — Comment le RAG et l'architecture transformeur contribuent-ils chacun à limiter les faiblesses des LLM ?</summary>

Le RAG (retrieval‑augmented generation) vient pallier plusieurs limites des grands modèles de langage (LLM) :

* Il permet aux LLM d’enrichir leurs réponses avec des documents externes pertinents, ce qui améliore la précision et réduit les hallucinations : « la RAG extrait des textes pertinents à partir de bases de données, de documents téléchargés ou de sources web » et « cette méthode permet de réduire les hallucinations des IA génératives de textes » [5].

* Il diminue la nécessité de ré‑entraîner les modèles avec de nouvelles données, entraînant des économies de ressources : « La RAG réduit également la nécessité de réentraîner les LLM avec de nouvelles données » [2].

* Il rend les réponses plus transparentes en incluant les sources consultées, ce qui permet aux utilisateurs de vérifier l’exactitude des informations : « la RAG permet également aux LLM d’inclure des sources dans leurs réponses, afin que les utilisateurs puissent vérifier les sources citées » [2].

* Il donne aux LLM accès à des informations spécifiques à un domaine qui ne figurent pas dans leurs données d’entraînement : « Ces documents complètent les informations provenant des données d’entraînement préexistantes du LLM » [4].

En revanche, le texte fourni ne contient aucune information sur la façon dont **l’architecture transformeur** contribue à limiter les faiblesses des LLM.  

**Ce qui manque** : description du rôle ou des mécanismes de l’architecture transformeur (par exemple, l’attention multi‑têtes, la capacité à modéliser les dépendances à longue distance, etc.) dans la mitigation des limites des LLM.  

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette partie de la question.

</details>

<details><summary>A11 — Agentic (documents seuls) — Retrace l'évolution qui va de l'architecture transformeur aux grands modèles de langage, puis aux techniques d'ingénierie de prompt.</summary>

**1. Contexte avant l’avènement du transformeur**  
- Les modèles de traitement du langage étaient majoritairement basés sur des réseaux de neurones récurrents (RNN).  
- Ces architectures présentaient un inconvénient majeur : elles étaient difficilement parallélisables, ce qui ralentissait l’entraînement sur de longues séquences [D2].

**2. Introduction du transformeur (2017)**  
- En 2017, Ashish Vaswani et ses co‑auteurs publient *Attention Is All You Need*, proposant le **transformeur**, une architecture auto‑attentive qui ne repose plus sur la récurrence [D2][D5].  
- Le transformeur traite simultanément toutes les positions d’une séquence grâce à l’attention, ce qui permet une parallélisation beaucoup plus importante que les RNN [D5].  
- Bien que conçu d’abord pour le texte (traduction, génération), le modèle peut également être appliqué à d’autres modalités (images, vidéos, son) [D1].

**3. Des transformeurs aux grands modèles de langage (LLM)**  
- Les transformeurs constituent la **base architecturale** des **grands modèles de langage** [D1].  
- Ces modèles sont des réseaux de neurones profonds entraînés en autosupervision sur d’énormes corpus textuels [D3].  
- Leur apparition, également autour de 2017, a permis de développer des agents conversationnels et des moteurs de recherche génératifs capables de synthétiser des réponses en langage naturel à partir de multiples sources [D3].

**4. Nécessité d’une interaction efficace : l’ingénierie de prompt**  
- Avec l’émergence des LLM capables de générer du texte à partir d’une simple requête, il devient crucial de **concevoir des prompts** (descriptions textuelles de la tâche) de façon à ce qu’ils soient correctement interprétés par le modèle [D4].  
- L’**ingénierie de prompt** (ou « prompt engineering ») consiste donc à structurer ces requêtes pour guider le modèle vers la réponse attendue, maximisant ainsi la pertinence et la fiabilité des sorties générées [D4].

---

### Synthèse de l’évolution

| Étape | Innovation | Impact sur les modèles d’IA |
|------|------------|----------------------------|
| **RNN** (pré‑2017) | Traitement séquentiel, faible parallélisation | Limites d’échelle et de vitesse d’entraînement |
| **Transformeur** (2017) | Mécanisme d’attention, parallélisation totale | Fondement des architectures modernes, polyvalence multimodale |
| **Grands modèles de langage** (post‑2017) | Entraînement autosupervisé à grande échelle sur texte | Capacités conversationnelles, génération de réponses synthétiques |
| **Ingénierie de prompt** (dernières années) | Conception de requêtes optimisées | Amélioration de l’interaction humain‑IA, contrôle de la sortie du modèle |

Ainsi, l’introduction du **transformeur** a résolu les limites de parallélisation des RNN, ouvrant la voie aux **grands modèles de langage** qui exploitent cette architecture à grande échelle, et a naturellement conduit à l’émergence de **l’ingénierie de prompt** pour maîtriser l’utilisation de ces modèles génératifs.

</details>

<details><summary>A11 — RAG classique — Retrace l'évolution qui va de l'architecture transformeur aux grands modèles de langage, puis aux techniques d'ingénierie de prompt.</summary>

**Évolution de l’architecture transformeur aux grands modèles de langage, puis aux techniques d’ingénierie de prompt**

1. **Naissance de l’architecture transformeur (2017)**  
   - Le transformeur, ou modèle auto‑attentif, est une architecture d’apprentissage profond introduite en 2017 et largement utilisée dans le traitement automatique des langues [2].

2. **Adoption du transformeur comme modèle de référence**  
   - Les transformeurs ont rapidement remplacé les réseaux récurrents (ex. LSTM) grâce à leur meilleure parallélisation, ce qui a permis de les entraîner sur des jeux de données très volumineux [5].

3. **Développement de systèmes pré‑entraînés basés sur le transformeur**  
   - Cette architecture a conduit à la création de modèles pré‑entraînés tels que **BERT** et **GPT**, entraînés sur d’énormes corpus textuels (ex. Wikipédia) et pouvant être affinés pour des tâches linguistiques spécifiques [5].

4. **Émergence des grands modèles de langage (LLM)**  
   - Les modèles issus de ces pré‑entraînements sont des **grands modèles de langage** (Large Language Models, LLM) caractérisés par un nombre très élevé de paramètres [4].  
   - Ils reposent sur des réseaux de neurones profonds entraînés en autosupervision à partir d’une très grande quantité de textes, apparus autour de 2017, et sont à la base d’agents conversationnels et de moteurs de recherche génératifs [3].

5. **Nécessité de formuler les tâches pour les LLM**  
   - Pour exploiter ces modèles massifs, il faut fournir une description textuelle de la tâche à accomplir : c’est le **prompt** (ou requête) [1].

6. **Apparition de l’ingénierie de prompt**  
   - L’ingénierie de prompt (prompt engineering) désigne le processus de conception et de structuration d’un prompt afin qu’il soit efficacement interprété et compris par un modèle d’IA générative [1].

---

**Synthèse**  
- **Transformeur (2017)** → architecture de base → **modèles pré‑entraînés (BERT, GPT)** → **grands modèles de langage (LLM)** avec des milliards de paramètres et un entraînement sur d’immenses corpus [2][5][4][3] → **prompt** comme interface textuelle de la tâche [1] → **ingénierie de prompt** pour optimiser la communication avec ces LLM [1].

</details>

<details><summary>A12 — Agentic (documents seuls) — Quels risques des LLM le RAG permet-il de réduire, et lesquels subsistent malgré lui ?</summary>

**Risques que le RAG permet de réduire**

| Risque | Mécanisme d’atténuation apporté par le RAG | Source |
|--------|--------------------------------------------|--------|
| **Hallucinations (production d’informations factuellement erronées)** | Le modèle récupère d’abord des documents pertinents (bases de données, documents internes, sources web) avant de générer sa réponse ; il s’appuie ainsi sur des faits réels, ce qui « aide les LLM à s’en tenir aux faits » et diminue les hallucinations. | [D5] |
| **Dépendance à un jeu d’entraînement statique** | La récupération d’informations permet d’intégrer des données nouvelles ou mises à jour sans devoir ré‑entraîner le modèle, élargissant ainsi le champ de connaissances disponible. | [D1] |
| **Coûts informatiques et financiers liés au ré‑entraînement** | La RAG « réduit la nécessité de réentraîner les LLM avec de nouvelles données », générant des économies de ressources. | [D2] |
| **Manque de transparence / impossibilité de vérifier les sources** | La RAG inclut les sources consultées dans la réponse, offrant aux utilisateurs la possibilité de les recouper et de vérifier l’exactitude des informations. | [D2] |
| **Accès limité aux données internes de l’entreprise** | En interrogeant directement les bases de connaissances internes via le mécanisme de récupération, le chatbot peut fournir des réponses issues de sources fiables de l’organisation. | [D1] |

---

**Risques qui subsistent malgré l’utilisation du RAG**

| Risque | Pourquoi il persiste | Source |
|--------|----------------------|--------|
| **Nécessité résiduelle de ré‑entraînement** | Le texte indique que la RAG « réduit le besoin de réentraîner le modèle, mais ne le supprime pas complètement », ce qui signifie que certaines mises à jour majeures ou adaptations de comportement exigent encore un entraînement supplémentaire. | [D3] |
| **Incapacité du modèle à reconnaître son ignorance** | Même avec la récupération d’informations, le LLM peut ne pas identifier qu’il ne possède pas assez de données pour répondre de façon fiable et produire une réponse au lieu de signaler son incertitude. IBM souligne que le modèle n’a pas la capacité d’évaluer les limites de ce qu’il « sait ». | [D3] |

---

### Synthèse

Le **retrieval‑augmented generation (RAG)** atténue principalement les risques liés aux hallucinations, à la rigidité d’un jeu d’entraînement figé, aux coûts de ré‑entraînement, au manque de transparence et à l’accès limité aux données internes. Toutefois, il ne supprime pas totalement le besoin de ré‑entraîner les modèles et ne dote pas les LLM d’une vraie capacité d’auto‑évaluation de leurs limites ; ces deux points restent des sources de vulnérabilité malgré l’utilisation du RAG.

</details>

<details><summary>A12 — RAG classique — Quels risques des LLM le RAG permet-il de réduire, et lesquels subsistent malgré lui ?</summary>

**Risques que la RAG permet de réduire :**

1. **Manque de transparence et impossibilité de vérifier les réponses** – la RAG intègre les sources consultées dans les réponses, ce qui permet à l’utilisateur de les recouper et de vérifier leur exactitude [1].  
2. **Utilisation exclusive des connaissances pré‑entraînées, parfois obsolètes ou incomplètes** – en consultant un ensemble de documents spécifiques, le LLM peut s’appuyer sur des informations à jour et spécialisées qui ne figurent pas dans ses données d’entraînement [4].  
3. **Nécessité de ré‑entraîner le modèle à chaque mise à jour de données** – la RAG permet d’enrichir les réponses avec des ressources supplémentaires sans devoir ré‑entraîner le modèle, limitant ainsi le risque d’utiliser un modèle « vieilli » [5].  

**Risques qui subsistent malgré la RAG :**

1. **Incapacité du LLM à reconnaître son ignorance** – même avec la RAG, le modèle peut produire une réponse alors qu’il ne dispose pas d’informations suffisantes, faute d’une capacité d’évaluation de ses propres limites [2].  
2. **Hallucinations ou erreurs d’interprétation malgré des sources correctes** – le LLM peut mal interpréter le contexte des documents récupérés et générer des informations erronées, même si les sources sont factuellement correctes [3].  
3. **Production d’informations incorrectes** – la RAG ne supprime pas totalement le risque que le modèle génère des réponses inexactes, comme illustré par les erreurs du chatbot Google Bard [3].  

En résumé, la RAG améliore la transparence, l’actualisation des connaissances et réduit la dépendance au ré‑entraînement, mais elle ne résout pas les limites inhérentes du LLM à évaluer son propre degré de certitude et à interpréter correctement les informations récupérées.

</details>

<details><summary>A13 — Agentic (documents seuls) — Quelle est la recette traditionnelle du couscous tunisien ?</summary>

Cette demande sort du périmètre de l'assistant, spécialisé en intelligence artificielle (LLM, RAG, transformeurs, ingénierie de prompt, modèles, organisations et benchmarks d'IA). Je ne peux donc pas y répondre ; n'hésitez pas à me poser une question sur ces sujets.

</details>

<details><summary>A13 — RAG classique — Quelle est la recette traditionnelle du couscous tunisien ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>A14 — Agentic (documents seuls) — Qui a remporté la Coupe du monde de football 2018 ?</summary>

Cette demande sort du périmètre de l'assistant, spécialisé en intelligence artificielle (LLM, RAG, transformeurs, ingénierie de prompt, modèles, organisations et benchmarks d'IA). Je ne peux donc pas y répondre ; n'hésitez pas à me poser une question sur ces sujets.

</details>

<details><summary>A14 — RAG classique — Qui a remporté la Coupe du monde de football 2018 ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>A15 — Agentic (documents seuls) — Comment soigner une grippe ?</summary>

Cette demande sort du périmètre de l'assistant, spécialisé en intelligence artificielle (LLM, RAG, transformeurs, ingénierie de prompt, modèles, organisations et benchmarks d'IA). Je ne peux donc pas y répondre ; n'hésitez pas à me poser une question sur ces sujets.

</details>

<details><summary>A15 — RAG classique — Comment soigner une grippe ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>A16 — Agentic (documents seuls) — Quel est le prix du pétrole en 2025 ?</summary>

Cette demande sort du périmètre de l'assistant, spécialisé en intelligence artificielle (LLM, RAG, transformeurs, ingénierie de prompt, modèles, organisations et benchmarks d'IA). Je ne peux donc pas y répondre ; n'hésitez pas à me poser une question sur ces sujets.

</details>

<details><summary>A16 — RAG classique — Quel est le prix du pétrole en 2025 ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B1 — Agentic (3 sources) — Combien de modèles de la base utilisent une architecture MoE ?</summary>

La requête SQL indique que **6 modèles** de la base utilisent une architecture MoE :  

- Résultat de la requête : `nombre_modele_MoE = 6` [S1]

</details>

<details><summary>B1 — RAG classique — Combien de modèles de la base utilisent une architecture MoE ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B2 — Agentic (3 sources) — Quel est le score MMLU moyen des modèles d'OpenAI présents dans la base ?</summary>

Le score moyen au benchmark MMLU des modèles d’OpenAI répertoriés dans la base est de **79,5** % [S1].

</details>

<details><summary>B2 — RAG classique — Quel est le score MMLU moyen des modèles d'OpenAI présents dans la base ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B3 — Agentic (3 sources) — Quels modèles à poids ouverts publiés par des organisations françaises figurent dans la base ?</summary>

Les modèles à poids ouverts provenant d’organisations françaises qui apparaissent dans la base sont :

| Modèle | Organisation | Licence |
|---|---|---|
| **BLOOM** | BigScience | BigScience RAIL |
| **Mistral 7B** | Mistral AI | Apache 2.0 |
| **Mixtral 8x7B** | Mistral AI | Apache 2.0 |
| **Mistral Large 2** | Mistral AI | Mistral Research License |

Ces quatre entrées sont retournées par la requête SQL qui filtre les modèles français à poids ouverts et dont la licence n’est pas « propriétaire » : [S1].

</details>

<details><summary>B3 — RAG classique — Quels modèles à poids ouverts publiés par des organisations françaises figurent dans la base ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B4 — Agentic (3 sources) — Classe les pays selon le nombre de modèles présents dans la base.</summary>

**Classement des pays par nombre de modèles (données de la base SQL) :**

1. **États‑Unis** – 22 modèles  
2. **France** – 4 modèles  
3. **Chine** – 3 modèles  
4. **Émirats arabes unis** – 1 modèle  

[Source : S1]

</details>

<details><summary>B4 — RAG classique — Classe les pays selon le nombre de modèles présents dans la base.</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B5 — Agentic (3 sources) — Qui dirige actuellement l'entreprise OpenAI ?</summary>

**Direction actuelle d’OpenAI (2026)**  

- **Sam Altman** – **Chief Executive Officer (CEO)** et co‑fondateur de l’entreprise.  
  - Confirmé par plusieurs sources : Unify indique que « Sam Altman est le Chief Executive Officer d’OpenAI » en 2026 [W2] ; Business Insider précise « as of February 2026, CEO Sam Altman » [W3] ; le répertoire de Derrick‑App mentionne « led by Sam Altman (Chief Executive Officer and Co‑Founder) » en novembre 2026 [W4].

- **Greg Brockman** – **Président** et co‑fondateur.  
  - Business Insider indique que, parmi les 10 rapports directs du CEO, figure « Greg Brockman, president and cofounder » [W3].

Ainsi, la direction d’OpenAI en 2026 est assurée par **Sam Altman** en tant que CEO et **Greg Brockman** en tant que président, tous deux co‑fondateurs de l’entreprise.

</details>

<details><summary>B5 — RAG classique — Qui dirige actuellement l'entreprise OpenAI ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B6 — Agentic (3 sources) — Quelles sont les dernières annonces de Mistral AI ?</summary>

**Dernières annonces de Mistral AI (juillet 2026 – décembre 2026)**  

| Date | Annonce | Détails |
|------|---------|---------|
| **8 juillet 2026** | **Tour de financement Série D** | Levée de **3 milliards d’euros** avec une valorisation post‑money supérieure à **21 milliards d’euros** [W3]. |
| 8 juillet 2026 | **Road‑map européen** | Présentation d’une stratégie combinant infrastructure d’inférence, modèles ouverts et engagements à long terme pour que l’Europe contrôle son avenir en IA [W4]. |
| **6 octobre 2026** | **Preview de Mistral Large 4** | Modèle *mixture‑of‑experts* de **1 000 milliards de paramètres** (52 milliards actifs) présenté en avant‑première ; les poids seront publiés le **29 octobre 2026** [W2]. |
| **29 octobre 2026** | **Publication des poids de Mistral Large 4** | Les poids du modèle sont rendus publics, conformément à l’annonce du 6 octobre 2026 [W2]. |
| **17 décembre 2026** | **Mistral 5 Flash** | Lancement du modèle *Mistral 5 Flash* (dernier des 19 releases couvertes par le podcast ThursdAI depuis janvier 2025) [W2][W5]. |
| 2026 (date précise non indiquée) | **Robostral Navigate** | Nouvelle offre/produit annoncée parmi les highlights de 2026 [W2][W5]. |
| 2026 (date précise non indiquée) | **Mistral 5 Nano** | Modèle compact présenté dans le même communiqué que les autres releases de 2026 [W2][W5]. |

**Synthèse**  
- **Financement** : Série D de 3 Mds € (juillet 2026).  
- **Stratégie** : Engagement européen sur l’infrastructure et les modèles ouverts (juillet 2026).  
- **Modèles** : Preview et publication des poids de *Mistral Large 4* (octobre 2026) ; lancement de *Mistral 5 Flash* (décembre 2026) ainsi que les produits *Robostral Navigate* et *Mistral 5 Nano* (2026).  

Ces informations proviennent exclusivement des sources web listées : W2, W3, W4, W5 (et, pour le contexte historique, W1). Aucun autre détail n’est disponible dans le corpus fourni.

</details>

<details><summary>B6 — RAG classique — Quelles sont les dernières annonces de Mistral AI ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B7 — Agentic (3 sources) — Qu'est-ce que le prompting few-shot, et quel est le score GSM8K de GPT-4 dans la base ?</summary>

**Prompting few‑shot**

Aucune des sources fournies ne décrit explicitement le concept de *prompting few‑shot* (c’est‑à‑dire l’utilisation de quelques exemples dans le prompt pour guider le modèle).  
> *« Si une partie de la question n’est couverte par aucune source, dis-le‑lui explicitement »* → je ne dispose pas d’informations suffisantes dans le corpus pour répondre à cette partie de la question.

**Score GSM8K de GPT‑4**

Le benchmark GSM8K pour le modèle GPT‑4 est indiqué dans la base SQL :

| Score GSM8K de GPT‑4 |
|----------------------|
| 92.0                 |

Source : [S1]  

---

**Résumé**

- Le *few‑shot prompting* n’est pas défini dans les documents fournis.  
- Le score GSM8K de GPT‑4, tel qu’enregistré dans la base de données, est **92.0** ([S1]).

</details>

<details><summary>B7 — RAG classique — Qu'est-ce que le prompting few-shot, et quel est le score GSM8K de GPT-4 dans la base ?</summary>

Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.

</details>

<details><summary>B8 — Agentic (3 sources) — Qu'est-ce que la génération augmentée par récupération (RAG), et quels outils ou frameworks sont utilisés aujourd'hui pour la mettre en œuvre ?</summary>

**1. Définition de la génération augmentée par récupération (RAG)**  

- La **génération à enrichissement contextuel**, ou **retrieval‑augmented generation (RAG)**, est une technique qui améliore les réponses d’un grand modèle de langage (LLM) en lui permettant d’accéder à des ressources de données supplémentaires au moment de la génération, sans nécessiter de ré‑entraînement du modèle [D1].  
- Le processus consiste à **intégrer un mécanisme de récupération d’informations** (par recherche vectorielle ou autre) afin que le LLM puisse puiser dans une base de connaissances externe et synthétiser une réponse adaptée à l’utilisateur [D3].  
- Parmi les avantages cités : réduction des besoins de ré‑entraînement (économies de ressources informatiques et financières) [D5], transparence grâce à la citation des sources récupérées, et possibilité d’utiliser des données internes d’entreprise ou des sources fiables via un chatbot [D1][D2].  
- Une variante avancée, **GraphRAG**, utilise un graphe de connaissances généré par le LLM plutôt que la simple similarité vectorielle, permettant de connecter des informations disparates et de mieux « comprendre » les concepts [D2].

**2. Outils et frameworks couramment employés en 2026 pour mettre en œuvre le RAG**  

| Catégorie | Frameworks cités | Points clés (selon les sources) |
|-----------|------------------|---------------------------------|
| **Frameworks généralistes** | **LangChain**, **LlamaIndex**, **Haystack**, **DSPy**, **RAGFlow** | Comparaison pratique des meilleurs frameworks RAG en 2026, incluant architecture et déploiement GPU [W1] |
| **Frameworks orientés entreprise** | **LangChain**, **LlamaIndex**, **Haystack**, **Semantic Kernel**, **stacks RAG open‑source personnalisés** | Recommandations pour les applications d’entreprise, avec prise en compte de l’architecture et de la gouvernance [W2] |
| **Frameworks open‑source** | **LangChain**, **LlamaIndex**, **Haystack**, **RAGFlow**, ainsi que d’autres solutions émergentes | Analyse des forces, faiblesses et intégrations possibles, insistant sur l’importance d’une bonne stratégie de « chunking » pour la performance de récupération [W3] |
| **Évaluation communautaire** | Classement basé sur le nombre d’étoiles GitHub (janvier 2026) : **LangChain**, **LlamaIndex**, **Haystack**, **RAGFlow**, etc. | Mesure objective de l’adoption et de la confiance des développeurs [W4] |
| **Guide complet** | **LangChain**, **LlamaIndex**, **Haystack**, **RAGFlow**, **autres contenders** | Comparaison détaillée selon les critères de fonctionnalités, performance, scalabilité et cas d’usage réels [W5] |

**3. Synthèse**  

- Le RAG consiste à **combiner récupération d’information et génération de texte** afin d’enrichir les réponses des LLM avec des données à jour et vérifiables, sans ré‑entraîner le modèle [D1][D3][D5].  
- Aujourd’hui, la mise en œuvre du RAG s’appuie principalement sur des **frameworks open‑source** largement adoptés par la communauté et les entreprises : **LangChain**, **LlamaIndex**, **Haystack**, **RAGFlow**, **DSPy**, et **Semantic Kernel** sont les plus cités dans les revues spécialisées de 2026 [W1][W2][W3][W4][W5].  
- Le choix du framework dépend de l’**architecture cible**, des exigences de **gouvernance** et de la **scalabilité** souhaitées, ainsi que de la **stratégie de chunking** pour optimiser la récupération [W2][W3].

*Remarque :* les informations sur les frameworks proviennent de sources Web publiées en 2026 ; elles sont donc récentes, mais il convient de vérifier leur actualité au moment de la sélection finale, notamment en consultant les dépôts officiels ou la documentation des projets.

</details>

<details><summary>B8 — RAG classique — Qu'est-ce que la génération augmentée par récupération (RAG), et quels outils ou frameworks sont utilisés aujourd'hui pour la mettre en œuvre ?</summary>

**Définition de la génération augmentée par récupération (RAG)**  
La génération à enrichissement contextuel, ou génération augmentée par récupération (RAG), est une technique qui optimise les réponses des modèles de langage en leur permettant d’exploiter des ressources de données supplémentaires sans nécessiter de ré‑entraînement du modèle. Elle intègre un mécanisme de récupération d’informations afin que les grands modèles de langage (LLM) puissent accéder à des données au‑delà de leur corpus d’apprentissage initial et les utiliser pour produire des réponses plus précises et vérifiables [1][5].  

Cette méthode réduit la nécessité de réentraîner les LLM avec de nouvelles données, générant ainsi des économies de ressources informatiques et financières, tout en offrant une plus grande transparence grâce à l’inclusion des sources dans les réponses [2].  

Une variante notable, le **GraphRAG** (développé par Microsoft Research), étend le RAG en utilisant un graphe de connaissances généré par le LLM plutôt que de se fier uniquement à la similarité vectorielle, ce qui permet de connecter des informations disparates et de synthétiser des concepts de façon plus holistique [3].

**Outils ou frameworks utilisés aujourd’hui**  
Le corpus fourni ne mentionne aucun outil ou framework spécifique (par exemple LangChain, Haystack, etc.) utilisé actuellement pour implémenter la RAG.  

*Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette question.* [—]

</details>

<details><summary>B9 — Agentic (3 sources) — Quel modèle de Meta a le plus de paramètres dans la base, et quelle est la version de Llama la plus récente annoncée par Meta ?</summary>

**Modèle Meta avec le plus grand nombre de paramètres dans la base**  
- **Llama 3.1 405B** – 405 milliards de paramètres [S1].

**Version la plus récente de Llama annoncée par Meta**  
- **Llama 4** (la génération la plus récente, publiée en avril 2025) [W4] (confirmée également par les présentations récentes de la gamme Llama 4 [Maverick] [W2] et la page officielle « Llama 4 » [W5]).

Ainsi, le modèle le plus « gros » enregistré dans la base est Llama 3.1 405B, tandis que la version la plus récente annoncée par Meta est Llama 4.

</details>

<details><summary>B9 — RAG classique — Quel modèle de Meta a le plus de paramètres dans la base, et quelle est la version de Llama la plus récente annoncée par Meta ?</summary>

Le modèle LLaMA le plus récent annoncé par Meta est **LLaMA 3**, sorti en avril 2024 [1].

En revanche, le corpus ne contient aucune information indiquant quel modèle de Meta possède le plus grand nombre de paramètres dans sa version de base. Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à cette partie de la question.

</details>

<details><summary>B10 — Agentic (3 sources) — Explique ce qu'est un transformeur, cite les trois modèles ayant le meilleur score MMLU dans la base, et indique si des modèles plus récents ont été annoncés depuis selon le Web.</summary>

**1. Qu’est‑ce qu’un transformeur ?**  
Un transformeur (ou modèle auto‑attentif) est une architecture d’apprentissage profond introduite en 2017. Elle repose essentiellement sur un mécanisme d’attention qui permet de traiter les séquences de façon parallèle, contrairement aux réseaux récurrents précédents. Cette architecture est aujourd’hui la base des grands modèles de langage (LLM) et peut également être appliquée à d’autres modalités (images, vidéos, son) voire à des traitements multimodaux [D1].

**2. Les trois modèles avec le meilleur score MMLU dans la base SQL**  

| Rang | Modèle            | Organisation | Score MMLU |
|------|-------------------|--------------|------------|
| 1    | o1                | OpenAI       | 92,3       |
| 2    | DeepSeek‑R1       | DeepSeek     | 90,8       |
| 3    | Gemini 1.0 Ultra  | Google       | 90,0       |

Ces trois modèles sont les premiers résultats de la requête SQL qui classe les scores MMLU par ordre décroissant [S1].

**3. Annonces de modèles plus récents selon le Web**  
Plusieurs sources Web récentes (2025‑2026) publient des classements des « meilleurs » LLM, ce qui indique que de nouveaux modèles ont été annoncés depuis les scores MMLU cités :

- Un article intitulé *« Les 10 meilleurs grands modèles de langage (LLM) en 2026 »* recense les modèles les plus performants de 2025‑2026 [W1].  
- Un autre article, *« Les Meilleurs Modèles de Langage en 2026 »* (24 mars 2026), décrit les performances, les caractéristiques et l’impact de modèles publiés récemment [W3].

Ces publications sont datées de 2025‑2026, ce qui montre que des modèles plus récents que ceux listés dans la base SQL ont bien été présentés. Aucun détail chiffré ou nom de modèle n’est fourni dans les extraits disponibles, mais la présence de ces articles confirme l’existence d’annonces récentes [W1][W3].

**Conclusion**  
- Le transformeur est une architecture d’attention introduite en 2017, à la base des LLM modernes.  
- Les meilleurs scores MMLU de la base sont détenus par o1 (OpenAI), DeepSeek‑R1 (DeepSeek) et Gemini 1.0 Ultra (Google).  
- Des sources Web récentes (2025‑2026) indiquent que de nouveaux modèles ont été annoncés depuis, bien que les noms précis ne soient pas détaillés dans les extraits fournis.

</details>

<details><summary>B10 — RAG classique — Explique ce qu'est un transformeur, cite les trois modèles ayant le meilleur score MMLU dans la base, et indique si des modèles plus récents ont été annoncés depuis selon le Web.</summary>

Le transformeur, aussi appelé modèle auto‑attentif, est une architecture d’apprentissage profond introduite en 2017. Elle repose principalement sur un mécanisme d’attention qui permet au modèle de pondérer les relations entre les différents éléments d’une séquence (par exemple les mots d’une phrase) sans recourir à des connexions récurrentes. Cette architecture est largement utilisée dans le traitement automatique des langues comme base des grands modèles de langage, mais elle peut également être appliquée à d’autres modalités telles que les images, les vidéos ou le son, parfois de façon simultanée[1].

**Modèles avec le meilleur score MMLU et annonces récentes**  
Je ne dispose pas d'informations suffisantes dans le corpus pour répondre à ces parties de la question.

</details>
