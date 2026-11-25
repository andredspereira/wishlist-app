# 🎁 Wishlists

A small personal Streamlit app to **rank, compare and plan** the things you want to buy: guitars and gear, cookware, office supplies, clothes, anything else.

- **Compare**: cards with the image, price and main characteristics for each category, ranked. You can also switch to a side-by-side table.
- **When to buy**: a "buy by" date for each item, a monthly spending chart, and an editable schedule.
- **Savings**: what you still need, how much to save each month to hit your dates, a check against your monthly budget, and a "what can I afford, and when?" planner.
- **People**: one wishlist per person, with names you type in. Add more people from the sidebar.
- **Add items by pasting a shop link.** The app reads the name, brand, price, image and specs where the shop allows it. Anything can also be typed in by hand, including an image URL.

## Run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

The password is `wishlistapp` (change it with the `APP_PASSWORD` secret). Without GitHub secrets, data is saved to `data/wishlists.json`.

## Deploy on Streamlit Community Cloud

Streamlit Cloud wipes the app's disk whenever it restarts or wakes up from sleep, so the data is saved to **GitHub** instead. It lives in `wishlists.json` on a separate `data` branch of this repo. The app is deployed from `main`, so saving data never triggers a redeploy. The `data` branch is created automatically on the first save.

1. **Create a token** at <https://github.com/settings/personal-access-tokens/new> (fine-grained):
   - Repository access: *Only select repositories* → `wishlist-app`
   - Permissions → Repository → **Contents: Read and write**
   - Pick a long expiry; GitHub emails you before it expires.
2. **Deploy** at <https://share.streamlit.io> → *Create app* → repo `andredspereira/wishlist-app`, branch `main`, file `app.py`.
3. Open the app's **Settings → Secrets** and paste:

```toml
GITHUB_TOKEN = "github_pat_…"
GITHUB_REPO = "andredspereira/wishlist-app"
# optional
# APP_PASSWORD = "wishlistapp"
# DATA_BRANCH = "data"
```

The sidebar note "Saving to a local file…" disappears once the secrets are working.

### Good to know
- The password screen is light protection. The repo is public, so anyone could read `wishlists.json` on the `data` branch.
- Some shops (Amazon, for example) block automatic reading, or show prices only via JavaScript. The app tells you what it couldn't find, and you fill in the rest.
- Images are linked from the shop, not copied. If a shop removes an image, the card shows a placeholder; paste a new image URL in *Edit*.
- If two people save at the same moment, the changes are merged item by item.
- **Settings → Export** downloads a full JSON backup at any time.

## Tests

```bash
pytest -q
```
