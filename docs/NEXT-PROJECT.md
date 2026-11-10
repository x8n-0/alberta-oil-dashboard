# Next project: "Ask the oil data" LLM assistant with an evaluation set

Copied from my project plan (2026-10-30) so it travels with the code.

- **Why:** many of the roles I'm applying to ask for a built LLM, RAG or agent application. I use AI tools for development but have not built an AI application yet.
- **Build:** a question-answering assistant over the oil-production dataset. It translates a question into a SQL query against the SQLite model (`data/processed/oil.db`), runs it, and answers with the figures and the query shown. Add a test set of 25-40 questions with known answers and a script that scores the assistant.
- **Minimum version:** natural-language to SQL with a read-only connection, plus the evaluation script. Stretch: retrieval over the data-quality notes (see "Data cleaning findings" in the README), and a refusal path for questions the data cannot answer.
- **Stack:** Python, an LLM API, SQLite, pytest for the evaluation script.
- **Show it:** "Built an LLM assistant that answers questions over the oil dataset via generated SQL, with a 30-question evaluation set." Report the real score, whatever it is.
- **Watch for:** keep the database connection read-only and log the generated SQL. The evaluation set is the part that shows engineering judgment.
- **Effort:** about 5-7 days.

## Rules
- Build it for real before it goes on a resume; every resume line must match what was built.
- No invented numbers. Add a metric only if it was measured.
- Keep scope small: finish the minimum version first.
- Never commit an LLM API key. Put it in a `.env` file and add `.env` to `.gitignore`.
