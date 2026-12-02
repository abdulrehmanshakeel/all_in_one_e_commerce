import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from walmart_engine.database import query_products
from walmart_engine.scraper import fetch_live_walmart, CATEGORY_KEYWORDS


async def main():
    try:
        from apify import Actor
        async with Actor:
            actor_input = await Actor.get_input() or {}
            query = actor_input.get("query") or ""
            category = actor_input.get("category", "All")
            marketplace_only = bool(actor_input.get("marketplace_only", False))
            in_stock_only = bool(actor_input.get("in_stock_only", False))
            exclude_sponsored = bool(actor_input.get("exclude_sponsored", False))
            min_rating = actor_input.get("min_rating")
            limit = int(actor_input.get("limit", 20))

            Actor.log.info(
                f"Starting Walmart scrape: query='{query}', category='{category}', "
                f"marketplace_only={marketplace_only}, limit={limit}"
            )

            products = query_products(
                limit=limit,
                category=category if category and category != "All" else None,
                marketplace_only=marketplace_only,
                in_stock_only=in_stock_only,
                exclude_sponsored=exclude_sponsored,
                min_rating=float(min_rating) if min_rating else None,
                search=query or None,
            )

            if not products:
                target_kw = query or CATEGORY_KEYWORDS.get(category, "laptops")
                products = fetch_live_walmart(
                    keyword=target_kw,
                    category=category if category != "All" else "Electronics",
                    marketplace_only=marketplace_only,
                    limit=limit,
                    max_pages=1,
                    headless=True,
                )

            Actor.log.info(f"Extracted {len(products)} Walmart product records. Pushing to Apify Dataset...")
            await Actor.push_data(products)
            Actor.log.info("Walmart scraping completed successfully!")
    except ImportError:
        print("Running in standalone mode without apify package...")
        products = query_products(limit=10)
        print(f"Retrieved {len(products)} Walmart product records.")


if __name__ == "__main__":
    asyncio.run(main())
