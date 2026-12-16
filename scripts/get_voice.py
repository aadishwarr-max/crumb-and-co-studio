"""Downloads the free Kokoro voice model (about 120 MB) into models/. Run once."""
import os
import urllib.request

BASE = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
DEST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models")
os.makedirs(DEST, exist_ok=True)
for name in ("kokoro-v1.0.int8.onnx", "voices-v1.0.bin"):
    path = os.path.join(DEST, name)
    if os.path.exists(path):
        print(f"already have {name}")
        continue
    print(f"downloading {name} ...")
    urllib.request.urlretrieve(BASE + name, path)
print("voice ready")
