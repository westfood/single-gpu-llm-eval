# Změny oproti originálu

Zdroj: https://github.com/google-research/google-research/tree/master/instruction_following_eval (Apache License 2.0).

Provedená změna (požadavek licence na označení změn):

- `instructions_util.py`: načtení větného tokenizeru přes `nltk.tokenize.punkt.PunktTokenizer("english")`
  místo `nltk.data.load("nltk:tokenizers/punkt/english.pickle")`, protože aktuální NLTK pickle nenačítá
  a používá data `punkt_tab`. Chování kontroly se nemění.
