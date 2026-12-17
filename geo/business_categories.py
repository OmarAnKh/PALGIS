"""OSM categories for spatial baskets. Keys are stable; labels are bilingual.

Filters within a category are alternatives. Hairdressers include salons: OSM does
not consistently distinguish barber shops, so the category never promises that.
"""

CATEGORIES = {
    "schools": ("Schools", "مدارس", [("amenity", "school")]),
    "health": ("Health facilities", "مرافق صحية", [("amenity", "hospital"), ("amenity", "clinic"),
                                                 ("amenity", "doctors"), ("healthcare", "centre")]),
    "pharmacies": ("Pharmacies", "صيدليات", [("amenity", "pharmacy")]),
    "parks": ("Parks and playgrounds", "حدائق وملاعب", [("leisure", "park"), ("leisure", "playground")]),
    "hairdressers": ("Hairdressers and salons", "صالونات الحلاقة والتجميل", [("shop", "hairdresser")]),
    "cafes": ("Cafés", "مقاهٍ", [("amenity", "cafe")]),
    "restaurants": ("Restaurants", "مطاعم", [("amenity", "restaurant"), ("amenity", "fast_food")]),
    "supermarkets": ("Supermarkets", "متاجر سوبرماركت", [("shop", "supermarket")]),
    "convenience": ("Convenience shops", "بقالات", [("shop", "convenience")]),
    "bakeries": ("Bakeries", "مخابز", [("shop", "bakery")]),
    "banks": ("Banks", "بنوك", [("amenity", "bank")]),
    "clothes": ("Clothing shops", "متاجر ملابس", [("shop", "clothes")]),
}
CATALOG_VERSION = 1


def catalogue() -> list[dict]:
    return [{"key": key, "name_en": en, "name_ar": ar} for key, (en, ar, _) in CATEGORIES.items()]
