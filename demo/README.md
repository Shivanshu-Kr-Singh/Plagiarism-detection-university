# Live demo

Two ways to run the same demo. Both show the 50-student class, the interactive collusion graph, each student's paper and
the explanation of every link, and both are read only.

| | **Static site (recommended)** | Full container |
| --- | --- | --- |
| Where | GitHub Pages | any host that runs Docker with about 1 GB of RAM |
| Cost | free, no card | Hugging Face Docker Spaces and most hosts now charge |
| Needs a server | no: the browser replays recorded answers | yes: site, API, database and model in one container |
| Always on | yes, never sleeps | depends on the host |
| Answers come from | the real engine, recorded once | the real engine, live |
| Source | `demo/static-data` | `demo/Dockerfile` |

## 1. Static site on GitHub Pages (free)

Every number the demo can show is known in advance because it is read only. `scripts/demo_data/export_static_demo.py` asks the
real API for all of it and saves JSON files in `demo/static-data`: the graph at each of the 16 slider positions, all 50
papers, and the explanation of every linked pair. The website replays them in the browser (`frontend/src/staticDemo.js`),
so nothing runs on a server.

One-time setup, about a minute:

1. Open the repository on GitHub, then **Settings, Pages**.
2. Under **Build and deployment**, set **Source** to **GitHub Actions**.
3. Open the **Actions** tab, choose **Deploy live demo (GitHub Pages)** and press **Run workflow**.

It publishes at `https://<your-user>.github.io/<repository>/` and redeploys on every push that changes the frontend or the data.

Build and try it locally:

```bash
cp -r demo/static-data frontend/public/demo-data
cd frontend && npm ci
REACT_APP_STATIC_DEMO=true REACT_APP_DEMO=true REACT_APP_API_URL="" PUBLIC_URL=. npm run build
npx serve build        # or: python3 -m http.server --directory build
```

What is different from the live app: nothing is computed on the fly, so only the recorded pairs can be explained and the
highlighted side-by-side report is not included. Everything else is the real interface.

## 2. Full container

```bash
docker build -f demo/Dockerfile -t plagiarism-demo .
docker run --rm -p 7860:7860 plagiarism-demo        # http://localhost:7860
```

Open <http://localhost:7860>. The first start takes about 20 seconds while the database loads. In this mode every request
is answered live: the FastAPI backend, a MariaDB database and the Sentence-BERT model, with `DEMO_MODE` refusing every write
except sign-in and "explain this flag".

Publishing it needs a host that runs Docker with enough memory for the model. Hugging Face Docker Spaces used to be free but
are now a paid feature. If you have one, `.github/workflows/deploy-demo.yml` deploys to it: add the `HF_TOKEN` secret and the
`HF_SPACE` variable (`your-name/space-name`), then run **Deploy live demo**. Nothing happens until `HF_SPACE` is set.

## Refreshing the data

After re-seeding a local stack (`python scripts/demo_data/seed_demo.py --wipe --yes`), run:

```bash
python scripts/demo_data/export_static_demo.py      # for the static site  -> demo/static-data
scripts/demo_data/export_snapshot.sh                # for the full container -> demo/snapshot
```

and commit the changed folders.
