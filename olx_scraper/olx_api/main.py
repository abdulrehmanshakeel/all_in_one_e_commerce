import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from olx_engine.database import query_ads
from olx_engine.scraper import fetch_live_olx, CATEGORY_KEYWORDS


async def main():
    try:
        from apify import Actor
        async with Actor:
            actor_input = await Actor.get_input() or {}
            query = actor_input.get("query") or ""
            category = actor_input.get("category", "All")
            city = actor_input.get("city", "All")
            condition = actor_input.get("condition", "All")
            featured_only = bool(actor_input.get("featured_only", False))
            limit = int(actor_input.get("limit", 20))

            Actor.log.info(
                f"Starting OLX scrape: query='{query}', category='{category}', "
                f"city='{city}', limit={limit}"
            )

            ads = query_ads(
                limit=limit,
                category=category if category and category != "All" else None,
                city=city if city and city != "All" else None,
                condition=condition if condition and condition != "All" else None,
                featured_only=featured_only,
                search=query or None,
            )

            if not ads:
                target_kw = query or CATEGORY_KEYWORDS.get(category, "laptops")
                ads = fetch_live_olx(
                    keyword=target_kw,
                    category=category if category != "All" else "Electronics & Computers",
                    limit=limit,
                    max_pages=1,
                    headless=True,
                )

            Actor.log.info(f"Extracted {len(ads)} OLX classified ad records. Pushing to Apify Dataset...")
            await Actor.push_data(ads)
            Actor.log.info("OLX scraping completed successfully!")
    except ImportError:
        print("Running in standalone mode without apify package...")
        ads = query_ads(limit=10)
        print(f"Retrieved {len(ads)} OLX classified ad records.")


if __name__ == "__main__":
    asyncio.run(main())
