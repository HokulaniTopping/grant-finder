# Deploying Grant Finder to Cloud Run

How the live app is set up, and how to set it up again. After setup, every merge
to the default branch redeploys the app (`deploy` job in `.github/workflows/ci.yml`).

```
GitHub merge ─► CI checks ─► deploy job ─(Workload Identity, no key)─► Cloud Build ─► Cloud Run
                                                                                       │
                                     Secret Manager ─► DATABASE_URL, OPENAI_API_KEY,   │
                                                       LLM_GATEWAY_URL, LOGFIRE_TOKEN ─┘
                                     Neon ◄── connects as grant_finder_app (least privilege)
```

| Setting | Value |
|---|---|
| Service | `grant-finder` |
| Region | `us-west1` (Oregon, closest to Hawaiʻi) |
| Max instances | 2 |
| Runtime service account | `grant-finder-run` (can only read the four secrets) |
| Deploy service account | `grant-finder-deploy` (used by GitHub Actions) |
| Database role | `grant_finder_app` (see `db/migrations/20261202204600_create_app_role.sql`) |

## Part 1: The app's database role (your Mac and the Neon console)

1. Run the migration that creates the role, from the repo:
   ```bash
   npx dbmate migrate
   npx dbmate status        # Pending: 0
   ```
2. Make a password, on your Mac:
   ```bash
   python3 -c "import secrets; print(secrets.token_urlsafe(24))"
   ```
3. In the Neon console, open **SQL Editor** and run this with that password pasted in:
   ```sql
   ALTER ROLE grant_finder_app WITH LOGIN PASSWORD 'PASTE-THE-PASSWORD';
   ```
4. Build the app's connection string. Take your `DATABASE_URL` from `.env` and change only the
   user and password:
   ```
   postgresql://grant_finder_app:PASTE-THE-PASSWORD@SAME-HOST/neondb?sslmode=require&channel_binding=require
   ```
   Keep it somewhere safe for Part 2. Do not put it in Git. Your `.env` keeps the owner
   connection, which migrations and `db/seed.py` need.
5. Check that it works before deploying:
   ```bash
   DATABASE_URL='THE-APP-CONNECTION-STRING' uv run fastapi dev app/main.py
   ```
   Find grants, save one, and change its status. If those work, the role has what the app needs.

## Part 2: Google Cloud (Cloud Shell)

Open [console.cloud.google.com](https://console.cloud.google.com), create a project for
Grant Finder with billing linked, then open **Cloud Shell** (the `>_` button, top right).
Run each block in order.

### 2.1 Variables

```bash
PROJECT_ID=your-project-id          # the ID shown in the project picker
REGION=us-west1
REPO=HokulaniTopping/grant-finder

gcloud config set project "$PROJECT_ID"
PROJECT_NUMBER=$(gcloud projects describe "$PROJECT_ID" --format='value(projectNumber)')
RUN_SA="grant-finder-run@$PROJECT_ID.iam.gserviceaccount.com"
DEPLOY_SA="grant-finder-deploy@$PROJECT_ID.iam.gserviceaccount.com"
```

If Cloud Shell restarts, run this block again before continuing.

### 2.2 Turn on the services

```bash
gcloud services enable run.googleapis.com cloudbuild.googleapis.com \
  artifactregistry.googleapis.com secretmanager.googleapis.com iamcredentials.googleapis.com
```

### 2.3 Store the secrets

Each value is typed at a hidden prompt, so it stays out of your shell history.

```bash
add_secret() {
  read -rsp "Value for $1: " value; echo
  printf '%s' "$value" | gcloud secrets create "$1" --data-file=- --replication-policy=automatic
  unset value
}
add_secret grant-finder-database-url      # the grant_finder_app string from Part 1, step 4
add_secret grant-finder-openai-api-key    # OPENAI_API_KEY from .env
add_secret grant-finder-llm-gateway-url   # LLM_GATEWAY_URL from .env
add_secret grant-finder-logfire-token     # LOGFIRE_TOKEN from .env
```

To change one later: `printf '%s' "NEW" | gcloud secrets versions add NAME --data-file=-`,
then redeploy.

### 2.4 The account the app runs as

It can read the four secrets and nothing else.

```bash
gcloud iam service-accounts create grant-finder-run --display-name="Grant Finder on Cloud Run"
for s in grant-finder-database-url grant-finder-openai-api-key \
         grant-finder-llm-gateway-url grant-finder-logfire-token; do
  gcloud secrets add-iam-policy-binding "$s" \
    --member="serviceAccount:$RUN_SA" --role=roles/secretmanager.secretAccessor
done

# Lets Cloud Build turn the source into a container image.
gcloud projects add-iam-policy-binding "$PROJECT_ID" \
  --member="serviceAccount:$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --role=roles/run.builder
```

### 2.5 The account GitHub deploys as (no key file)

GitHub proves which repository it is running for, and Google lets only this repository
use the deploy account. There is no key to leak.

```bash
gcloud iam service-accounts create grant-finder-deploy --display-name="GitHub Actions deployer"
for role in roles/run.sourceDeveloper roles/serviceusage.serviceUsageConsumer; do
  gcloud projects add-iam-policy-binding "$PROJECT_ID" \
    --member="serviceAccount:$DEPLOY_SA" --role="$role"
done
gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/iam.serviceAccountUser
# Cloud Build runs as the default compute account, so the deployer must be able to act as it too.
gcloud iam service-accounts add-iam-policy-binding \
  "$PROJECT_NUMBER-compute@developer.gserviceaccount.com" \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/iam.serviceAccountUser

gcloud iam workload-identity-pools create github --location=global \
  --display-name="GitHub Actions"
gcloud iam workload-identity-pools providers create-oidc grant-finder-repo \
  --location=global --workload-identity-pool=github \
  --issuer-uri="https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository=assertion.repository" \
  --attribute-condition="assertion.repository == '$REPO'"
gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA" \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github/attribute.repository/$REPO"
```

### 2.6 Print the GitHub settings

```bash
cat <<EOF
gh variable set GCP_PROJECT_ID --body "$PROJECT_ID"
gh variable set GCP_REGION --body "$REGION"
gh variable set GCP_WORKLOAD_IDENTITY_PROVIDER --body "projects/$PROJECT_NUMBER/locations/global/workloadIdentityPools/github/providers/grant-finder-repo"
gh variable set GCP_DEPLOY_SERVICE_ACCOUNT --body "$DEPLOY_SA"
gh variable set GCP_RUN_SERVICE_ACCOUNT --body "$RUN_SA"
EOF
```

Copy the five printed lines and run them **in the repo on your Mac**. These are names, not
secrets, so they are repository variables, not GitHub secrets.

## Part 3: First deploy

1. Start it from your Mac: `gh workflow run CI --ref master`. You can also use GitHub →
   **Actions** → **CI** → **Run workflow**. Watch it with `gh run watch`.
2. When the deploy job finishes, make the app public, once, in Cloud Shell:
   ```bash
   gcloud run services add-iam-policy-binding grant-finder --region "$REGION" \
     --member=allUsers --role=roles/run.invoker
   gcloud run services describe grant-finder --region "$REGION" --format='value(status.url)'
   ```
   If the first command fails with an organization policy error, your Google account belongs
   to an organization that blocks public services. Use a personal Google account's project.
3. Open the printed URL on another device, such as your phone on cellular data. Find
   grants, save one, and reopen the private link.

From now on, every merged PR redeploys automatically after the checks pass.

## Part 4: Spending controls

- **Max instances**: set to 2 by the deploy job (`--max-instances 2`).
- **Budget alert**: Billing → **Budgets & alerts** → create a budget for this project, for
  example $10, with email alerts at 50%, 90%, and 100%.
- **Model key limit**: set a spending limit on the gateway key in the course gateway's
  dashboard, or ask the instructor how limits are set on course keys.

## When something goes wrong

- **Deploy job fails with a permission error**: copy the error from the Actions log. It names
  the missing permission; grant that role to `grant-finder-deploy`.
- **App returns 500s after deploy**: Cloud Run → `grant-finder` → **Logs**. A database error
  that mentions `permission denied` means a new table needs a `GRANT` to `grant_finder_app`
  in a new migration.
- **Logfire**: traces from Cloud Run show up in the same project's Live view.
