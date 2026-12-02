import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from alibaba_engine.database import query_products
from alibaba_engine.scraper import fetch_live_alibaba, CATEGORY_KEYWORDS


async def main():
    try:
        from apify import Actor
        async with Actor:
            actor_input = await Actor.get_input() or {}
            query = actor_input.get("query") or ""
            category = actor_input.get("category", "All")
            country = actor_input.get("country", "All")
            verified_only = bool(actor_input.get("verified_only", False))
            trade_assurance = bool(actor_input.get("trade_assurance", False))
            limit = int(actor_input.get("limit", 20))

            Actor.log.info(
                f"Starting Alibaba scrape: query='{query}', category='{category}', "
                f"country='{country}', verified_only={verified_only}, limit={limit}"
            )

            products = query_products(
                limit=limit,
                category=category if category and category != "All" else None,
                country=country if country and country != "All" else None,
                verified_only=verified_only,
                trade_assurance=trade_assurance,
                search=query or None,
            )

            if not products:
                target_kw = query or CATEGORY_KEYWORDS.get(category, "laptops")
                products = fetch_live_alibaba(
                    keyword=target_kw,
                    category=category if category != "All" else "Electronics",
                    limit=limit,
                    max_pages=1,
                    headless=True,
                )

            Actor.log.info(f"Extracted {len(products)} Alibaba product records. Pushing to Apify Dataset...")
            await Actor.push_data(products)
            Actor.log.info("Alibaba scraping completed successfully!")
    except ImportError:
        print("Running in standalone mode without apify package...")
        products = query_products(limit=10)
        print(f"Retrieved {len(products)} Alibaba product records.")


if __name__ == "__main__":
    asyncio.run(main())
