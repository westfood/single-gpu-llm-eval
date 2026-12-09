# Zdroje, verze a licence

| Sada | Zdroj | Licence |
|---|---|---|
| GSM8K (test) | https://github.com/openai/grade-school-math | MIT |
| IFEval | https://huggingface.co/datasets/google/IFEval, kód https://github.com/google-research/google-research/tree/master/instruction_following_eval | Apache-2.0 |
| BFCL v3 (kategorie simple, multiple) | https://huggingface.co/datasets/gorilla-llm/Berkeley-Function-Calling-Leaderboard | Apache-2.0 |
| Údaj v dlouhém kontextu | vlastní generátor podle principu NVIDIA RULER (https://github.com/NVIDIA/RULER, Apache-2.0), data generována pevným seedem | vlastní |
| Česká sada | vlastní sada vytvořená pro CRA | vlastní |

Kontrola BFCL je **zjednodušená vlastní implementace** porovnání volání funkce (název a argumenty s povolenými hodnotami),
nikoli oficiální AST kontrola leaderboardu. Výsledky nelze porovnávat s publikovaným BFCL leaderboardem.

Výběr úloh: pevný, náhodný se seedem 42 (viz `data/*.jsonl`). Závislosti (`wheels/`): absl-py, nltk, langdetect, immutabledict, six,
click, joblib, regex, tqdm, defusedxml, cloudpickle (Python 3.13, Linux x86_64).

Veřejné sady jsou převážně anglické a mohly být součástí trénovacích dat modelů. Slouží k **porovnání konfigurací téhož modelu**
(regresní kontrola po kompromisu), nikoli k absolutnímu hodnocení kvality modelu.
