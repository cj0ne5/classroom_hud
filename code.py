import time
import board  # type: ignore
import os
import wifi
import socketpool
import adafruit_ntp
import terminalio
import rtc
import random
from adafruit_matrixportal.matrixportal import MatrixPortal

# Initialize MatrixPortal
matrixportal = MatrixPortal(status_neopixel=board.NEOPIXEL, debug=False)
matrixportal.graphics.display.rotation = 180
# Matrix configuration
MATRIX_WIDTH = 64
MATRIX_HEIGHT = 32
SCROLL_DELAY = 0.03
message_index = 0
color_index = 0

# Message configuration
MESSAGES = ["ict.gctaa.net"]

# Color definitions (RGB)
COLORS = {
    "green": (0, 255, 0),
    "yellow": (255, 255, 0),
    "blue": (0, 0, 255),
    "white": (255, 255, 255),
}


def connect_wifi():
    """Connect to WiFi using settings.toml credentials"""
    print("Connecting to WiFi...")
    isConnected = False
    while not isConnected:
        try:
            wifi.radio.connect(
                os.getenv("CIRCUITPY_WIFI_SSID"), os.getenv("CIRCUITPY_WIFI_PASSWORD")
            )
            isConnected = True
        except:
            wifi.radio.connect(
                os.getenv("HOME_WIFI_SSID"), os.getenv("HOME_WIFI_PASSWORD")
            )
            isConnected = True
    print("Connected to WiFi!")
    print("IP:", wifi.radio.ipv4_address)


def sync_ntp_time():
    """Sync time using NTP server directly"""
    try:
        pool = socketpool.SocketPool(wifi.radio)
        ntp = adafruit_ntp.NTP(pool, tz_offset=get_timezone_offset())

        # Update board's RTC
        rtc.RTC().datetime = ntp.datetime
        print("Time synced successfully via NTP!")
    except Exception as e:
        print("Failed to sync time:", e)


def get_timezone_offset():
    """Calculate timezone offset in hours"""
    tz = os.getenv("TIMEZONE", "UTC")
    if "New_York" in tz:
        return -4  # EDT
    return 0  # Default to UTC


def get_current_datetime():
    """Return formatted date and time strings"""
    now = time.localtime()
    date_str = f"{now.tm_mon}/{now.tm_mday}/{now.tm_year % 100}"
    hour = now.tm_hour % 12 or 12  # Convert 0 to 12
    am_pm = "AM" if now.tm_hour < 12 else "PM"
    time_str = f"{hour}:{now.tm_min:02d} {am_pm}"
    return date_str, time_str


import time


def time_remaining():
    bell_times = ["9:24", "9:59", "11:27", "12:55", "13:35", "15:00"]
    now = time.localtime()
    if now.tm_hour == 0:
        sync_ntp_time()

    # Get current time in minutes since midnight
    current_minutes = now.tm_hour * 60 + now.tm_min
    current_seconds = current_minutes * 60 + now.tm_sec

    # Convert bell times to minutes since midnight
    bell_minutes = []
    for bell in bell_times:
        hour, minute = map(int, bell.split(":"))
        bell_minutes.append(hour * 60 + minute)

    # Find the next bell time
    next_bell_minutes = None
    for bell_min in bell_minutes:
        if bell_min * 60 > current_seconds:  # Compare in seconds
            next_bell_minutes = bell_min
            break

    # If no future bell times found
    if next_bell_minutes is None:
        return "School's out for the day!"

    # Calculate time difference in seconds
    time_diff_seconds = (next_bell_minutes * 60) - current_seconds

    # If class just ended or is about to end
    if time_diff_seconds <= 0:
        return "Class just ended!"

    # Convert to minutes and seconds
    minutes = time_diff_seconds // 60
    seconds = str(time_diff_seconds % 60)
    if len(seconds) < 2:
        seconds = "0" + seconds

    # Format the output string
    if minutes > 0:
        return f"Bell:{minutes}:{seconds}"
    else:
        return f"{seconds} sec"


def is_first_5_mins():
    class_start_times = ["8:00", "9:29", "10:04", "11:32", "13:40"]
    now = time.localtime()
    if now.tm_hour == 0:
        sync_ntp_time()

    # Get current time in minutes since midnight
    current_minutes = now.tm_hour * 60 + now.tm_min
    current_seconds = current_minutes * 60 + now.tm_sec

    # Convert bell times to minutes since midnight
    bell_minutes = []
    for bell in class_start_times:
        hour, minute = map(int, bell.split(":"))
        bell_minutes.append(hour * 60 + minute)

    # Find the most recent bell time
    last_bell_min = None
    for bell_min in bell_minutes:
        if bell_min * 60 <= current_seconds:  # Compare in seconds
            last_bell_min = bell_min
        else:
            break

    # 5 mins, minus the amount of time we've been in class
    try:
        time_diff_seconds = (5 * 60) - (current_seconds - (last_bell_min * 60))
    except:
        time_diff_seconds = 0

    if time_diff_seconds > 0:
        return time_diff_seconds
    else:
        return -1


def get_weather():
    """Fetch weather from OpenWeatherMap API"""
    try:
        api_key = os.getenv("OPENWEATHER_API_KEY")
        if not api_key:
            return "No API key"

        pool = socketpool.SocketPool(wifi.radio)
        with pool.socket() as s:
            s.connect(("api.openweathermap.org", 80))
            request = (
                "GET /data/2.5/weather?q=New%20York&units=imperial"
                f"&appid={api_key} HTTP/1.1\r\n"
                "Host: api.openweathermap.org\r\n"
                "Connection: close\r\n\r\n"
            )
            s.send(request.encode())

            response = bytearray(1024)
            s.recv_into(response)
            weather_data = response.decode()

            # Simple parsing - consider json module if available
            temp_pos = weather_data.find('"temp":')
            if temp_pos != -1:
                temp = round(
                    float(weather_data[temp_pos + 7 : weather_data.find(",", temp_pos)])
                )
                desc_pos = weather_data.find('"description":"') + 15
                desc = weather_data[desc_pos : weather_data.find('"', desc_pos)]
                return f"{temp}°F, {desc.title()}"
    except Exception as e:
        print("Weather error:", e)
    return "Weather offline"


def setup_display():
    """Initialize display elements"""
    # Scrolling message (top)
    matrixportal.add_text(
        text_font=terminalio.FONT,
        text_position=(2, 10),
        text_color=COLORS["green"],
        scrolling=True,
    )

    """
    # Scrolling message (top)
    matrixportal.add_text(
        text_font=terminalio.FONT,
        text_position=(2, 10),
        text_color=COLORS["yellow"],
        scrolling=True,
    )

    # Scrolling message (top)
    matrixportal.add_text(
        text_font=terminalio.FONT,
        text_position=(2, 10),
        text_color=COLORS["blue"],
        scrolling=True,
    )
    """

    # Static info line (bottom)
    matrixportal.add_text(
        text_font=terminalio.FONT,
        # text_position=((matrixportal.graphics.display.width // 6), 24),
        text_position=(0, 24),
        text_color=COLORS["yellow"],
        scrolling=False,
    )


def main():
    global message_index
    global color_index
    # Initial setup
    connect_wifi()
    sync_ntp_time()
    setup_display()

    # Main loop

    while True:
        first_5_mins = is_first_5_mins()
        if first_5_mins != -1:
            matrixportal.set_text("Reading Quiz In:", 0)

            matrixportal.set_text(" " + str(first_5_mins) + " secs", 1)
            matrixportal.scroll_text(SCROLL_DELAY)

        else:
            # Update scrolling message
            message = MESSAGES[message_index]
            print(message)
            matrixportal.set_text(message, 0)
            message_index = (message_index + 1) % len(MESSAGES)

            matrixportal.set_text_color(random.choice(list(COLORS.values())))

            # Update info line
            # date_str, time_str = get_current_datetime()
            # weather_str = get_weather()
            # info_text = f"{date_str} | {time_str} | {weather_str}"
            # info_text = f"{time_str}"
            # matrixportal.set_text(info_text, 1)
            matrixportal.set_text(time_remaining(), 1)

            # Scroll delay
            matrixportal.scroll_text(SCROLL_DELAY)

    print("done")


if __name__ == "__main__":
    main()
