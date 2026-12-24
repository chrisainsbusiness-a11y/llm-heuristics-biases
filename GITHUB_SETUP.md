# Putting this project on GitHub (no command line needed)

1. Sign in at github.com and click **New repository** (the + in the top-right corner).
2. Name it `llm-heuristics-biases`, set it to **Public**, and click **Create repository**. Don't add a README; this folder already has one.
3. On the new repository's page, click **uploading an existing file**. Drag in **everything inside this folder**, including the `_extensions` folder. (If your browser won't upload folders, use GitHub Desktop or upload the folder contents in batches.) Click **Commit changes**.
4. Go to **Settings → Pages**. Under "Build and deployment", set Source to **Deploy from a branch**, Branch to **main** and folder to **/ (root)**, then click **Save**.
5. After a minute or two, the site is live at `https://chrisainsbusiness-a11y.github.io/llm-heuristics-biases/`.
6. Open `README.md` on GitHub, click the pencil icon, replace `chrisainsbusiness-a11y` with your GitHub username, and commit.

To update the paper later: edit `paper.qmd`, run `quarto render paper.qmd`, copy the new `paper.html` over `index.html`, and upload both files again.

Before uploading, double-check that no file contains an API key. The scripts read keys from environment variables, so none should.
