import uuid
import logging
from typing import List, Dict, Any
from app.services.furniture_catalog import get_furniture_for_room

logger = logging.getLogger(__name__)

# Placement rules
WALL_OFFSET = 0.1  # meters from wall
MIN_PASSAGE = 0.7  # meters for walking


class LayoutEngine:
    """Places furniture in rooms based on room type and dimensions."""

    def generate(self, parsed_plan_data: dict, style_id: str = 'minimalism') -> List[Dict]:
        """Generate furniture layout for all rooms."""
        rooms = parsed_plan_data.get("rooms", [])
        scale = parsed_plan_data.get("scale", {})
        ppm = scale.get("pixels_per_meter", 100) if scale else 100

        logger.info(f"Generating layout for {len(rooms)} rooms, style={style_id}")

        all_furniture = []

        for room in rooms:
            room_id = room["id"]
            room_type = room["type"]
            polygon = room["polygon"]

            # Get room bounding box
            xs = [p[0] for p in polygon]
            ys = [p[1] for p in polygon]
            room_x = min(xs)
            room_y = min(ys)
            room_w = max(xs) - min(xs)
            room_h = max(ys) - min(ys)

            # Get furniture for this room type
            catalog = get_furniture_for_room(room_type)
            if not catalog:
                continue

            logger.info(f"  Room {room_id} ({room_type}): {room_w}x{room_h}px, "
                        f"{len(catalog)} furniture items")

            # Place furniture
            placed = self._place_in_room(
                room_id, room_type, catalog,
                room_x, room_y, room_w, room_h, ppm
            )
            all_furniture.extend(placed)

        logger.info(f"Total furniture placed: {len(all_furniture)}")
        return all_furniture

    def _place_in_room(self, room_id, room_type, catalog,
                       rx, ry, rw, rh, ppm):
        """Place furniture items inside a room."""
        placed = []
        occupied = []  # list of (x, y, w, h) already placed

        # Convert room padding from meters to pixels
        pad = int(WALL_OFFSET * ppm)

        # Available area
        ax = rx + pad
        ay = ry + pad
        aw = rw - 2 * pad
        ah = rh - 2 * pad

        if aw < 20 or ah < 20:
            return placed

        for name, category, fw_m, fh_m, color in catalog:
            # Convert furniture size from meters to pixels
            fw = int(fw_m * ppm)
            fh = int(fh_m * ppm)

            # Skip if furniture is bigger than room
            if fw > aw or fh > ah:
                # Try rotating 90 degrees
                if fh > aw or fw > ah:
                    continue  # still too big
                fw, fh = fh, fw  # rotate

            # Find position based on room type and furniture category
            pos = self._find_position(
                category, room_type, ax, ay, aw, ah, fw, fh, occupied
            )

            if pos is None:
                continue

            fx, fy = pos
            furniture_id = f"{room_id}_{category}_{uuid.uuid4().hex[:6]}"

            placed.append({
                "id": furniture_id,
                "name": name,
                "category": category,
                "room_id": room_id,
                "x": fx,
                "y": fy,
                "width": fw,
                "height": fh,
                "rotation": 0,
                "color": color,
            })
            occupied.append((fx, fy, fw, fh))

        return placed

    def _find_position(self, category, room_type, ax, ay, aw, ah,
                       fw, fh, occupied):
        """Find a good position for furniture."""

        # Strategy: place along walls based on furniture type
        candidates = []

        # Bed, wardrobe, counter, bathtub → against back wall (top)
        if category in ("bed", "wardrobe", "counter", "bathtub", "fridge", "tv_stand"):
            candidates = [
                (ax, ay),                        # top-left corner
                (ax + aw - fw, ay),              # top-right corner
                (ax + (aw - fw) // 2, ay),       # top center
            ]

        # Sofa → against bottom wall
        elif category == "sofa":
            candidates = [
                (ax, ay + ah - fh),              # bottom-left
                (ax + (aw - fw) // 2, ay + ah - fh),  # bottom center
            ]

        # Table → center of room
        elif category in ("table",):
            candidates = [
                (ax + (aw - fw) // 2, ay + (ah - fh) // 2),  # center
            ]

        # Chair → near table, offset
        elif category == "chair":
            candidates = [
                (ax + (aw - fw) // 2 - fw - 5, ay + (ah - fh) // 2),
                (ax + (aw - fw) // 2 + fw + 5, ay + (ah - fh) // 2),
                (ax + (aw - fw) // 2, ay + (ah - fh) // 2 + fh + 5),
            ]

        # Nightstand → next to bed
        elif category == "nightstand":
            candidates = [
                (ax, ay + fh),                   # left of bed
                (ax + aw - fw, ay + fh),         # right of bed
            ]

        # Sink, toilet → against left or right wall
        elif category in ("sink", "toilet"):
            candidates = [
                (ax, ay + (ah - fh) // 2),       # left wall center
                (ax + aw - fw, ay + (ah - fh) // 2),  # right wall center
            ]

        # Default: try all corners and edges
        else:
            candidates = [
                (ax, ay),
                (ax + aw - fw, ay),
                (ax, ay + ah - fh),
                (ax + aw - fw, ay + ah - fh),
                (ax + (aw - fw) // 2, ay),
            ]

        # Try each candidate, pick first that doesn't overlap
        for cx, cy in candidates:
            # Ensure within room
            if cx < ax or cy < ay:
                continue
            if cx + fw > ax + aw or cy + fh > ay + ah:
                continue

            # Check overlap with existing furniture
            overlap = False
            for ox, oy, ow, oh in occupied:
                if (cx < ox + ow and cx + fw > ox and
                    cy < oy + oh and cy + fh > oy):
                    overlap = True
                    break

            if not overlap:
                return (cx, cy)

        return None


layout_engine = LayoutEngine()
