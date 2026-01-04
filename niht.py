#! /usr/bin/env python3


from suntime import Sun
from datetime import datetime, timedelta


from zoneinfo import ZoneInfo

def is_nighttime(lat=60.20, lon=24.65 , td=0):
    """Returns True if the current local time is between sunset and sunrise."""
    sun = Sun(lat, lon)

    # Get today's sunrise and sunset in UTC
    # Note: suntime handles the solar math; we compare in UTC to avoid timezone headaches
    try:
        today_sr = sun.get_sunrise_time()
        today_ss = sun.get_sunset_time()
        now = datetime.now(ZoneInfo("Europe/Helsinki"))

        # If it's before sunrise or after sunset, it's nighttime
        if now < (today_sr - timedelta(hours=td)) or now > (today_ss + timedelta(hours=td)):
            return True
        return False
    except ValueError:
        # This handles 'Polar Day' or 'Polar Night' in Northern Finland
        # where the sun might not set or rise at all.
        return False


print(is_nighttime(lat=60.20, lon=24.65, td =-1))
