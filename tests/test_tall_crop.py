import framing


def test_tile_geometry_of_the_reference_form():
    bt, ch, y0 = framing.tall_crop(1080, 1920, 768.0, 900, 590, 225, 0.27)
    assert bt == 815 and ch == 978 and ch % 2 == 0  # 815 rows at 900/1080 = 978 source rows
    assert y0 == int(768 - 978 * 0.27)


def test_crop_stays_inside_the_picture():
    assert framing.tall_crop(1080, 1920, 50.0, 900, 590, 225, 0.9)[2] == 0
    _bt, ch, y0 = framing.tall_crop(1080, 1920, 1900.0, 900, 590, 225, 0.0)
    assert y0 + ch == 1920
    assert framing.tall_crop(1080, 1920, 900.0, 300, 1500, 300, 0.5)[1] == 1920  # taller than the picture: whole height


def test_no_breakout_is_the_plain_box():
    assert framing.tall_crop(1080, 1920, 768.0, 1080, 960, 0, 0.40)[:2] == (960, 960)
