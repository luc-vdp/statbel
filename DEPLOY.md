# Deployment

The application expects `data/OPENDATA_MAP_2017-2024.parquet` unless
`STATBEL_DATA_PATH` is set. The Parquet file is excluded from Git, so keep the
runtime data outside the repository or copy it into a container before
deployment.

## Google Cloud Run

The included [Dockerfile](Dockerfile) installs the locked Python dependencies
and packages the local data file in the image.

### 1. Prerequisites

Install and authenticate the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install):

```sh
gcloud auth login
gcloud services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com
gcloud config set project <google-cloud-project-id>
gcloud config set run/region <region>
```

Enable billing for the project. Choose a region that supports Cloud Run and
is appropriate for your users.

### 2. Add the data file

Place `OPENDATA_MAP_2017-2024.parquet` in `data/`. The Docker build copies it
into the image. Do not commit the Parquet file to Git.

### 3. Build and deploy

Create an Artifact Registry repository once:

```sh
gcloud artifacts repositories create statbel \
  --repository-format=docker \
  --location=<region>
```

Build and deploy in one command:

```sh
gcloud run deploy statbel \
  --source=. \
  --region=<region> \
  --allow-unauthenticated \
  --port=8080 \
  --memory=2Gi \
  --cpu=2 \
  --timeout=600 \
  --concurrency=80
```

Cloud Run supplies the `PORT` environment variable and the container binds to
it. The command prints the public service URL. Use the Cloud Console or
`gcloud run services update` if you later need authentication or custom
settings.

To build the image explicitly instead of using the source deploy flow:

```sh
IMAGE=<region>-docker.pkg.dev/<google-cloud-project-id>/statbel/statbel
gcloud builds submit --tag "$IMAGE"
gcloud run deploy statbel \
  --image="$IMAGE" \
  --region=<region> \
  --allow-unauthenticated \
  --port=8080 \
  --memory=2Gi \
  --cpu=2 \
  --timeout=600
```

Set an Artifact Registry repository location and Cloud Run region consistently.
Cloud Run charges for CPU, memory, and requests; set a service budget alert and
review [Cloud Run pricing](https://cloud.google.com/run/pricing) before sharing
the URL. The map's CARTO basemap also requires visitors' browsers to have
internet access.

## Azure App Service

The app can load its Parquet file from a private Azure Blob Storage container.
At startup it downloads the blob to temporary local storage using the App
Service's managed identity; no storage key is needed in app settings.

1. In the Azure portal, create a **StorageV2** storage account and a private
   container (for example, `statbel-data`). Upload
   `OPENDATA_MAP_2017-2024.parquet` to the container.
2. Create an **App Service** web app using **Linux** and Python **3.14**. For a
   low-traffic demonstration, the Free (F1) plan may be available in your
   region. It has strict shared-resource limits and no SLA. Check the price
   shown in the portal before creating resources. Storage, networking, and
   usage beyond free quotas can still incur charges.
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
   branch you want to deploy. App Service's build automation installs the
   locked dependencies from `pyproject.toml` and `uv.lock`.
6. In **Configuration > General settings**, set the startup command to:

   ```sh
   gunicorn --bind=0.0.0.0 --timeout 600 app:server
   ```

   Save and restart the web app. Visit its
   `https://<app-name>.azurewebsites.net` address and check **Log stream** if
   startup fails.

The web app is publicly reachable at its Azure hostname unless you restrict
access. Add a budget alert in **Cost Management** and review the free-plan
limits before sharing the URL.
