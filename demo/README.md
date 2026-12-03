# Live demo

A read-only copy of the app with the 50-student demo class, running in one container: the React site, the FastAPI
backend, a MariaDB database and the Sentence-BERT model. Visitors open the link, press **Explore as instructor**, and land on
the collusion graph. They can zoom and drag the graph, open any student's paper and ask for an explanation. Every
other change is refused, and the data is reloaded from `demo/snapshot` each time the container starts.

## Try it on your machine

```bash
docker build -f demo/Dockerfile -t plagiarism-demo .
docker run --rm -p 7860:7860 plagiarism-demo
```

Open <http://localhost:7860>. The first start takes about 20 seconds while the database loads.

## Publish it for free (about 5 minutes)

[Hugging Face Spaces](https://huggingface.co/spaces) runs Docker apps for free on 2 CPUs with 16 GB of RAM, which is
enough for the model. (Typical free hosts offer 512 MB and cannot run it.) Free Spaces go to sleep after a couple of days
without visitors and wake up on the next visit in about a minute.

1. Create a free account at huggingface.co.
2. **Create the Space:** New, Space, choose **Docker** (blank template) and **Public**. Note its name, for example
   `your-name/plagiarism-detection-demo`.
3. **Create a token:** Settings, Access Tokens, New token, role **Write**.
4. **In your GitHub repository** (Settings, Secrets and variables, Actions):
   - Secrets tab: add `HF_TOKEN` with the token.
   - Variables tab: add `HF_SPACE` with `your-name/plagiarism-detection-demo`.
5. Open the **Actions** tab, choose **Deploy live demo**, and press **Run workflow**. From then on every push to `main`
   that touches the app redeploys it.

The Space builds the image (5 to 10 minutes the first time). The public link is
`https://your-name-plagiarism-detection-demo.hf.space`, and you put that in the main README.

## What the demo does and does not allow

| Allowed | Refused |
| --- | --- |
| Sign in, browse all dashboards | Creating or changing users, courses, assignments |
| Collusion graph, zoom, drag, thresholds | Uploading submissions, grading |
| Open a student's paper, open the file | Changing passwords |
| **Explain this flag** (loads the model on first use) | The SQL playground |

## Refreshing the data

After re-seeding a local stack with `python scripts/demo_data/seed_demo.py --wipe --yes`, run
`scripts/demo_data/export_snapshot.sh` and commit the changed `demo/snapshot` folder.
