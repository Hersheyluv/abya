"""
Seed a demo user with a StyleProfile and a realistic ~35-item wardrobe.

Usage: python manage.py seed_demo [--username demo] [--password demo12345]

Idempotent: re-running clears and recreates the demo user's wardrobe/profile
rather than erroring on uniqueness constraints.
"""
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction

from wardrobe.models import StyleProfile, WardrobeItem

DEMO_ITEMS = [
    # tops
    dict(name="Navy Oxford Shirt", category="top", colour="navy blue", colour_family="navy",
         pattern="solid", style_tags=["formal", "minimalist"], formality=4, season="all",
         weather_suitability=["mild-cloudy", "cold-sunny"], warmth_rating=2),
    dict(name="White Crew Tee", category="top", colour="white", colour_family="neutral",
         pattern="solid", style_tags=["casual", "minimalist"], formality=1, season="summer",
         weather_suitability=["hot-sunny", "hot-cloudy"], warmth_rating=1),
    dict(name="Charcoal Turtleneck", category="top", colour="charcoal grey", colour_family="grey",
         pattern="solid", style_tags=["smart-casual", "minimalist"], formality=3, season="winter",
         weather_suitability=["cold-sunny", "cold-cloudy"], warmth_rating=4),
    dict(name="Red Flannel Shirt", category="top", colour="brick red", colour_family="red",
         pattern="checked", style_tags=["casual", "rugged"], formality=2, season="winter",
         weather_suitability=["cold-cloudy", "mild-cloudy"], warmth_rating=3),
    dict(name="Sky Blue Linen Shirt", category="top", colour="sky blue", colour_family="blue",
         pattern="solid", style_tags=["smart-casual"], formality=3, season="summer",
         weather_suitability=["hot-sunny", "mild-sunny"], warmth_rating=1),
    dict(name="Green Polo Shirt", category="top", colour="forest green", colour_family="green",
         pattern="solid", style_tags=["casual", "preppy"], formality=2, season="all",
         weather_suitability=["mild-sunny", "hot-sunny"], warmth_rating=1),
    dict(name="Black Silk Blouse", category="top", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["formal", "elegant"], formality=5, season="all",
         weather_suitability=["mild-cloudy", "cold-sunny"], warmth_rating=2),
    dict(name="Mustard Knit Sweater", category="top", colour="mustard yellow", colour_family="yellow",
         pattern="textured", style_tags=["smart-casual", "cozy"], formality=2, season="winter",
         weather_suitability=["cold-cloudy", "mild-cloudy"], warmth_rating=4),
    # bottoms
    dict(name="Dark Wash Slim Jeans", category="bottom", colour="dark indigo", colour_family="navy",
         pattern="solid", style_tags=["casual", "smart-casual"], formality=2, season="all",
         weather_suitability=["mild-cloudy", "mild-sunny", "cold-sunny"], warmth_rating=3),
    dict(name="Charcoal Wool Trousers", category="bottom", colour="charcoal grey", colour_family="grey",
         pattern="solid", style_tags=["formal", "minimalist"], formality=5, season="winter",
         weather_suitability=["cold-sunny", "cold-cloudy"], warmth_rating=3),
    dict(name="Beige Chinos", category="bottom", colour="beige", colour_family="brown",
         pattern="solid", style_tags=["smart-casual", "preppy"], formality=3, season="all",
         weather_suitability=["mild-sunny", "hot-sunny"], warmth_rating=2),
    dict(name="Black Tailored Trousers", category="bottom", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["formal", "minimalist"], formality=5, season="all",
         weather_suitability=["mild-cloudy", "cold-sunny"], warmth_rating=2),
    dict(name="Olive Cargo Pants", category="bottom", colour="olive green", colour_family="green",
         pattern="solid", style_tags=["casual", "rugged"], formality=1, season="all",
         weather_suitability=["mild-sunny", "hot-cloudy"], warmth_rating=2),
    dict(name="Grey Jogger Sweatpants", category="bottom", colour="heather grey", colour_family="grey",
         pattern="solid", style_tags=["casual", "athleisure"], formality=1, season="winter",
         weather_suitability=["cold-cloudy", "mild-cloudy"], warmth_rating=3),
    dict(name="Navy Pleated Skirt", category="bottom", colour="navy", colour_family="navy",
         pattern="solid", style_tags=["smart-casual", "preppy"], formality=3, season="all",
         weather_suitability=["mild-sunny", "hot-sunny"], warmth_rating=1),
    # dresses
    dict(name="Emerald Wrap Dress", category="dress", colour="emerald green", colour_family="green",
         pattern="solid", style_tags=["elegant", "smart-casual"], formality=4, season="all",
         weather_suitability=["mild-sunny", "hot-sunny"], warmth_rating=1),
    dict(name="Black Cocktail Dress", category="dress", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["formal", "elegant"], formality=5, season="all",
         weather_suitability=["mild-cloudy", "mild-sunny"], warmth_rating=1),
    dict(name="Floral Sundress", category="dress", colour="coral pink", colour_family="pink",
         pattern="printed", style_tags=["casual", "romantic"], formality=2, season="summer",
         weather_suitability=["hot-sunny", "hot-cloudy"], warmth_rating=1),
    # outerwear
    dict(name="Camel Wool Overcoat", category="outerwear", colour="camel", colour_family="brown",
         pattern="solid", style_tags=["formal", "elegant"], formality=4, season="winter",
         weather_suitability=["cold-sunny", "cold-cloudy"], warmth_rating=5),
    dict(name="Black Leather Jacket", category="outerwear", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["edgy", "casual"], formality=2, season="all",
         weather_suitability=["mild-cloudy", "cold-sunny"], warmth_rating=3),
    dict(name="Navy Rain Shell", category="outerwear", colour="navy", colour_family="navy",
         pattern="solid", style_tags=["sporty", "practical"], formality=1, season="monsoon",
         weather_suitability=["mild-cloudy", "cold-cloudy"], warmth_rating=2),
    dict(name="Grey Puffer Jacket", category="outerwear", colour="grey", colour_family="grey",
         pattern="solid", style_tags=["casual", "sporty"], formality=1, season="winter",
         weather_suitability=["cold-sunny", "cold-cloudy"], warmth_rating=5),
    dict(name="Denim Trucker Jacket", category="outerwear", colour="light denim", colour_family="blue",
         pattern="solid", style_tags=["casual", "rugged"], formality=1, season="all",
         weather_suitability=["mild-sunny", "mild-cloudy"], warmth_rating=2),
    # footwear
    dict(name="Black Leather Oxfords", category="footwear", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["formal", "minimalist"], formality=5, season="all",
         weather_suitability=["mild-sunny", "cold-sunny", "mild-cloudy"], warmth_rating=2),
    dict(name="White Leather Sneakers", category="footwear", colour="white", colour_family="neutral",
         pattern="solid", style_tags=["casual", "minimalist"], formality=1, season="all",
         weather_suitability=["hot-sunny", "mild-sunny", "mild-cloudy"], warmth_rating=1),
    dict(name="Brown Suede Chelsea Boots", category="footwear", colour="brown", colour_family="brown",
         pattern="solid", style_tags=["smart-casual", "rugged"], formality=3, season="winter",
         weather_suitability=["cold-sunny", "cold-cloudy"], warmth_rating=3),
    dict(name="Tan Strappy Sandals", category="footwear", colour="tan", colour_family="brown",
         pattern="solid", style_tags=["casual", "romantic"], formality=2, season="summer",
         weather_suitability=["hot-sunny", "hot-cloudy"], warmth_rating=1),
    dict(name="Black Running Shoes", category="footwear", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["athleisure", "sporty"], formality=1, season="all",
         weather_suitability=["hot-sunny", "mild-cloudy", "cold-sunny"], warmth_rating=2),
    dict(name="Navy Canvas Loafers", category="footwear", colour="navy", colour_family="navy",
         pattern="solid", style_tags=["preppy", "smart-casual"], formality=3, season="summer",
         weather_suitability=["hot-sunny", "mild-sunny"], warmth_rating=1),
    # accessories
    dict(name="Brown Leather Belt", category="accessory", colour="brown", colour_family="brown",
         pattern="solid", style_tags=["formal", "minimalist"], formality=4, season="all",
         weather_suitability=["mild-sunny", "cold-sunny", "mild-cloudy"], warmth_rating=1),
    dict(name="Silk Navy Tie", category="accessory", colour="navy", colour_family="navy",
         pattern="striped", style_tags=["formal", "elegant"], formality=5, season="all",
         weather_suitability=["mild-cloudy", "cold-sunny"], warmth_rating=1),
    dict(name="Grey Wool Scarf", category="accessory", colour="grey", colour_family="grey",
         pattern="textured", style_tags=["smart-casual", "cozy"], formality=2, season="winter",
         weather_suitability=["cold-sunny", "cold-cloudy"], warmth_rating=4),
    dict(name="Gold Chain Necklace", category="accessory", colour="gold", colour_family="yellow",
         pattern="solid", style_tags=["elegant", "romantic"], formality=4, season="all",
         weather_suitability=["mild-sunny", "hot-sunny", "mild-cloudy"], warmth_rating=1),
    dict(name="Black Leather Belt", category="accessory", colour="black", colour_family="neutral",
         pattern="solid", style_tags=["casual", "minimalist"], formality=2, season="all",
         weather_suitability=["mild-sunny", "hot-sunny", "mild-cloudy"], warmth_rating=1),
    dict(name="Canvas Tote Bag", category="accessory", colour="natural", colour_family="neutral",
         pattern="solid", style_tags=["casual", "practical"], formality=1, season="all",
         weather_suitability=["hot-sunny", "mild-sunny", "mild-cloudy"], warmth_rating=1),
]


class Command(BaseCommand):
    help = "Seed a demo user with a StyleProfile and ~35 WardrobeItems for local development."

    def add_arguments(self, parser):
        parser.add_argument("--username", default="demo")
        parser.add_argument("--password", default="demo12345")

    def handle(self, *args, **options):
        username = options["username"]
        password = options["password"]
        User = get_user_model()

        with transaction.atomic():
            user, created = User.objects.get_or_create(username=username, defaults={"email": f"{username}@abya.local"})
            if created:
                user.set_password(password)
                user.save()
                self.stdout.write(self.style.SUCCESS(f"Created user '{username}'."))
            else:
                self.stdout.write(f"User '{username}' already exists; reseeding their wardrobe/profile.")

            StyleProfile.objects.update_or_create(
                user=user,
                defaults=dict(
                    preferred_colour_families=["navy", "neutral", "brown"],
                    preferred_style_tags=["minimalist", "smart-casual"],
                    min_formality=1,
                    max_formality=5,
                    default_max_reuse_per_garment=2,
                ),
            )

            WardrobeItem.objects.filter(user=user).delete()
            items = [WardrobeItem(user=user, **data) for data in DEMO_ITEMS]
            WardrobeItem.objects.bulk_create(items)

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(DEMO_ITEMS)} wardrobe items and a StyleProfile for '{username}'."
            )
        )
