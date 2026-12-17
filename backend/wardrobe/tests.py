"""
Phase 3 tests: StyleProfile/WardrobeItem serializers and views.

Covers serializer validation (valid/invalid payloads), full CRUD through the
DRF APIClient, authorization scoping (one user cannot see/edit another's
items), the PROTECT-on-delete 409 behaviour, and image upload (valid +
invalid content type), using an in-memory generated image so no external
fixture file is needed.
"""
import io

from django.contrib.auth import get_user_model
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.test import APITestCase

from planning.models import Outfit, OutfitItem, OutfitPlan, PlanDay
from wardrobe.models import StyleProfile, WardrobeItem
from wardrobe.serializers import StyleProfileSerializer, WardrobeItemSerializer

User = get_user_model()


def make_in_memory_image(name="swatch.png", fmt="PNG", content_type="image/png", size=(10, 10)):
    from django.core.files.uploadedfile import SimpleUploadedFile

    buffer = io.BytesIO()
    Image.new("RGB", size, color=(120, 60, 200)).save(buffer, format=fmt)
    buffer.seek(0)
    return SimpleUploadedFile(name, buffer.read(), content_type=content_type)


VALID_ITEM_PAYLOAD = {
    "name": "Navy Oxford Shirt",
    "category": "top",
    "colour": "navy blue",
    "colour_family": "navy",
    "pattern": "solid",
    "style_tags": ["formal", "minimalist"],
    "formality": 4,
    "season": "all",
    "weather_suitability": ["mild-cloudy", "cold-sunny"],
    "warmth_rating": 2,
    "is_available": True,
}


class StyleProfileSerializerTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw123456")

    def test_valid_payload_accepted(self):
        serializer = StyleProfileSerializer(data={
            "preferred_colour_families": ["navy", "brown"],
            "preferred_style_tags": ["minimalist"],
            "min_formality": 1,
            "max_formality": 5,
            "default_max_reuse_per_garment": 2,
        })
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_unknown_colour_family_rejected(self):
        serializer = StyleProfileSerializer(data={
            "preferred_colour_families": ["chartreuse"],
            "preferred_style_tags": [],
            "min_formality": 1,
            "max_formality": 5,
            "default_max_reuse_per_garment": 2,
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("preferred_colour_families", serializer.errors)

    def test_min_formality_above_max_rejected(self):
        serializer = StyleProfileSerializer(data={
            "preferred_colour_families": [],
            "preferred_style_tags": [],
            "min_formality": 4,
            "max_formality": 2,
            "default_max_reuse_per_garment": 2,
        })
        self.assertFalse(serializer.is_valid())
        self.assertIn("non_field_errors", serializer.errors)


class WardrobeItemSerializerTests(APITestCase):
    def test_valid_payload_accepted(self):
        serializer = WardrobeItemSerializer(data=VALID_ITEM_PAYLOAD)
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_missing_required_field_rejected(self):
        payload = dict(VALID_ITEM_PAYLOAD)
        del payload["category"]
        serializer = WardrobeItemSerializer(data=payload)
        self.assertFalse(serializer.is_valid())
        self.assertIn("category", serializer.errors)

    def test_invalid_category_enum_rejected(self):
        payload = dict(VALID_ITEM_PAYLOAD, category="hat")
        serializer = WardrobeItemSerializer(data=payload)
        self.assertFalse(serializer.is_valid())
        self.assertIn("category", serializer.errors)

    def test_formality_out_of_range_rejected(self):
        payload = dict(VALID_ITEM_PAYLOAD, formality=9)
        serializer = WardrobeItemSerializer(data=payload)
        self.assertFalse(serializer.is_valid())
        self.assertIn("formality", serializer.errors)

    def test_unknown_colour_family_rejected(self):
        payload = dict(VALID_ITEM_PAYLOAD, colour_family="chartreuse")
        serializer = WardrobeItemSerializer(data=payload)
        self.assertFalse(serializer.is_valid())
        self.assertIn("colour_family", serializer.errors)


class StyleProfileViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw123456")
        self.client.force_authenticate(self.user)

    def test_get_creates_profile_on_first_access(self):
        self.assertFalse(StyleProfile.objects.filter(user=self.user).exists())
        response = self.client.get(reverse("style-profile"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(StyleProfile.objects.filter(user=self.user).exists())

    def test_put_updates_profile(self):
        response = self.client.put(reverse("style-profile"), {
            "preferred_colour_families": ["navy"],
            "preferred_style_tags": ["minimalist"],
            "min_formality": 2,
            "max_formality": 4,
            "default_max_reuse_per_garment": 3,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        profile = StyleProfile.objects.get(user=self.user)
        self.assertEqual(profile.min_formality, 2)
        self.assertEqual(profile.default_max_reuse_per_garment, 3)

    def test_put_invalid_returns_400(self):
        response = self.client.put(reverse("style-profile"), {
            "preferred_colour_families": ["not-a-family"],
            "preferred_style_tags": [],
            "min_formality": 1,
            "max_formality": 5,
            "default_max_reuse_per_garment": 2,
        }, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_requires_authentication(self):
        self.client.force_authenticate(None)
        response = self.client.get(reverse("style-profile"))
        # DRF's SessionAuthentication has no WWW-Authenticate challenge, so an
        # unauthenticated request is rejected with 403 rather than 401 here.
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)


class WardrobeViewTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw123456")
        self.other_user = User.objects.create_user(username="bob", password="pw123456")
        self.client.force_authenticate(self.user)

    def test_create_item(self):
        response = self.client.post(reverse("wardrobe-list"), VALID_ITEM_PAYLOAD, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertEqual(WardrobeItem.objects.filter(user=self.user).count(), 1)
        self.assertEqual(response.data["name"], VALID_ITEM_PAYLOAD["name"])

    def test_create_item_invalid_returns_400(self):
        payload = dict(VALID_ITEM_PAYLOAD, formality=99)
        response = self.client.post(reverse("wardrobe-list"), payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_list_only_returns_own_items(self):
        WardrobeItem.objects.create(user=self.user, **VALID_ITEM_PAYLOAD)
        WardrobeItem.objects.create(user=self.other_user, **VALID_ITEM_PAYLOAD)
        response = self.client.get(reverse("wardrobe-list"))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)

    def test_list_filters_by_category(self):
        WardrobeItem.objects.create(user=self.user, **dict(VALID_ITEM_PAYLOAD, name="Top A", category="top"))
        WardrobeItem.objects.create(
            user=self.user,
            **dict(VALID_ITEM_PAYLOAD, name="Boot A", category="footwear", colour_family="brown"),
        )
        response = self.client.get(reverse("wardrobe-list"), {"category": "footwear"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(len(response.data), 1)
        self.assertEqual(response.data[0]["name"], "Boot A")

    def test_retrieve_update_delete(self):
        item = WardrobeItem.objects.create(user=self.user, **VALID_ITEM_PAYLOAD)
        url = reverse("wardrobe-detail", kwargs={"pk": item.pk})

        get_response = self.client.get(url)
        self.assertEqual(get_response.status_code, status.HTTP_200_OK)

        put_response = self.client.put(url, dict(VALID_ITEM_PAYLOAD, name="Renamed Shirt"), format="json")
        self.assertEqual(put_response.status_code, status.HTTP_200_OK)
        item.refresh_from_db()
        self.assertEqual(item.name, "Renamed Shirt")

        delete_response = self.client.delete(url)
        self.assertEqual(delete_response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(WardrobeItem.objects.filter(pk=item.pk).exists())

    def test_cannot_access_another_users_item(self):
        item = WardrobeItem.objects.create(user=self.other_user, **VALID_ITEM_PAYLOAD)
        url = reverse("wardrobe-detail", kwargs={"pk": item.pk})
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_delete_protected_item_returns_409(self):
        item = WardrobeItem.objects.create(user=self.user, **VALID_ITEM_PAYLOAD)
        plan = OutfitPlan.objects.create(
            user=self.user, start_date="2026-12-21", end_date="2026-12-21"
        )
        plan_day = PlanDay.objects.create(
            plan=plan, date="2026-12-21", occasion="office", weather_condition="mild-sunny",
            required_categories=["top"],
        )
        outfit = Outfit.objects.create(plan_day=plan_day, compatibility_score=0.8)
        OutfitItem.objects.create(outfit=outfit, category="top", garment=item)

        url = reverse("wardrobe-detail", kwargs={"pk": item.pk})
        response = self.client.delete(url)
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertTrue(WardrobeItem.objects.filter(pk=item.pk).exists())


class WardrobeImageUploadTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(username="alice", password="pw123456")
        self.client.force_authenticate(self.user)

    def test_valid_image_upload_is_stored_and_retrievable(self):
        payload = dict(VALID_ITEM_PAYLOAD)
        payload["style_tags"] = str(payload["style_tags"])  # multipart needs flat strings below
        data = {
            "name": "Navy Oxford Shirt",
            "category": "top",
            "colour": "navy blue",
            "colour_family": "navy",
            "pattern": "solid",
            "style_tags": '["formal", "minimalist"]',
            "formality": 4,
            "season": "all",
            "weather_suitability": '["mild-cloudy", "cold-sunny"]',
            "warmth_rating": 2,
            "is_available": True,
            "image": make_in_memory_image(),
        }
        response = self.client.post(reverse("wardrobe-list"), data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED, response.data)
        self.assertIsNotNone(response.data["image"])
        item = WardrobeItem.objects.get(pk=response.data["id"])
        self.assertTrue(item.image.name.startswith("wardrobe_items/"))

        get_response = self.client.get(reverse("wardrobe-detail", kwargs={"pk": item.pk}))
        self.assertIn("wardrobe_items/", get_response.data["image"])

    def test_invalid_image_content_type_rejected(self):
        bad_file = make_in_memory_image(name="notes.txt", content_type="text/plain")
        data = {
            "name": "Navy Oxford Shirt",
            "category": "top",
            "colour": "navy blue",
            "colour_family": "navy",
            "pattern": "solid",
            "style_tags": '["formal"]',
            "formality": 4,
            "season": "all",
            "weather_suitability": '["mild-cloudy"]',
            "warmth_rating": 2,
            "is_available": True,
            "image": bad_file,
        }
        response = self.client.post(reverse("wardrobe-list"), data, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("image", response.data)
