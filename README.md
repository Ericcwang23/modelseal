# ModelSeal

Open-source tool for fingerprinting and verifying large language models. Based on the finding that a single output token is enough to distinguish one model from another.

## The Problem

When you call an LLM through an API aggregator or reseller, how do you know the model answering is actually the one they said it would be? ModelSeal addresses this by asking an LLM trivial questions — "pick a random number between 1 and 100" — and recording just the first token of its response. Every model has a distinctive distribution over these answers, and that distribution is hard to fake.

The method was introduced in "One Token Is Enough" (Bruckner, 2026), which tested 165 models via OpenRouter with 326,047 requests and achieved a 7.3% equal error rate. ModelSeal implements that protocol as a desktop application you can run locally.

## How It Works

ModelSeal sends trivial prompts across 4 languages (English, Russian, Chinese, Arabic) and 10 task types — random numbers, letters, colors, animals, cities, coin flips, and so on. Each combination is a "probe cell." With 40 cells and 30 samples each, it builds an empirical distribution of the model's answers. Jensen-Shannon divergence then measures how far that distribution sits from a reference fingerprint. Same model, same vendor: divergence is low. Different model: divergence is high. That gap is what makes verification possible.

The tool ships with reference fingerprints for 170 models, extracted from the paper's open dataset on Zenodo.

## Using It

ModelSeal is designed to work as a standalone desktop application — double-click the exe, fill in your API endpoint and key, and run a verification. No Python or Node.js installation required. The desktop build is in progress.

If you prefer the command line, the Python core library works on its own:

	pip install modelseal
	modelseal verify --base-url https://api.openai.com/v1 --model gpt-4o

You bring your own API key and endpoint. ModelSeal never stores or transmits your credentials to anyone.

## Project Layout

The Python core (`modelseal/`) handles probe definitions, collection, normalization, fingerprinting, and verification. It is importable and scriptable without the desktop app. The FastAPI sidecar (`modelseal/api/`) exposes that core over a local HTTP server. The desktop application (`apps/desktop/`) is a Tauri 2 + React frontend that talks to the sidecar, renders the probe matrix and results, and lets you configure endpoints and view verification reports.

## Citation

If this tool is useful in your work, please cite the original paper:

	Bruckner, T. (2026). One Token Is Enough: Fingerprinting and Verifying Large Language Models from Single-Token Output Distributions. arXiv:2607.10252. https://arxiv.org/abs/2607.10252

The paper's open data and analysis code are also available:

- Data: https://doi.org/10.5281/zenodo.21278557
- Code: https://doi.org/10.5281/zenodo.21278793

## License

MIT. See [LICENSE](LICENSE).
