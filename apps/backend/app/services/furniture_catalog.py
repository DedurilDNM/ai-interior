"""Furniture catalog for MVP1 — minimalism style."""

# Each item: (name, category, width_m, height_m, color)
# width/height in meters

FURNITURE_BY_ROOM = {
    "living_room": [
        ("Sofa", "sofa", 2.2, 0.9, "#7C3AED"),
        ("Coffee Table", "table", 1.0, 0.6, "#A78BFA"),
        ("TV Stand", "tv_stand", 1.5, 0.4, "#6D28D9"),
        ("Bookshelf", "shelf", 0.8, 0.3, "#8B5CF6"),
    ],
    "bedroom": [
        ("Double Bed", "bed", 1.8, 2.0, "#3B82F6"),
        ("Nightstand", "nightstand", 0.5, 0.4, "#60A5FA"),
        ("Wardrobe", "wardrobe", 1.5, 0.6, "#2563EB"),
        ("Dresser", "dresser", 0.8, 0.4, "#93C5FD"),
    ],
    "kitchen": [
        ("Kitchen Counter", "counter", 2.5, 0.6, "#F59E0B"),
        ("Dining Table", "table", 1.2, 0.8, "#FBBF24"),
        ("Chair", "chair", 0.45, 0.45, "#FCD34D"),
        ("Chair", "chair", 0.45, 0.45, "#FCD34D"),
        ("Fridge", "fridge", 0.7, 0.7, "#D97706"),
    ],
    "bathroom": [
        ("Bathtub", "bathtub", 1.7, 0.7, "#10B981"),
        ("Sink", "sink", 0.6, 0.5, "#34D399"),
        ("Toilet", "toilet", 0.4, 0.65, "#6EE7B7"),
    ],
    "corridor": [
        ("Shoe Rack", "rack", 0.8, 0.3, "#6B7280"),
        ("Coat Hanger", "hanger", 0.5, 0.3, "#9CA3AF"),
    ],
}


def get_furniture_for_room(room_type: str):
    return FURNITURE_BY_ROOM.get(room_type, [])
