"""Platform-independent tests for the page layout of printing (the print dialog itself is Windows-only)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

import printing  # noqa: E402

# an A4 page at 600 dpi as a printer driver reports it: 4960 x 7016 paper, 100 px unprintable border
A4 = dict(horz=4760, vert=6816, phys_w=4960, phys_h=7016, off_x=100, off_y=100, dpi_x=600, dpi_y=600)


class Layout(unittest.TestCase):
    def test_margin_from_paper_edge(self):
        x, y, w, h = printing.printable_area(**A4)
        m = int(600 * printing.MARGIN_IN)   # 240 px from the paper edge = 140 px from the printable corner
        self.assertEqual((x, y), (m - 100, m - 100))
        self.assertEqual((w, h), (4960 - 2 * m, 7016 - 2 * m))

    def test_margin_smaller_than_hardware_border(self):
        a = dict(A4, off_x=400, off_y=400, horz=4160, vert=6216)
        x, y, w, h = printing.printable_area(**a)
        self.assertEqual((x, y, w, h), (0, 0, 4160, 6216))

    def test_odd_driver_values_fall_back(self):
        self.assertEqual(printing.printable_area(1000, 1000, 0, 0, 0, 0, 600, 600), (0, 0, 1000, 1000))

    def test_big_picture_fits_and_is_centred(self):
        area = (100, 100, 4000, 6000)
        x, y, w, h = printing.fit_rect(1920, 1080, area, 600)
        self.assertEqual(w, 4000)
        self.assertAlmostEqual(h, 2250, delta=1)
        self.assertEqual(x, 100)
        self.assertEqual(y, 100 + (6000 - h) // 2)

    def test_small_picture_keeps_its_screen_size(self):
        x, y, w, h = printing.fit_rect(300, 200, (0, 0, 4000, 6000), 600)
        self.assertEqual((w, h), (300 * 600 // 96, 200 * 600 // 96))
        self.assertEqual((x, y), ((4000 - w) // 2, (6000 - h) // 2))

    def test_empty(self):
        self.assertEqual(printing.fit_rect(0, 10, (5, 6, 100, 100), 600)[2:], (0, 0))

    def test_orientation(self):
        self.assertEqual(printing.page_orientation([(1920, 1080)]), printing.DMORIENT_LANDSCAPE)
        self.assertEqual(printing.page_orientation([(800, 1200)]), printing.DMORIENT_PORTRAIT)
        self.assertEqual(printing.page_orientation([(1920, 1080), (800, 1200)]), printing.DMORIENT_PORTRAIT)


class Bits(unittest.TestCase):
    def test_bottom_up_bgr_padded(self):
        im = Image.new("RGB", (3, 2), (1, 2, 3))
        im.putpixel((0, 0), (10, 20, 30))            # top-left pixel
        bits, stride = printing.dib_bits(im)
        self.assertEqual(stride, 12)                 # 3 px * 3 bytes = 9, padded to 12
        self.assertEqual(len(bits), 24)
        self.assertEqual(bits[12:15], bytes((30, 20, 10)))   # top row comes last, as BGR
        self.assertEqual(bits[0:3], bytes((3, 2, 1)))

    def test_flatten_transparent_to_white(self):
        im = Image.new("RGBA", (2, 1), (0, 0, 0, 0))
        im.putpixel((1, 0), (255, 0, 0, 255))
        f = printing.flatten(im)
        self.assertEqual(f.mode, "RGB")
        self.assertEqual(f.getpixel((0, 0)), (255, 255, 255))
        self.assertEqual(f.getpixel((1, 0)), (255, 0, 0))

    def test_not_windows(self):
        if not printing.available():
            with self.assertRaises(OSError):
                printing.print_images([Image.new("RGB", (2, 2))], "x")


if __name__ == "__main__":
    unittest.main()
