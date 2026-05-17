# Clothing Data Monitor Bot

This project collects clothing product data from Amazon, Flipkart, and Meesho, stores it in SQLite, and can generate a weekly Sunday report.

## What it does
- Scrapes clothing categories: T-shirts, kurtis, jeans, athleisure, ethnic wear, dresses
- Stores data in `clothing_data.db`
- Supports weekly Sunday-only runs
- Does not clean automatically; data is kept until you explicitly delete it
- Writes a top-10 JSON report to `data/top_products.json`
- Includes `image_url` for each product in the JSON output
- Exposes a Vercel-friendly API endpoint via `api/top_products.py`

## Files
- `main.py` — orchestrates scraping, storage, reporting, and weekly output
- `scrapers/amazon_scraper.py`
- `scrapers/flipkart_scraper.py`
- `scrapers/meesho_scraper.py`
- `database/store_data.py`
- `analysis/analyze.py`
- `api/top_products.py` — Vercel API endpoint for latest JSON
- `.github/workflows/sunday_scrape.yml` — GitHub Actions weekly Sunday schedule

## Setup
1. Install Python (3.10+ recommended)
2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Run locally
### Continuous monitoring
```bash
python main.py
```

### One-time Sunday refresh
```bash
python main.py --once --sunday-only --output-json data/top_products.json
```

This will:
- only run if today is Sunday (UTC)
- delete all old stored records automatically
- scrape fresh product data
- save the top-10 report to `data/top_products.json`

If you want to delete all existing stored data at any time, use:
```bash
python main.py --once --delete-all --output-json data/top_products.json
```

## GitHub + Vercel Deployment
1. Initialize Git and commit the project:
   ```bash
   git init
   git add .
   git commit -m "Initial clothing data monitor bot"
   ```
2. Push to GitHub and connect this repository to Vercel.
3. In GitHub, add these repository secrets:
   - `TELEGRAM_BOT_TOKEN`
   - `TELEGRAM_CHAT_ID`
   - `DASHBOARD_URL` (optional)
4. The workflow in `.github/workflows/sunday_scrape.yml` will run every Sunday and produce fresh data and send a Telegram report.
5. The workflow in `.github/workflows/daily_cleanup.yml` will run every day and remove `data/top_products.json` once it is older than 3 days.
6. Vercel will automatically redeploy when `data/top_products.json` is updated.

## Fully automated behavior
- No need to open your PC.
- GitHub Actions runs the bot every Sunday automatically.
- Old weekly data is automatically removed after 3 days.
- Telegram report is sent automatically on Sunday if secrets are configured.

## Vercel endpoint
After deployment, the API endpoint will be available at:
```
https://<your-vercel-domain>/api/top_products
```

### Web dashboard
The dashboard is available at:
```
https://<your-vercel-domain>/index.html
```

## Notes
- Vercel can serve the JSON file via the API endpoint, but live scraping should happen via GitHub Actions.
- If you want a true 24/7 bot, run `python main.py` on a server or container.
