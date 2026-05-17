import argparse
import json
import os
import signal
import sys
import time
from datetime import datetime

import requests

from analysis.analyze import build_ranked_output, format_json, format_table
from database.store_data import StoreData
from scrapers.amazon_scraper import fetch_amazon_products
from scrapers.flipkart_scraper import fetch_flipkart_products
from scrapers.meesho_scraper import fetch_meesho_products


RUNNING = True


def _handle_signal(signum, frame):
    global RUNNING
    print("\nShutdown requested, stopping gracefully...")
    RUNNING = False


def _ensure_output_folder(path):
    folder = os.path.dirname(path)
    if folder and not os.path.exists(folder):
        os.makedirs(folder, exist_ok=True)


def write_output_json(products, output_path="data/top_products.json"):
    _ensure_output_folder(output_path)
    with open(output_path, "w", encoding="utf-8") as json_file:
        json.dump(products, json_file, indent=2, ensure_ascii=False)
    print(f"Wrote top product data to {output_path}")


def send_telegram_message(bot_token, chat_id, text):
    if not bot_token or not chat_id:
        return
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": True,
    }
    response = requests.post(url, json=payload, timeout=15)
    response.raise_for_status()
    return response.json()


def send_telegram_report(bot_token, chat_id, products, dashboard_url=None):
    if not bot_token or not chat_id:
        return
    if not products:
        return send_telegram_message(bot_token, chat_id, "Sunday Clothing Report: no data found.")
    lines = ["<b>Sunday Clothing Product Report</b>"]
    for idx, item in enumerate(products[:8], start=1):
        price = f"₹{int(item.get('avg_price'))}" if item.get("avg_price") is not None else "N/A"
        lines.append(
            f"{idx}. {item.get('product')} ({item.get('source')})\n"
            f"{item.get('category') or 'N/A'} | {item.get('demand_velocity') or 'N/A'} | {price} | sellers {item.get('sellers') or 'N/A'}"
        )
    if dashboard_url:
        lines.append(f"\nDashboard: {dashboard_url}")
    lines.append("\nData refreshed every Sunday and old data removed after 3 days.")
    send_telegram_message(bot_token, chat_id, "\n\n".join(lines))


def collect_and_store(store):
    print("Collecting latest clothing product data from Amazon, Flipkart, and Meesho...")
    amazon_products = fetch_amazon_products()
    flipkart_products = fetch_flipkart_products()
    meesho_products = fetch_meesho_products()

    store.save_products("Amazon", amazon_products)
    store.save_products("Flipkart", flipkart_products)
    store.save_products("Meesho", meesho_products)

    print(
        f"Saved {len(amazon_products)} Amazon, {len(flipkart_products)} Flipkart, and {len(meesho_products)} Meesho products."
    )


def report_top_products(store, top_n=10, output_path=None):
    products = store.query_top_products(limit=top_n)
    ranked = build_ranked_output(products, top_n=top_n)
    print("\nTop products (ranked by estimated demand velocity):\n")
    print(format_table(ranked))
    print("\nJSON output:\n")
    print(format_json(ranked))
    if output_path:
        write_output_json(ranked, output_path)
    return ranked


def cleanup_old_data(store, days_to_keep=3):
    print(f"Deleting product records older than {days_to_keep} days...")
    store.delete_old_records(older_than_days=days_to_keep)


def run_once(store, sunday_only=False, delete_all=False, cleanup_only=False, days_to_keep=3, output_path=None, top_n=10, telegram_bot_token=None, telegram_chat_id=None, dashboard_url=None):
    if cleanup_only:
        cleanup_old_data(store, days_to_keep=days_to_keep)
        return
    if sunday_only:
        today = datetime.utcnow().weekday()
        if today != 6:
            print("Today is not Sunday (UTC); exiting without scraping.")
            return
        print("Sunday refresh mode enabled: clearing previous records before scraping...")
        store.delete_all_records()
    elif delete_all:
        print("Deleting all historical product records before this run...")
        store.delete_all_records()
    collect_and_store(store)
    ranked = report_top_products(store, top_n=top_n, output_path=output_path)
    if sunday_only and telegram_bot_token and telegram_chat_id:
        try:
            send_telegram_report(telegram_bot_token, telegram_chat_id, ranked, dashboard_url=dashboard_url)
            print("Telegram report sent.")
        except Exception as exc:
            print(f"Failed to send Telegram message: {exc}")


def run_loop(interval_minutes=15):
    global RUNNING
    store = StoreData()
    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    first_run = True
    while RUNNING:
        try:
            collect_and_store(store)
            report_top_products(store, top_n=10)
            first_run = False
            if not RUNNING:
                break
            print(f"Waiting {interval_minutes} minute(s) before the next update...\n")
            time.sleep(interval_minutes * 60)
        except Exception as exc:
            print(f"Error during scraping cycle: {exc}")
            if not first_run:
                break
            time.sleep(30)
    store.close()
    print("Bot stopped.")


def parse_args():
    parser = argparse.ArgumentParser(description="Clothing data monitoring bot")
    parser.add_argument("--once", action="store_true", help="Run a single scraping cycle and exit")
    parser.add_argument("--sunday-only", action="store_true", help="Only run once if today is Sunday and refresh data by deleting old records")
    parser.add_argument("--delete-all", action="store_true", help="Delete all saved data before scraping (non-Sunday mode)")
    parser.add_argument("--cleanup-only", action="store_true", help="Delete records older than X days and exit")
    parser.add_argument("--days-to-keep", type=int, default=3, help="How many days of data to retain when cleaning")
    parser.add_argument("--telegram-bot-token", default=None, help="Telegram bot token for Sunday report notifications")
    parser.add_argument("--telegram-chat-id", default=None, help="Telegram chat id for Sunday notifications")
    parser.add_argument("--dashboard-url", default=None, help="Optional dashboard URL to include in Telegram reports")
    parser.add_argument("--output-json", default="data/top_products.json", help="Path to write weekly JSON output")
    parser.add_argument("--top-n", type=int, default=10, help="Number of top products to report")
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    telegram_bot_token = args.telegram_bot_token or os.getenv("TELEGRAM_BOT_TOKEN")
    telegram_chat_id = args.telegram_chat_id or os.getenv("TELEGRAM_CHAT_ID")
    dashboard_url = args.dashboard_url or os.getenv("DASHBOARD_URL")

    if args.once:
        print("Running one-time scraping cycle...")
        store = StoreData()
        run_once(
            store,
            sunday_only=args.sunday_only,
            delete_all=args.delete_all,
            cleanup_only=args.cleanup_only,
            days_to_keep=args.days_to_keep,
            output_path=args.output_json,
            top_n=args.top_n,
            telegram_bot_token=telegram_bot_token,
            telegram_chat_id=telegram_chat_id,
            dashboard_url=dashboard_url,
        )
        store.close()
    else:
        print("Starting clothing product monitoring bot... Press Ctrl+C to stop.")
        run_loop(interval_minutes=15)
