import argparse
from pathlib import Path


def _video_file(value):
    path = Path(value)
    if not path.is_file():
        raise argparse.ArgumentTypeError(f"Filmitiedostoa ei löydy: {path}")
    return path


def proccmdline():
    parser = argparse.ArgumentParser(description="Liiketunnistin-hahmontunnistin lampunohjain")
    parser.add_argument("-t", "--testi", help="Testimoodi - ei lampunohjausta", action="store_true")
    parser.add_argument(
        "-f", "--file", type=_video_file, metavar="MP4",
        help="Filmitiedosto käytettäväksi kameran sijaan. Pakottaa testimoodin päälle",
    )
    return parser.parse_args()
