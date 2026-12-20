"""Download only the public model files. No project media leaves this machine."""
from pathlib import Path
from urllib.request import urlretrieve

root = Path("data/models/tiny")
root.mkdir(parents=True, exist_ok=True)
for name in ["config.json", "tokenizer.json", "vocabulary.txt", "model.bin"]:
    dest = root/name
    if not dest.exists():
        temp = root/(name+".part")
        urlretrieve("https://huggingface.co/Systran/faster-whisper-tiny/resolve/main/"+name, temp)
        temp.replace(dest)
    print(name, dest.stat().st_size)

