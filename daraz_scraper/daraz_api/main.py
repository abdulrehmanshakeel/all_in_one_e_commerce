import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from daraz_engine.database import query_products
from daraz_engine.scraper import fetch_live_daraz, CATEGORY_KEYWORDS


async def main():
    try:
        from apify import Actor
        async with Actor:
            actor_input = await Actor.get_input() or {}
            query = actor_input.get("query") or ""
            category = actor_input.get("category", "All")
            location = actor_input.get("location", "All")
            in_stock_only = bool(actor_input.get("in_stock_only", False))
            min_rating = actor_input.get("min_rating")
            limit = int(actor_input.get("limit", 20))

            Actor.log.info(
                f"Starting Daraz scrape: query='{query}', category='{category}', "
                f"location='{location}', limit={limit}"
            )

            products = query_products(
                limit=limit,
                category=category if category and category != "All" else None,
                location=location if location and location != "All" else None,
                in_stock_only=in_stock_only,
                min_rating=float(min_rating) if min_rating else None,
                search=query or None,
            )

            if not products:
                target_kw = query or CATEGORY_KEYWORDS.get(category, "laptops")
                products = fetch_live_daraz(
                    keyword=target_kw,
                    category=category if category != "All" else "Electronics",
                    limit=limit,
                    max_pages=1,
                    headless=True,
                )

            Actor.log.info(f"Extracted {len(products)} Daraz product records. Pushing to Apify Dataset...")
            await Actor.push_data(products)
            Actor.log.info("Daraz scraping completed successfully!")
    except ImportError:
        print("Running in standalone mode without apify package...")
        products = query_products(limit=10)
        print(f"Retrieved {len(products)} Daraz product records.")


if __name__ == "__main__":
    asyncio.run(main())
