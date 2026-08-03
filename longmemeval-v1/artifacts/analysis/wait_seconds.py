import sys
import time
seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 10.0
time.sleep(seconds)
print(f'waited {seconds:g}s')
