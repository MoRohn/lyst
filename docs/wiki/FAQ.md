# FAQ

### Do I need a model or an API key to use Lyst?
No. Without a model Lyst runs on rules and templates, and every number still comes from SQL. A model improves
understanding and wording. See [Models](Models.md).

### Can a model make up a number in an answer?
No. Numbers come from queries over approved definitions, and Validate recomputes them independently. If a model
rewrites the narrative and its text contains a number no tool produced, Lyst keeps its own template text. In the AI SDK
stream, a figure appears only once it matches a value Lyst computed.

### Is my data sent to OpenRouter or another provider?
Dataset rows are never sent. External providers receive nothing unless the workspace allows it, and then only
redacted text. An owner or admin can turn external providers off, and the `offline` profile uses a local model only.

### Can I use a local model?
Yes. Set `LYST_LLM_BASE_URL` and `LYST_LLM_MODEL` for any OpenAI-compatible server (Ollama, llama.cpp, vLLM). This
path is covered by mocked tests and has not yet been run end to end on the development machine.

### What does "Verified" mean, exactly?
Every check in the answer's validation passed: period coverage, freshness, bridges that close, and the metric
recomputed from its parts matching the SQL value (and, for high-stakes answers, a recomputation from raw rows).
"Verified with warnings" and "not verified" are shown just as plainly.

### What happens when my question is ambiguous?
Lyst asks one question with choices taken from the workspace (for example, which of two approved metrics "margin"
means) instead of guessing. You can also map the word for everyone, which another admin approves.

### Will Lyst change my data or act on its own?
It reports, suggests and prepares. Fixes to data go through the quality review with approval and Undo; monitors,
schedules, event rules, new connections and new skills start only after approval; and the default autonomy level,
Suggest, executes nothing. See [Autonomy and automation](Autonomy-and-Automation.md).

### What if Lyst is wrong?
Mark the answer **Wrong** and add a correction. The answer stops being reused or cited, its saved analysis is held
back, and the correction becomes validated team memory. Any verdict can be undone.

### Which data sources can I connect?
Files (Excel, CSV, JSON, Parquet, Word, PowerPoint, HTML, Markdown, PDF text), PostgreSQL, SQLite, REST JSON APIs and
files at a URL. MySQL, SQL Server, warehouses and GraphQL are planned. See [Working with data](Working-with-Data.md).

### Can I see and rerun the code behind an answer?
Yes. Every answer lists its governed queries, and exploration, labeling and label-audit answers include a pandas
script and a notebook that reproduce the figures. See [Exploring and labeling data](Exploring-and-Labeling-Data.md).

### How many people can use one installation?
One engine process owns the database files, with per-workspace quotas, priority and fairness between workspaces.
Distributed services come only when measured load calls for them. See [Architecture](Architecture.md).

### How do I keep it safe?
Keep the master key's recovery copy offline and apart from backups, put TLS at a reverse proxy, use OIDC for teams,
and run `lyst doctor`. See [Security and governance](Security-and-Governance.md).

### Can I run it in Docker or Kubernetes?
A Dockerfile and Compose files (including an air-gapped stack) are in the repository but have not yet been run on a
Docker host. The master key can be mounted from Docker or Kubernetes secrets. Kubernetes manifests are not provided.

### What licence is Lyst under?
GNU AGPL-3.0-only. If you run a modified Lyst as a network service, you must offer its users the modified source.

### Where do I report a problem or check what is missing?
Open an issue on [GitHub](https://github.com/MoRohn/lyst/issues). Known gaps are listed in
[docs/GAPS.md](https://github.com/MoRohn/lyst/blob/main/docs/GAPS.md).
