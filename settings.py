# Camera & processing
CAMERA_INDEX = 0          # try 1 if you have multiple cameras
FRAME_WIDTH = 640
FRAME_HEIGHT = 480

# Alert logic
DROWSY_SECONDS = 2.0      # how long eyes must be "closed" to alert

# Sound options
SOUND_MODE = "beep"       # "beep" (built-in) or "file"
SOUND_FILE_PATH = "assets/alert.wav"  # used if SOUND_MODE="file"
BEEP_FREQ = 1000          # Hz (winsound)
BEEP_MS = 800             # milliseconds

DETECTOR = "mesh"
MESH_EAR_THRESHOLD = 0.23
MESH_MIN_SECONDS = 0.6
SHOW_DEBUG = True
