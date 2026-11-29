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

## Deploy to Azure App Service

The app can load its Parquet file from a private Azure Blob Storage container.
At startup it downloads the blob to temporary local storage using the App
Service's managed identity; no storage key is needed in app settings.

1. In the Azure portal, create a **StorageV2** storage account and a private
   container (for example, `statbel-data`). Upload
   `OPENDATA_MAP_2017-2024.parquet` to the container.
2. Create an **App Service** web app using **Linux** and Python **3.14**. For a
   low-traffic demonstration, the Free (F1) plan may be
   available in your region; it has strict shared-resource limits and no SLA.
   Check the price shown in the portal before creating resources. Storage,
   networking, and usage beyond free quotas can still incur charges.
3. In the web app, open **Identity** and enable the system-assigned identity.
   In the storage account or container's **Access control (IAM)**, assign that
   identity the **Storage Blob Data Reader** role.
4. In the web app's **Environment variables** settings, add:

   | Name | Value |
   | --- | --- |
   | `STATBEL_STORAGE_ACCOUNT_URL` | `https://<storage-account-name>.blob.core.windows.net` |
   | `STATBEL_BLOB_CONTAINER` | `statbel-data` |
   | `STATBEL_BLOB_NAME` | `OPENDATA_MAP_2017-2024.parquet` |
   | `SCM_DO_BUILD_DURING_DEPLOYMENT` | `1` |

5. In **Deployment Center**, connect the GitHub repository and select the
   `feature/deploy-code` branch. Push the branch to GitHub first if it isn't
   there yet. App Service's build automation installs the locked dependencies
   from `pyproject.toml` and `uv.lock`.
6. In **Configuration > General settings**, set the startup command to:

   ```sh
   gunicorn --bind=0.0.0.0 --timeout 600 app:server
   ```

   Save and restart the web app. Visit its `https://<app-name>.azurewebsites.net`
   address and check **Log stream** if startup fails.

The web app is publicly reachable at its Azure hostname unless you restrict
access. Add a budget alert in **Cost Management** and review the free-plan
limits before sharing the URL. The map's CARTO basemap also requires visitors'
browsers to have internet access.
