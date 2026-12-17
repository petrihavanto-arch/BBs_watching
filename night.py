#! /usr/bin/env python3
import logging

from suntime import Sun
from datetime import datetime, timedelta


from zoneinfo import ZoneInfo


logger = logging.getLogger(__name__)
#logging.basicConfig(filename='movdet.log', encoding='utf-8', level=logging.DEBUG)
logging.basicConfig(encoding='utf-8', level=logging.DEBUG, format='%(asctime)s %(funcName)s %(lineno)d %(message)s')


def is_nighttime(lat=60.20, lon=24.65 , td=0, now =datetime.now(ZoneInfo("UTC"))):
    """Returns True if the current local time is between sunset and sunrise."""
    sun = Sun(lat, lon)

    # Get today's sunrise and sunset in UTC
    # Note: suntime handles the solar math; we compare in UTC to avoid timezone headaches
    try:
        today_sr = sun.get_sunrise_time()
        today_ss = sun.get_sunset_time()
        logger.debug(now.strftime("%m/%d/%Y, %H:%M:%S"))
        logger.debug(today_sr.strftime("%m/%d/%Y, %H:%M:%S"))
        logger.debug(today_ss.strftime("%m/%d/%Y, %H:%M:%S"))

        # If it's before sunrise or after sunset, it's nighttime
        if now < (today_sr - timedelta(hours=td)) or now > (today_ss + timedelta(hours=td)):
            return True
        return False
    except ValueError:
        # This handles 'Polar Day' or 'Polar Night' in Northern Finland
        # where the sun might not set or rise at all.
        return False


print(is_nighttime(lat=60.20, lon=24.65, td =0))
