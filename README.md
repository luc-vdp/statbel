# statbel
Belgian statistics

## Development environment

Install [uv](https://docs.astral.sh/uv/getting-started/installation/), then run:

```sh
uv sync
```

This creates the project virtual environment in `.venv` and installs Dash 4.5.
Run Python commands in the environment with `uv run`, for example:

```sh
uv run python -c "import dash; print(dash.__version__)"
```

## Accident map

Place the Statbel Parquet dataset at
`data/OPENDATA_MAP_2017-2024.parquet`, then start the app:

```sh
uv run python app.py
```

Open <http://127.0.0.1:8050>. The map initially shows 2024; use the year
selector to explore other years or all years. The app reads Belgian Lambert 72
coordinates from the dataset and displays records with valid Belgian locations.
Parquet files in `data/` are excluded from Git.
The map uses CARTO Positron tiles rather than the OpenStreetMap community tile
server. Map tiles are loaded by the browser from CARTO and require internet
access.

To load the file from another location, set `STATBEL_DATA_PATH` to its path
before starting the app.

## Deployment

See [DEPLOY.md](DEPLOY.md) for Azure App Service and Google Cloud Run deployment
instructions.
