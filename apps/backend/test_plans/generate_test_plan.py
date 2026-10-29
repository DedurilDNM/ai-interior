import cv2
import numpy as np


def generate_simple_plan(filename='test_plan_simple.png'):
    img = np.ones((800, 1000, 3), dtype=np.uint8) * 255
    c = (0, 0, 0)  # wall color
    t = 10  # outer wall thickness
    ti = 7  # inner wall thickness

    # Outer walls — FULLY closed rectangle
    # Top
    cv2.line(img, (100, 100), (900, 100), c, t)
    # Bottom
    cv2.line(img, (100, 700), (900, 700), c, t)
    # Left
    cv2.line(img, (100, 100), (100, 700), c, t)
    # Right
    cv2.line(img, (900, 100), (900, 700), c, t)

    # Inner vertical wall (divides left and right)
    # WITH A GAP for door
    cv2.line(img, (500, 100), (500, 280), c, ti)   # top part
    cv2.line(img, (500, 380), (500, 700), c, ti)   # bottom part
    # Gap at 280-380 = door

    # Inner horizontal wall (divides right side)
    cv2.line(img, (500, 400), (620, 400), c, ti)
    cv2.line(img, (720, 400), (900, 400), c, ti)
    # Gap at 620-720 = door

    cv2.imwrite(filename, img)
    print(f"Created: {filename}")


def generate_complex_plan(filename='test_plan_complex.png'):
    img = np.ones((1000, 1200, 3), dtype=np.uint8) * 255
    c = (0, 0, 0)
    t = 10
    ti = 7

    # Outer walls
    cv2.line(img, (100, 100), (1100, 100), c, t)   # top
    cv2.line(img, (100, 900), (1100, 900), c, t)   # bottom
    cv2.line(img, (100, 100), (100, 900), c, t)    # left
    cv2.line(img, (1100, 100), (1100, 900), c, t)  # right

    # Vertical divider (main)
    cv2.line(img, (600, 100), (600, 230), c, ti)
    cv2.line(img, (600, 330), (600, 900), c, ti)
    # Door gap 230-330

    # Horizontal divider left side
    cv2.line(img, (100, 500), (400, 500), c, ti)
    cv2.line(img, (500, 500), (600, 500), c, ti)
    # Door gap 400-500

    # Horizontal divider right side
    cv2.line(img, (600, 500), (800, 500), c, ti)
    cv2.line(img, (900, 500), (1100, 500), c, ti)
    # Door gap 800-900

    # Small room (bathroom) bottom-left
    cv2.line(img, (350, 500), (350, 700), c, ti)
    cv2.line(img, (100, 700), (250, 700), c, ti)
    cv2.line(img, (350, 700), (350, 700), c, ti)
    # close it
    cv2.line(img, (250, 700), (350, 700), c, ti)  # bottom of bathroom gap? no keep closed
    # Actually make door in the bathroom wall
    cv2.line(img, (350, 580), (350, 500), c, ti)  # top part of bathroom wall
    # rewrite: bathroom right wall with gap
    # clear previous
    cv2.line(img, (350, 500), (350, 570), c, ti)
    cv2.line(img, (350, 650), (350, 700), c, ti)
    # gap 570-650 = door

    cv2.imwrite(filename, img)
    print(f"Created: {filename}")


if __name__ == "__main__":
    generate_simple_plan()
    generate_complex_plan()
    print("Done!")
