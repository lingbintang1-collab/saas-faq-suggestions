import argparse
import json
import sys

sys.path.insert(0, "src")
from faq_suggestions import FaqSuggestionService, InfraiGateway, SuggestionRequest, seed_vectors


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed and query related SaaS FAQs")
    parser.add_argument("--seed", action="store_true")
    parser.add_argument("--collection", help="collection to create when seeding")
    parser.add_argument("--tenant", default="acme")
    parser.add_argument("--stage", default="admin")
    parser.add_argument("--text", default="remove a former teammate")
    args = parser.parse_args()
    gateway = InfraiGateway()
    if args.seed:
        if not args.collection:
            parser.error("--seed requires --collection")
        seed_vectors(gateway, args.collection)
        print(f"Seeded {args.collection}")
        return
    result = FaqSuggestionService(gateway, collection=args.collection or "saas-faq").suggest(
        SuggestionRequest(args.tenant, args.stage, args.text)
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
