# Exploring and labeling data

Some data arrives with nobody to explain it: a support-ticket export, a customer list, a folder of survey answers.
Lyst can take the first look the way an analyst would, start the labeling of unlabeled text, audit labels people
already made, and hand you **the Python that reproduces every number** so the work continues in your own notebook.

Lyst suggests. It never relabels or changes the dataset; fixes go through the
[data quality review](Working-with-Data.md#data-quality-review), where each is approved and can be undone.

## Explore a messy dataset

Ask **"Explore the support_tickets dataset"**, **"Do an EDA of tickets"** or **"How should I clean tickets?"**

The answer **leads with a column audit**: for each column its dtype, nulls, null percentage, unique count, a sample
value and its most common values (capped at ten, so an id column cannot make it thousands long), with a
"Shape | Exact Dupes" line. Then Lyst reads every column as a person would:

| Written as | Read as |
|---|---|
| `$1.5k`, `1,200`, `(300)`, `12%` | Numbers with currency signs, separators, parentheses for negatives, percent or k |
| `03/04/2026`, `2026-04-03`, `April 3` | Dates in mixed formats, with day/month ambiguity counted |
| `yes`, `Y`, `true` | Yes/no flags |
| `N/A`, `-`, `none` | Placeholders that mean missing |

It reports each column's kind, fill, distinct values and range, and **every problem with its fix**: spellings of one
value, extra spaces, numbers, dates or flags stored as text, empty and constant columns, extreme values by Tukey's
fences, and duplicate and near-duplicate rows. It names the strongest relationships between columns (Pearson r,
Cramér's V) and proposes a **cleaning plan**. Outliers are flagged, never dropped.

<p align="center"><img src="images/explore-answer.png" alt="An exploration answer: rows and columns read, the things to clean or check, how full each column is, and what to do" width="90%"></p>

## Start labeling unlabeled data

Ask **"Suggest labels for the support tickets"**, **"Cluster the customers dataset"** or **"Write labeling
functions for the messages"**. On the cleaned data, Lyst:

1. **Groups free text by topic** with TF-IDF and seeded k-means, choosing k between 2 and 8 by silhouette, and names
   each group from its distinctive words.
2. **Turns those words into keyword labeling functions**, each with its coverage, overlap and conflict.
3. **Gives every row a weak label** by majority vote (the topic where no rule fires).
4. **Lists the rows to label by hand first**: where rules disagree, or a row sits between two topics.
5. **Picks a seed set** of typical rows per label.

A table without text is segmented on standardised numbers and one-hot categories, each group described by what sets
it apart, with unusual rows (robust z above 3.5) flagged. Checks cover separation, balance and rule conflict.

<p align="center"><img src="images/labels-answer.png" alt="A labeling answer: topics with their words, labeling functions with coverage and conflict, and rows to label first" width="90%"></p>

## Audit labels people made

Ask **"How consistent are the annotators?"**, **"Which items do annotators disagree on?"** or **"Check the label
quality"**. Lyst finds the labeled dataset from its columns (label, item, annotator, confidence, text) and reports
label shares, spellings that differ only by case or spaces, empty labels, rare classes, agreement as
**Krippendorff's alpha**, the confused label pairs, the outlying annotator and the items to adjudicate.

"Document the annotations dataset" or "Draft annotation guidelines" writes a **datasheet** or a **guideline draft**
from Lyst's own measurements: overview, data dictionary, open quality issues and related datasets.

## The Python comes with the answer

Exploration, labeling and label-audit answers carry a **pandas and NumPy script** under **Python code**, also in the
Markdown briefing. It is not a re-telling: it embeds, by source, the same functions Lyst ran, with the cleaning plan
and labeling functions as **editable literals**, and it prints the same column audit first.

- **Download › Python** gives a `.py` script in "percent" format (`# %%` cells), which runs as a plain file and opens
  as cells in Jupyter, VS Code and PyCharm.
- **Download › Notebook** gives the same source as a Jupyter `.ipynb`.
- It needs only `pandas>=2.2` and `numpy>=1.26`, and reads CSV, TSV, Parquet, JSON or Excel with every cell as text,
  the way it was written.

Run on the same data, the script **reproduces Lyst's figures**: the tests run the scripts and compare them with what
Lyst reported (`tests/test_explore.py`), including the same Krippendorff's alpha for a label audit.

<p align="center"><img src="images/python-code.png" alt="Python code under an answer, ready to download as a script or notebook" width="90%"></p>

Source: [`src/lyst/analyst/explore.py`](https://github.com/MoRohn/lyst/blob/main/src/lyst/analyst/explore.py),
[`eda_kit.py`](https://github.com/MoRohn/lyst/blob/main/src/lyst/analyst/eda_kit.py),
[`pycode.py`](https://github.com/MoRohn/lyst/blob/main/src/lyst/analyst/pycode.py) and
[`annotations.py`](https://github.com/MoRohn/lyst/blob/main/src/lyst/analyst/annotations.py).

**Next:** [Artifacts and deliverables](Artifacts-and-Deliverables.md)
