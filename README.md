# Formulator

A Streamlit app for building oil-in-water creams and lotions. You build a formula from an ingredient library, see its
stability checks, and read a texture prediction from a machine-learning model that learned from 19 published creams.

## Run it

```
pip install -r requirements.txt
python -m streamlit run app.py
```

On Streamlit Community Cloud, upload everything in this folder and set `app.py` as the main file. Ask Claude needs an API
key, which goes in the app's Secrets and never in a file: `ANTHROPIC_API_KEY = "sk-ant-..."`.

## Pages

| Page | What it does | Files |
|---|---|---|
| Studio | Build one formula in the bottle | `views/studio.py`, `web/studio.html` |
| Formulation | Compare formulas A and B, with their predicted texture | `views/formulation.py`, `web/bench.html` |
| Machine learning | How the texture prediction works, with sources | `views/machine_learning.py`, `web/model.html` |
| Suggest | Search for a formula with the feel you want | `views/suggest.py` |
| Ingredients | The library | `views/ingredients.py` |
| Country guide | Rules by country | `views/country_guide.py` |

## Folders

- `app.py` is the front door: theme, menu and the first formulas.
- `views/` has one short file for each page.
- `formulator/` has the thinking. `texture_model.py` is the machine learning, `formulas.py` the stability theory, `feel.py`
  the feel estimates, `rules.py` the country rules, `optimiser.py` the search, `claude.py` the Ask Claude button.
  `interactive.py` puts the pages from `web/` on screen and passes messages between them and Python.
- `web/` has the look (`theme.css` holds every colour) and the three interactive pages. They share `shared.css` and `shared.js`.
- `data/` has the tables. Add an ingredient, product or rule by adding a row.

The stability rules exist twice, in `formulator/formulas.py` and `web/shared.js`, so the page can answer while you drag a
slider. Change a rule in both.

## The texture model

`python formulator/texture_model.py` trains and tests the model again and rewrites the two `results-` files in `data/`.
The Machine learning page reads its numbers from those files.

It learned from Safta et al. 2023, *Plants* 12(2):248, <https://doi.org/10.3390/plants12020248>, reused under CC BY 4.0. It
gives no number outside the range that paper tested. All sources are in `data/references.csv`.
