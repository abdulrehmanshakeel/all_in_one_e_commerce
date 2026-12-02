import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ebay_engine.database import query_listings
from ebay_engine.scraper import fetch_live_ebay, CATEGORY_KEYWORDS


async def main():
    try:
        from apify import Actor
        async with Actor:
            actor_input = await Actor.get_input() or {}
            query = actor_input.get("query") or ""
            category = actor_input.get("category", "All")
            condition = actor_input.get("condition", "all")
            location = actor_input.get("location", "All")
            free_shipping = bool(actor_input.get("free_shipping", False))
            exclude_sponsored = bool(actor_input.get("exclude_sponsored", False))
            limit = int(actor_input.get("limit", 20))

            Actor.log.info(
                f"Starting eBay scrape: query='{query}', category='{category}', "
                f"condition='{condition}', limit={limit}"
            )

            listings = query_listings(
                limit=limit,
                category=category if category and category != "All" else None,
                condition=condition if condition and condition != "all" else None,
                location=location if location and location != "All" else None,
                free_shipping=free_shipping,
                exclude_sponsored=exclude_sponsored,
                search=query or None,
            )

            if not listings:
                target_kw = query or CATEGORY_KEYWORDS.get(category, "laptops")
                listings = fetch_live_ebay(
                    keyword=target_kw,
                    category=category if category != "All" else "Electronics",
                    condition=condition or "all",
                    limit=limit,
                    max_pages=1,
                    headless=True,
                )

            Actor.log.info(f"Extracted {len(listings)} eBay listing records. Pushing to Apify Dataset...")
            await Actor.push_data(listings)
            Actor.log.info("eBay scraping completed successfully!")
    except ImportError:
        print("Running in standalone mode without apify package...")
        listings = query_listings(limit=10)
        print(f"Retrieved {len(listings)} eBay listing records.")


if __name__ == "__main__":
    asyncio.run(main())
