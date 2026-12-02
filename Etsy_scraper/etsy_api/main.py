import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from etsy_engine.database import query_listings
from etsy_engine.scraper import fetch_live_etsy, CATEGORY_KEYWORDS


async def main():
    try:
        from apify import Actor
        async with Actor:
            actor_input = await Actor.get_input() or {}
            query = actor_input.get("query") or ""
            category = actor_input.get("category", "All")
            badge = actor_input.get("badge", "All")
            free_shipping = bool(actor_input.get("free_shipping", False))
            bestseller_only = bool(actor_input.get("bestseller_only", False))
            limit = int(actor_input.get("limit", 20))

            Actor.log.info(
                f"Starting Etsy scrape: query='{query}', category='{category}', "
                f"badge='{badge}', limit={limit}"
            )

            listings = query_listings(
                limit=limit,
                category=category if category and category != "All" else None,
                badge=badge if badge and badge != "All" else None,
                free_shipping=free_shipping,
                bestseller_only=bestseller_only,
                search=query or None,
            )

            if not listings:
                target_kw = query or CATEGORY_KEYWORDS.get(category, "laptops")
                listings = fetch_live_etsy(
                    keyword=target_kw,
                    category=category if category != "All" else "Handmade & Tech",
                    limit=limit,
                    max_pages=1,
                    headless=True,
                )

            Actor.log.info(f"Extracted {len(listings)} Etsy listing records. Pushing to Apify Dataset...")
            await Actor.push_data(listings)
            Actor.log.info("Etsy scraping completed successfully!")
    except ImportError:
        print("Running in standalone mode without apify package...")
        listings = query_listings(limit=10)
        print(f"Retrieved {len(listings)} Etsy listing records.")


if __name__ == "__main__":
    asyncio.run(main())
